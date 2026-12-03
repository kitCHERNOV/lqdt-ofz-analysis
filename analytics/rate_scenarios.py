"""Daily LQDT and OFZ yield-to-maturity scenarios. All rates are fractions."""

from dataclasses import dataclass
from math import isclose, isfinite

import numpy as np

from analytics.rate_calibration import calibrate
from analytics.ofz.reinvested_position import BondPosition, reinvested_position


DAYS_PER_YEAR = 365


@dataclass
class Scenario:
    years: np.ndarray
    key_rate: np.ndarray
    rusfar: np.ndarray
    ytm: np.ndarray
    value: np.ndarray
    beta_rusfar: float
    bond: BondPosition

    @property
    def holding_return(self) -> np.ndarray:
        return self.value / self.value[0] - 1

    @property
    def annual_return(self) -> float:
        return (self.value[-1] / self.value[0]) ** (1 / self.years[-1]) - 1


def exit_ytm(ytm_base, beta, key_rate_start, key_rate_end):
    """Apply the seven-year exit-yield sensitivity to scalar or daily rates."""
    return ytm_base + beta * (key_rate_end - key_rate_start)


def simulate_scenario(
    key_rate_end: float,
    *,
    key_rate_start: float = 0.14,
    years: float = 3,
    initial_amount: float = 780,
    spread: float = -0.0018,
    fund_expenses: float = 0.0029,
    ytm_base: float = 0.172655,
    beta: float | None = None,
    beta_rusfar: float | None = None,
    coupon_tax: float = 0.13,
) -> Scenario:
    """Use historical sensitivities by default. The spread sets the starting RUSFAR."""
    if beta is None or beta_rusfar is None:
        fit = calibrate()
        beta = fit.ofz.beta if beta is None else beta
        beta_rusfar = fit.rusfar.beta if beta_rusfar is None else beta_rusfar
    parameters = (key_rate_end, key_rate_start, years, initial_amount, spread, fund_expenses,
                  ytm_base, beta, beta_rusfar)
    if not all(map(isfinite, parameters)) or initial_amount <= 0 or fund_expenses < 0:
        raise ValueError("Use finite parameters, a positive investment and non-negative expenses")
    days = round(years * DAYS_PER_YEAR)
    if days < 1 or not isclose(days, years * DAYS_PER_YEAR, abs_tol=1e-8, rel_tol=0):
        raise ValueError("The horizon must contain a positive whole number of days")

    time = np.arange(days + 1) / DAYS_PER_YEAR
    key_rate = np.linspace(key_rate_start, key_rate_end, days + 1)
    rusfar = key_rate_start + spread + beta_rusfar * (key_rate - key_rate_start)
    # The last grid point is the exit date. Day d earns the rate at its start.
    daily_factor = 1 + (rusfar[:-1] - fund_expenses) / DAYS_PER_YEAR
    if np.any(daily_factor <= 0):
        raise ValueError("Each daily growth factor must be positive")
    value = initial_amount * np.r_[1.0, np.cumprod(daily_factor)]
    ytm = exit_ytm(ytm_base, beta, key_rate_start, key_rate)
    bond = reinvested_position(time, ytm, initial_amount, coupon_tax)
    return Scenario(time, key_rate, rusfar, ytm, value, beta_rusfar, bond)
