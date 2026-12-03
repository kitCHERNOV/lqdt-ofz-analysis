from math import expm1, isfinite, log1p


def lqdt_yield(
    initial_amount: float,
    years: float,
    rusfar: float,
    fund_expenses: float,
) -> tuple[float, float, float]:
    """Return (final value in RUB, period return, effective annual return).

    Pass the quoted annual RUSFAR rate and annual fund expenses as fractions
    (e.g. 0.1395 and 0.0029). The scenario assumes 365 equal daily periods per
    year, a constant rate and evenly accrued expenses. Returns are fractions,
    before investor taxes and brokerage costs.
    """
    if not all(map(isfinite, (initial_amount, years, rusfar, fund_expenses))):
        raise ValueError("All inputs must be finite")
    if initial_amount <= 0 or years <= 0 or fund_expenses < 0:
        raise ValueError("Amount and years must be positive, expenses non-negative")

    days_per_year = 365
    daily_rate = (rusfar - fund_expenses) / days_per_year
    if daily_rate <= -1:
        raise ValueError("The daily growth factor must be positive")

    annual_log_growth = days_per_year * log1p(daily_rate)
    period_return = expm1(annual_log_growth * years)
    annual_return = expm1(annual_log_growth)
    final_value = initial_amount * (1 + period_return)
    return final_value, period_return, annual_return


lqdt_yield(780, 3, 0.14, 0.0029)
# ≈ (1146.81, 0.470266, 0.1371)