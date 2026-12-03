from math import isfinite
from os import PathLike
from pathlib import Path
from statistics import correlation

import pandas as pd


def build_rusfar_cbr_dataframe(
    index_path: str | PathLike[str],
    rate_path: str | PathLike[str],
) -> pd.DataFrame:
    """Match each observed RUSFARIND percentage change with the key rate on its end date."""
    index = pd.read_csv(index_path)
    if "source_observed" in index:
        index = index.loc[index["source_observed"].eq(1)].copy()

    index["date"] = pd.to_datetime(index["date"], format="%Y-%m-%d")
    if index["date"].isna().any() or index["date"].duplicated().any():
        raise ValueError("RUSFARIND observations must have unique, non-missing dates")
    index = index.sort_values("date")

    points = pd.to_numeric(index["rusfarind_points"])
    if not (points.map(isfinite) & points.gt(0)).all():
        raise ValueError("RUSFARIND values must be positive and finite")
    index["rusfarind_points"] = points
    index["rusfarind_change_pct"] = points.pct_change(fill_method=None) * 100
    changes = index[["date", "rusfarind_points", "rusfarind_change_pct"]].iloc[1:]

    rates = pd.read_csv(rate_path, usecols=["date", "key_rate_pct"])
    rates["date"] = pd.to_datetime(rates["date"], format="%Y-%m-%d")
    if rates["date"].isna().any() or rates["date"].duplicated().any():
        raise ValueError("Key rate observations must have unique, non-missing dates")
    rates["key_rate_pct"] = pd.to_numeric(rates["key_rate_pct"])
    if not rates["key_rate_pct"].map(isfinite).all():
        raise ValueError("Key rates must be finite")

    return changes.merge(rates, on="date", how="inner", validate="one_to_one")


def beta_rusfar_cbr(observations: pd.DataFrame) -> float:
    """Return Pearson correlation between the key rate level and index percentage change."""
    rates = observations["key_rate_pct"]
    changes = observations["rusfarind_change_pct"]
    if len(observations) < 2:
        raise ValueError("Provide at least two matched observations")
    if not rates.map(isfinite).all() or not changes.map(isfinite).all():
        raise ValueError("Both series must contain only finite values")
    if rates.nunique() < 2 or changes.nunique() < 2:
        raise ValueError("Correlation requires variation in both series")
    return correlation(rates, changes)


if __name__ == "__main__":
    data_dir = Path(__file__).resolve().parents[2] / "data"
    observations = build_rusfar_cbr_dataframe(
        data_dir / "rusfarind_daily.csv",
        data_dir / "cbr_key_rate_daily.csv",
    )
    beta = beta_rusfar_cbr(observations)
    first_date = observations["date"].iloc[0].date()
    last_date = observations["date"].iloc[-1].date()
    print(f"Period: {first_date} to {last_date}")
    print(f"Matched observations: {len(observations)}")
    print(f"Beta (Pearson correlation): {beta:.6f}")
