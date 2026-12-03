from pathlib import Path

from analytics.money_market_funds.lqdt_yild import lqdt_yield
from analytics.ofz.ofz import bond_sale_yield, coupon_yield


def main() -> None:
    calendar_path = Path(__file__).resolve().parent / "data" / "calendar.csv"
    total, period_yield, annual_yield = coupon_yield(
        calendar_path, cn=2, yn=3, market_price=780
    )

    print(f"Сумма купонов: {total:.2f} руб.")
    print(f"Купонная доходность за весь период: {period_yield:.3f}%")
    print(f"Годовая купонная доходность: {annual_yield:.3f}%")

    bonds, proceeds, period_return, annual_return = bond_sale_yield(
        purchase_price=780,
        sale_price=780,
        coupon_payment=60,
        coupons_per_year=2,
        holding_years=1,
        reinvestment_prices=780,
    )

    print()
    print("Продажа облигации с реинвестированием купонов")
    print(f"Количество облигаций к продаже: {bonds:.6f}")
    print(f"Выручка от продажи: {proceeds:.2f} руб.")
    print(f"Доходность за весь срок: {period_return:.2%}")
    print(f"Эффективная годовая доходность: {annual_return:.2%}")
    print(f"{3} year(s) compaunded yield: {((1 + annual_return)**3) - 1:.2%}")

    fund_value, fund_period_return, fund_annual_return = lqdt_yield(
        initial_amount=780,
        years=3,
        rusfar=0.14,
        fund_expenses=0.0029,
    )

    print()
    print("Фонд денежного рынка LQDT")
    print(f"Итоговая стоимость: {fund_value:.2f} руб.")
    print(f"Доходность за весь срок: {fund_period_return:.2%}")
    print(f"Годовая доходность: {fund_annual_return:.2%}")


if __name__ == "__main__":
    main()
