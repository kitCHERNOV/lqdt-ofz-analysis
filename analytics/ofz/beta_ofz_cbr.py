from collections.abc import Sequence
from itertools import pairwise
from math import isfinite
from statistics import correlation


def beta_ofz_cbr(
    key_rates: Sequence[float],
    market_prices: Sequence[float],
    face_value: float,
) -> float:
    """Return the Pearson correlation of changes in the key rate and bond discount.

    Both series must use the same observation dates, in chronological order.
    Use one consistent unit for rates and the same currency for prices and face value.
    The bond discount at each observation is face_value - market_price.
    """
    if len(key_rates) != len(market_prices) or len(key_rates) < 3:
        raise ValueError("Provide at least three matched observations")
    if not isfinite(face_value) or face_value <= 0:
        raise ValueError("face_value must be positive and finite")
    if not all(isfinite(rate) for rate in key_rates):
        raise ValueError("Key rates must be finite")
    if not all(isfinite(price) and price > 0 for price in market_prices):
        raise ValueError("Market prices must be positive and finite")

    discounts = [face_value - price for price in market_prices]
    rate_changes = [current - previous for previous, current in pairwise(key_rates)]
    discount_changes = [current - previous for previous, current in pairwise(discounts)]

    if min(rate_changes) == max(rate_changes) or min(discount_changes) == max(discount_changes):
        raise ValueError("Correlation requires variation in both series of changes")

    return correlation(rate_changes, discount_changes)
