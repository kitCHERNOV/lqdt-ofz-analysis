from math import fsum, isfinite
from pathlib import Path


PURCHASE_PRICE = 780.0
FACE_VALUE = 1_000.0
COUPON = 60.0
MONTHS_PER_COUPON = 6
MONTHS_TO_MATURITY = 120
HORIZON_MONTHS = 36


def _bond_price(month: int, discount: float) -> float:
    """Value the remaining cash flows just after any coupon due this month."""
    next_coupon = (month // MONTHS_PER_COUPON + 1) * MONTHS_PER_COUPON
    coupons = fsum(
        COUPON * discount ** ((payment_month - month) / MONTHS_PER_COUPON)
        for payment_month in range(next_coupon, MONTHS_TO_MATURITY + 1, MONTHS_PER_COUPON)
    )
    principal = FACE_VALUE * discount ** ((MONTHS_TO_MATURITY - month) / MONTHS_PER_COUPON)
    return coupons + principal


def project_returns(
    rusfar: float = 0.14,
    fund_expenses: float = 0.0029,
) -> tuple[float, list[float], list[float], list[float], list[float]]:
    """Return YTM and monthly returns for OFZ with RUSFAR, LQDT, buybacks, and cash coupons."""
    fund_rate = rusfar - fund_expenses
    if not isfinite(fund_rate) or fund_rate <= -1 or fund_expenses < 0:
        raise ValueError("Fund expenses must be non-negative and net return must exceed -100%")

    # The example bond trades below its undiscounted cash flows, so 0 < discount < 1.
    low, high = 0.0, 1.0
    for _ in range(60):
        discount = (low + high) / 2
        if _bond_price(0, discount) < PURCHASE_PRICE:
            low = discount
        else:
            high = discount
    discount = (low + high) / 2

    annual_ytm = discount ** -2 - 1
    ofz_returns = [0.0]
    fund_returns = [0.0]
    ofz_reinvested_returns = [0.0]
    ofz_cash_returns = [0.0]
    bonds = 1.0
    for month in range(1, HORIZON_MONTHS + 1):
        # RUSFAR is effective annual in this scenario, with expenses subtracted annually.
        fund_returns.append((1 + fund_rate) ** (month / 12) - 1)

        reinvested_coupons = fsum(
            COUPON * (1 + rusfar) ** ((month - payment_month) / 12)
            for payment_month in range(MONTHS_PER_COUPON, month + 1, MONTHS_PER_COUPON)
        )
        bond_price = _bond_price(month, discount)
        ofz_value = bond_price + reinvested_coupons
        ofz_returns.append(ofz_value / PURCHASE_PRICE - 1)

        cash_coupons = (month // MONTHS_PER_COUPON) * COUPON
        ofz_cash_returns.append((bond_price + cash_coupons) / PURCHASE_PRICE - 1)

        if month % MONTHS_PER_COUPON == 0:
            bonds *= 1 + COUPON / PURCHASE_PRICE
        ofz_reinvested_returns.append(bonds * bond_price / PURCHASE_PRICE - 1)

    return annual_ytm, ofz_returns, fund_returns, ofz_reinvested_returns, ofz_cash_returns


def main() -> None:
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    rusfar = 0.14
    fund_expenses = 0.0029
    annual_ytm, ofz_returns, fund_returns, ofz_reinvested_returns, ofz_cash_returns = (
        project_returns(rusfar, fund_expenses)
    )
    years = [month / 12 for month in range(HORIZON_MONTHS + 1)]

    figure, axes = plt.subplots(figsize=(9, 5), layout="constrained")
    axes.plot(years, ofz_returns, color="#1d5e8a", linewidth=2.5, label="ОФЗ · купоны под RUSFAR")
    axes.plot(years, fund_returns, color="#167658", linewidth=2.5, label="LQDT · с учётом расходов")
    axes.plot(
        years,
        ofz_reinvested_returns,
        color="#a04d19",
        linestyle="--",
        linewidth=2.5,
        label=f"ОФЗ · докупка по {PURCHASE_PRICE:g} руб.",
    )
    axes.plot(
        years,
        ofz_cash_returns,
        color="#694694",
        linestyle="-.",
        linewidth=2.5,
        label="ОФЗ · купоны без реинвестирования",
    )
    axes.set_title(
        f"Накопленная доходность ОФЗ и LQDT\nYTM ОФЗ {annual_ytm:.2%} · RUSFAR {rusfar:.2%} · расходы LQDT {fund_expenses:.2%}",
        loc="left",
    )
    axes.set(xlabel="Лет с момента покупки", ylabel="Доходность с начала вложения", xticks=[0, 1, 2, 3])
    axes.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    axes.grid(axis="y", alpha=0.25)
    axes.legend(loc="upper left", frameon=False)

    output = Path(__file__).with_name("ofz_lqdt_projection.png")
    figure.savefig(output, dpi=160)
    plt.close(figure)

    for name, returns in (
        ("ОФЗ · купоны под RUSFAR", ofz_returns),
        ("LQDT", fund_returns),
        ("ОФЗ · купоны обратно в облигацию", ofz_reinvested_returns),
        ("ОФЗ · купоны без реинвестирования", ofz_cash_returns),
    ):
        growth = 1 + returns[-1]
        annual_return = growth ** (12 / HORIZON_MONTHS) - 1
        print(f"{name} | {PURCHASE_PRICE * growth:.2f} руб. | {returns[-1]:.2%} за 3 года | {annual_return:.2%} годовых")
    print(output)


if __name__ == "__main__":
    main()
