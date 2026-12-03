"""Monthly sensitivities of the seven-year OFZ zero yield and RUSFAR to the CBR rate."""

import calendar
import csv
from datetime import date, timedelta
from itertools import pairwise
from math import isfinite
from pathlib import Path
from typing import NamedTuple

import numpy as np


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class Estimate(NamedTuple):
    beta: float
    r_squared: float
    n: int


class Calibration(NamedTuple):
    ofz: Estimate
    rusfar: Estimate
    ofz_since_2024: Estimate
    rusfar_since_2024: Estimate
    ofz_source: str


def _month_id(year: int, month: int) -> int:
    return year * 12 + month - 1


def _daily_levels(path: Path, column: str) -> list[tuple[date, float]]:
    levels = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("source_observed", "1") == "0" or not row[column].strip():
                continue
            day = date.fromisoformat(row["date"])
            value = float(row[column])
            if day in levels or not isfinite(value):
                raise ValueError(f"{path.name}: invalid or duplicate observation on {day}")
            levels[day] = value
    return sorted(levels.items())


def _monthly_levels(daily_levels) -> dict[int, float]:
    latest = {}
    for day, value in daily_levels:
        latest[_month_id(day.year, day.month)] = (day, value)
    if latest:
        last_month = max(latest)
        last_date, _ = latest[last_month]
        if last_date.day < calendar.monthrange(last_date.year, last_date.month)[1]:
            del latest[last_month]
    return {month: value for month, (_, value) in latest.items()}


def _implied_rusfar(index_levels):
    """Invert the MOEX index accrual factor over (previous date, current date]."""
    for (start, previous), (end, current) in pairwise(index_levels):
        if min(previous, current) <= 0:
            raise ValueError("RUSFARIND index levels must be positive")
        # MOEX splits calendar days across 365- and 366-day years.
        year_fraction = sum(
            1 / (365 + calendar.isleap((start + timedelta(days=i)).year))
            for i in range(1, (end - start).days + 1)
        )
        yield end, 100 * (current / previous - 1) / year_fraction


def _paired_changes(rates, target):
    common = rates.keys() & target.keys()
    return [
        (m, rates[m] - rates[m - 1], target[m] - target[m - 1])
        for m in sorted(common) if m - 1 in common
    ]


def monthly_changes(data_dir: Path, monthly_csv: Path | None = None):
    """Return (source, [(month ID, change in key rate, change in 7y yield)]), in pp."""
    path = monthly_csv if monthly_csv is not None else data_dir / "key_rate_rusfar_monthly.csv"
    if monthly_csv is not None or path.is_file():
        rows = []
        with path.open(encoding="utf-8-sig", newline="") as stream:
            dialect = csv.Sniffer().sniff(stream.readline(), delimiters=",;\t")
            stream.seek(0)
            reader = csv.DictReader(stream, dialect=dialect)
            fields = reader.fieldnames or []
            date_col = next((name for name in ("month", "date", "month_end", "year_month", "month_start") if name in fields), None)
            changes = ("key_rate_end_change_pp", "ofz_zero_7y_change_pp")
            if date_col is None or not set(changes).issubset(fields):
                raise ValueError(f"{path.name} requires a month/date column and both change_pp columns")
            for row in reader:
                values = [row[name].strip().replace(",", ".") for name in changes]
                if any(v.lower() in ("", "na", "nan", "null", "n/a") for v in values):
                    continue
                day = date.fromisoformat(row[date_col].strip()[:7] + "-01")
                x, y = map(float, values)
                if isfinite(x) and isfinite(y):
                    rows.append((_month_id(day.year, day.month), x, y))
        if len({month for month, _, _ in rows}) != len(rows):
            raise ValueError("Duplicate monthly observations")
        return path.name, sorted(rows)

    rates = _monthly_levels(_daily_levels(data_dir / "cbr_key_rate_daily.csv", "key_rate_pct"))
    yields = _monthly_levels(_daily_levels(data_dir / "ofz_zero_curve_daily.csv", "ofz_zero_7y_pct"))
    return "ofz_zero_curve_daily.csv", _paired_changes(rates, yields)


def regression(rows, start_year: int | None = None):
    """OLS with intercept. Undefined statistics are returned as NaN."""
    pairs = [(x, y) for month, x, y in rows if start_year is None or month >= _month_id(start_year, 1)]
    n = len(pairs)
    if n < 2:
        return float("nan"), float("nan"), n
    x, y = np.asarray(pairs).T
    dx, dy = x - x.mean(), y - y.mean()
    if np.ptp(x) == 0:
        return float("nan"), float("nan"), n
    slope = (dx @ dy) / (dx @ dx)
    residuals = dy - slope * dx
    r_squared = 1 - (residuals @ residuals) / (dy @ dy) if np.any(dy) else float("nan")
    return slope, r_squared, n


def calibrate(data_dir: Path = DATA_DIR, monthly_csv: Path | None = None) -> Calibration:
    source, ofz = monthly_changes(data_dir, monthly_csv)
    key_rates = _daily_levels(data_dir / "cbr_key_rate_daily.csv", "key_rate_pct")
    index = _daily_levels(data_dir / "rusfarind_daily.csv", "rusfarind_points")
    rusfar = _paired_changes(_monthly_levels(key_rates), _monthly_levels(_implied_rusfar(index)))
    ofz_fit = Estimate(*regression(ofz))
    rusfar_fit = Estimate(*regression(rusfar))
    if not isfinite(ofz_fit.beta) or not isfinite(rusfar_fit.beta):
        raise ValueError("Cannot estimate both slopes: check the overlapping monthly changes and key rate variation")
    return Calibration(ofz_fit, rusfar_fit, Estimate(*regression(ofz, 2024)),
                       Estimate(*regression(rusfar, 2024)), source)
