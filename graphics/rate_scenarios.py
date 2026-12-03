"""Run from the project root with python -m graphics.rate_scenarios."""

import argparse
import csv
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from analytics.rate_calibration import calibrate
from analytics.rate_scenarios import Scenario, exit_ytm, simulate_scenario


ROOT = Path(__file__).resolve().parents[1]
COLORS = ("#922c51", "#c36226", "#836b15", "#257665", "#2273a6", "#564990")
BETAS = (0.0, 0.5, 1.0)


def pct(rate: float) -> str:
    return f"{100 * rate:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def arrow(start: float, end: float) -> str:
    return f"{pct(start)} → {pct(end)}"


def rubles(value: float) -> str:
    return f"{value:,.2f} ₽".replace(",", " ").replace(".", ",")


def style_axis(ax, xlabel: str, ylabel: str) -> None:
    ax.set(xlabel=xlabel, ylabel=ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))


def plot_results(scenarios: list[Scenario], beta: float, output_dir: Path) -> None:
    horizon = scenarios[0].years[-1]
    fig = Figure(figsize=(15, 8.5))
    FigureCanvasAgg(fig)
    axes = fig.subplots(2, 3, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.1, top=0.78, hspace=0.65, wspace=0.15)
    fig.suptitle("Ключевая ставка, RUSFAR и доходность ОФЗ к погашению", fontsize=20, y=0.98)
    legend = [
        Line2D([], [], color="#425467", lw=2.5, label="Ключевая ставка"),
        Line2D([], [], color="#505861", lw=1.6, ls="--", label=f"RUSFAR · β = {scenarios[0].beta_rusfar:.3f}"),
        Line2D([], [], color="#27292c", lw=2, ls=":", label=f"YTM ОФЗ · β = {beta:.3f}"),
    ]
    fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.935), ncols=3, frameon=False)
    for ax, scenario, color in zip(axes.flat, scenarios, COLORS, strict=True):
        ax.set_title(
            f"Ключевая   {arrow(scenario.key_rate[0], scenario.key_rate[-1])}",
            loc="left", color=color, weight="bold", fontsize=13, pad=23,
        )
        ax.text(
            0, 1.025,
            f"RUSFAR  {arrow(scenario.rusfar[0], scenario.rusfar[-1])}     "
            f"YTM  {arrow(scenario.ytm[0], scenario.ytm[-1])}",
            transform=ax.transAxes, fontsize=9,
        )
        ax.plot(scenario.years, scenario.key_rate, color=color, lw=2.5)
        ax.plot(scenario.years, scenario.rusfar, color="#505861", lw=1.6, ls="--")
        ax.plot(scenario.years, scenario.ytm, color="#27292c", lw=2, ls=":")
        style_axis(ax, "", "")
        ax.set_xlim(0, horizon)
        ax.set_xticks(np.linspace(0, horizon, 4))
    fig.supxlabel("Лет с начала вложения", y=0.035)
    fig.supylabel("Годовая ставка", x=0.015)
    fig.savefig(output_dir / "rate_paths.png", dpi=150)

    fig = Figure(figsize=(10.5, 5.8), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    for scenario, color in zip(scenarios, COLORS, strict=True):
        returns = scenario.holding_return
        ax.plot(scenario.years, returns, color=color, lw=2, label=f"{pct(scenario.key_rate[-1])}   ·   {pct(returns[-1])}")
    ax.set_title(f"Накопленная доходность LQDT за {horizon:g} г.", loc="left", fontsize=17, pad=12)
    style_axis(ax, "Лет с начала вложения", "Доходность за период владения")
    ax.set_xlim(0, horizon)
    ax.legend(title="Ключевая в конце\nи итог LQDT", loc="center left", bbox_to_anchor=(1, 0.5), frameon=False)
    fig.savefig(output_dir / "lqdt_returns.png", dpi=150)

    fig = Figure(figsize=(9, 5.4), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    ends = np.array(sorted(s.key_rate[-1] for s in scenarios))
    base = scenarios[0]
    for sensitivity, style, color in zip(BETAS, ("--", "-", ":"), ("#687580", "#1a7066", "#78448b")):
        yields = exit_ytm(base.ytm[0], sensitivity, base.key_rate[0], ends)
        ax.plot(ends, yields, color=color, ls=style, lw=2, marker="o", label=f"β = {sensitivity:g}")
    if beta not in BETAS:
        ax.plot(ends, exit_ytm(base.ytm[0], beta, base.key_rate[0], ends),
                color="#933c24", lw=2.5, marker="s", label=f"Сценарий · β = {beta:.3f}")
    ax.set_title("Чувствительность YTM ОФЗ на дату выхода", loc="left", fontsize=16, pad=12)
    style_axis(ax, "Конечная ключевая ставка", "Конечная доходность ОФЗ к погашению")
    ax.set_xticks(ends, labels=[pct(end) for end in ends])
    ax.legend(frameon=False)
    fig.savefig(output_dir / "ytm_sensitivity.png", dpi=150)

    fig = Figure(figsize=(13, 7.3), layout="constrained")
    FigureCanvasAgg(fig)
    axes = fig.subplots(2, 3, sharex=True, sharey=True)
    fig.suptitle("ОФЗ и LQDT: стоимость вложения при продаже", fontsize=18)
    for ax, scenario, color in zip(axes.flat, scenarios, COLORS, strict=True):
        bond_value = scenario.bond.value
        ax.plot(scenario.years, bond_value, color="#294f87", lw=2,
                label=f"ОФЗ · налог на купоны {pct(scenario.bond.tax_rate)}")
        ax.plot(scenario.years, scenario.value, color="#ae551e", lw=2, ls="--", label="LQDT")
        ax.set_title(
            f"Ключевая   {arrow(scenario.key_rate[0], scenario.key_rate[-1])}\n"
            f"ОФЗ {rubles(bond_value[-1])}   ·   LQDT {rubles(scenario.value[-1])}",
            loc="left", fontsize=11, color=color,
        )
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0, horizon)
        ax.set_xticks(np.linspace(0, horizon, 4))
    axes[0, 0].legend(loc="upper left", frameon=False, fontsize=9)
    fig.supxlabel("Лет с начала вложения")
    fig.supylabel("Стоимость позиции, ₽")
    fig.savefig(output_dir / "ofz_lqdt_capital.png", dpi=150)


def write_summary(scenarios: list[Scenario], beta: float, output_dir: Path) -> None:
    columns = [
        "key_rate_end_pct", "key_rate_change_pp", "rusfar_end_pct", "lqdt_final_value_rub",
        "lqdt_holding_period_return_pct", "lqdt_effective_annual_return_pct", "ofz_beta",
        "ofz_exit_yield_to_maturity_pct", "ofz_yield_to_maturity_change_pp",
        "ofz_exit_yield_to_maturity_beta_0_pct", "ofz_exit_yield_to_maturity_beta_0_5_pct",
        "ofz_exit_yield_to_maturity_beta_1_pct", "rusfar_beta",
        "ofz_exit_price_rub", "ofz_exit_discount_to_face_rub", "ofz_final_units",
        "ofz_gross_coupons_rub", "ofz_coupon_tax_pct", "ofz_coupon_tax_paid_rub",
        "ofz_final_value_rub", "ofz_holding_period_return_pct", "ofz_effective_annual_return_pct",
        "ofz_minus_lqdt_rub",
    ]
    with (output_dir / "scenario_summary.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for s in scenarios:
            start, end = s.key_rate[0], s.key_rate[-1]
            final_bond_value = s.bond.value[-1]
            bond_growth = final_bond_value / s.value[0]
            row = [
                100 * end, 100 * (end - start), 100 * s.rusfar[-1], s.value[-1],
                100 * s.holding_return[-1], 100 * s.annual_return, beta,
                100 * s.ytm[-1], 100 * (s.ytm[-1] - s.ytm[0]),
                *(100 * exit_ytm(s.ytm[0], b, start, end) for b in BETAS),
                s.beta_rusfar,
                s.bond.price[-1], s.bond.face_value - s.bond.price[-1], s.bond.units[-1],
                s.bond.gross_coupons, 100 * s.bond.tax_rate, s.bond.tax_paid,
                final_bond_value, 100 * (bond_growth - 1), 100 * (bond_growth ** (1 / s.years[-1]) - 1),
                final_bond_value - s.value[-1],
            ]
            writer.writerow([round(float(v), 8) for v in row])


def main() -> None:
    parser = argparse.ArgumentParser(description="Сценарии ключевой ставки, LQDT и YTM ОФЗ")
    parser.add_argument("--key-start-pct", type=float, default=14)
    parser.add_argument("--key-ends-pct", type=float, nargs=6, default=[16, 15, 14, 13, 12, 11])
    parser.add_argument("--years", type=float, default=3)
    parser.add_argument("--initial-amount", type=float, default=780)
    parser.add_argument("--spread-pp", type=float, default=-0.18)
    parser.add_argument("--expenses-pct", type=float, default=0.29)
    parser.add_argument("--coupon-tax-pct", type=float, default=13)
    parser.add_argument("--ytm-base-pct", type=float, default=17.2655)
    parser.add_argument("--beta", type=float, help="Задать β ОФЗ вручную. По умолчанию используется историческая оценка.")
    parser.add_argument("--monthly-csv", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "graphics" / "rate_scenarios")
    args = parser.parse_args()
    fit = calibrate(ROOT / "data", args.monthly_csv)
    beta_ofz = fit.ofz.beta if args.beta is None else args.beta
    scenarios = [
        simulate_scenario(
            end / 100, key_rate_start=args.key_start_pct / 100, years=args.years,
            initial_amount=args.initial_amount, spread=args.spread_pp / 100,
            fund_expenses=args.expenses_pct / 100, ytm_base=args.ytm_base_pct / 100,
            beta=beta_ofz, beta_rusfar=fit.rusfar.beta,
            coupon_tax=args.coupon_tax_pct / 100,
        )
        for end in args.key_ends_pct
    ]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plot_results(scenarios, beta_ofz, args.output_dir)
    write_summary(scenarios, beta_ofz, args.output_dir)
    print(f"Графики и таблица сохранены в {args.output_dir}")
    for label, estimate, recent in (
        (f"ОФЗ 7 лет ({fit.ofz_source})", fit.ofz, fit.ofz_since_2024),
        ("RUSFAR (rusfarind_daily.csv)", fit.rusfar, fit.rusfar_since_2024),
    ):
        for period, result in (("вся выборка", estimate), ("с 2024 года", recent)):
            print(f"{label}, {period}: beta={result.beta:.4f}, R^2={result.r_squared:.4f}, N={result.n}")


if __name__ == "__main__":
    main()
