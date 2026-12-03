import csv
from datetime import datetime
from decimal import Decimal
from itertools import repeat
from os import PathLike


def coupon_yield(
    path: str | PathLike[str],
    cn: int,
    yn: int | float,
    market_price: int | float | Decimal,
) -> list[float]:
    """Return [total coupons, period yield %, simple annual yield %]."""
    amounts, years, price = _coupon_inputs(path, cn, yn, market_price)
    total = sum(amounts, Decimal(0))
    period_yield = total * 100 / price
    annual_yield = period_yield / years
    return [float(total), float(period_yield), float(annual_yield)]


def compounded_coupon_yield(
    path: str | PathLike[str],
    cn: int,
    yn: int | float,
    market_price: int | float | Decimal,
) -> list[float]:
    """Return [reinvested coupon income, period yield %, effective annual yield %].

    Reinvest each coupon at the same market price, allowing fractional bonds.
    """
    amounts, years, price = _coupon_inputs(path, cn, yn, market_price)
    balance = price
    for amount in amounts:
        balance += balance * amount / price

    income = balance - price
    period_yield = income * 100 / price
    growth_factor = balance / price
    annual_yield = (growth_factor ** (Decimal(1) / years) - 1) * 100
    return [float(income), float(period_yield), float(annual_yield)]


def bond_sale_yield(
    purchase_price: int | float | Decimal,
    sale_price: int | float | Decimal,
    coupon_payment: int | float | Decimal,
    coupons_per_year: int,
    holding_years: int | float | Decimal,
    reinvestment_prices: int | float | Decimal | list[int | float | Decimal],
) -> tuple[float, float, float, float]:
    """Return (bonds held, sale proceeds, holding-period return, annual return).

    All prices include accrued interest. On a coupon date, use the sale price
    after the coupon payment. Both returns are fractions of one.
    """
    if type(coupons_per_year) is not int or coupons_per_year <= 0:
        raise ValueError("coupons_per_year must be a positive integer")

    purchase = Decimal(str(purchase_price))
    sale = Decimal(str(sale_price))
    years = Decimal(str(holding_years))
    if not all(value.is_finite() and value > 0 for value in (purchase, sale, years)):
        raise ValueError("purchase_price, sale_price, and holding_years must be positive and finite")

    coupon = Decimal(str(coupon_payment))
    if not coupon.is_finite() or coupon < 0:
        raise ValueError("coupon_payment must be non-negative and finite")

    numerator, denominator = years.as_integer_ratio()
    payment_count = numerator * coupons_per_year // denominator
    # Include coupon dates supplied as a rounded float, such as 1 / 3.
    if isinstance(holding_years, float) and holding_years == (payment_count + 1) / coupons_per_year:
        payment_count += 1

    if isinstance(reinvestment_prices, list):
        if len(reinvestment_prices) != payment_count:
            raise ValueError(f"Expected {payment_count} reinvestment prices")
        prices = [Decimal(str(price)) for price in reinvestment_prices]
        if not all(price.is_finite() and price > 0 for price in prices):
            raise ValueError("Reinvestment prices must be positive and finite")
        payment_prices = iter(prices)
    else:
        price = Decimal(str(reinvestment_prices))
        if not price.is_finite() or price <= 0:
            raise ValueError("Reinvestment price must be positive and finite")
        payment_prices = repeat(price, payment_count)

    bonds = Decimal(1)
    for price in payment_prices:
        bonds *= 1 + coupon / price

    proceeds = bonds * sale
    growth_factor = proceeds / purchase
    period_return = growth_factor - 1
    annual_return = growth_factor ** (Decimal(1) / years) - 1
    return float(bonds), float(proceeds), float(period_return), float(annual_return)


def _coupon_inputs(
    path: str | PathLike[str],
    cn: int,
    yn: int | float,
    market_price: int | float | Decimal,
) -> tuple[list[Decimal], Decimal, Decimal]:
    if type(cn) is not int or cn <= 0:
        raise ValueError("cn must be a positive integer")

    years = Decimal(str(yn))
    if not years.is_finite() or years <= 0:
        raise ValueError("yn must be positive and finite")
    payment_count = cn * years
    if payment_count != payment_count.to_integral_value():
        raise ValueError("cn * yn must be a whole number of payments")

    price = Decimal(str(market_price))
    if not price.is_finite() or price <= 0:
        raise ValueError("market_price must be positive and finite")

    with open(path, encoding="utf-8-sig", newline="") as calendar:
        rows = csv.reader(calendar, delimiter=";")
        for row in rows:
            if len(row) >= 9 and row[3].strip() == "Дата" and row[8].strip() == "Размер выплаты":
                break
        else:
            raise ValueError("Calendar header with the payment amount in column I was not found")

        payments = []
        for row in rows:
            if not any(field.strip() for field in row):
                continue
            if len(row) < 9:
                raise ValueError(f"Missing column I at line {rows.line_num}")
            payment_date = datetime.strptime(row[3].strip(), "%d.%m.%Y").date()
            amount = Decimal(row[8].strip().replace(",", "."))
            if not amount.is_finite():
                raise ValueError(f"Invalid payment amount at line {rows.line_num}")
            payments.append((payment_date, amount))

    if len(payments) < payment_count:
        raise ValueError(f"Expected {payment_count} coupon payments, found {len(payments)}")

    payments.sort(key=lambda payment: payment[0])
    amounts = [amount for _, amount in payments[:int(payment_count)]]
    return amounts, years, price
