"""Reinvest net coupons at the full, ex-coupon price implied by the scenario YTM."""

from dataclasses import dataclass

import numpy as np


@dataclass
class BondPosition:
    price: np.ndarray
    units: np.ndarray
    gross_coupons: float
    tax_paid: float
    tax_rate: float
    face_value: float

    @property
    def value(self) -> np.ndarray:
        return self.units * self.price


def reinvested_position(
    years: np.ndarray,
    ytm: np.ndarray,
    initial_amount: float,
    coupon_tax: float,
    *,
    face_value: float = 1000.0,
    coupon: float = 60.0,
    frequency: int = 2,
    maturity: int = 10,
) -> BondPosition:
    """Mark one position on the daily grid, executing each coupon at its exact time."""
    if not 0 <= coupon_tax <= 1:
        raise ValueError("Coupon tax must be between zero and one")
    if np.any(ytm <= -1) or years[-1] >= maturity:
        raise ValueError("YTM must exceed -100% and the sale must precede bond maturity")
    if frequency <= 0 or maturity <= 0 or coupon < 0 or face_value <= 0:
        raise ValueError("Invalid bond terms")

    dates = np.arange(1, maturity * frequency + 1) / frequency
    paid_dates = dates[dates <= years[-1]]
    # A half-year is 182.5 model days. Include the event itself before sampling each day.
    times = np.union1d(years, paid_dates)
    growth = 1 + np.interp(times, years, ytm)
    prices = face_value / growth ** (maturity - times)
    for due in dates:
        future = times < due
        prices[future] += coupon / growth[future] ** (due - times[future])

    units = initial_amount / prices[0]
    units_after_payment = [units]
    gross_coupons = tax_paid = 0.0
    for price in prices[np.searchsorted(times, paid_dates)]:
        gross = units * coupon
        tax = gross * coupon_tax
        gross_coupons += gross
        tax_paid += tax
        units += (gross - tax) / price
        units_after_payment.append(units)

    payments_received = np.searchsorted(paid_dates, years, side="right")
    return BondPosition(
        prices[np.searchsorted(times, years)], np.asarray(units_after_payment)[payments_received],
        gross_coupons, tax_paid, coupon_tax, face_value,
    )
