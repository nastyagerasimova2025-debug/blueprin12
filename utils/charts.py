"""Генерация PNG-графиков продаж через matplotlib."""
from __future__ import annotations

import io
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from analytics.sales_calc import parse_iso_day


def _format_money(value: float, _pos: int) -> str:
    return f"{int(value):,}".replace(",", " ") + " ₽"


def build_sales_chart(
    article: str,
    product_name: str,
    daily_stats: list[dict[str, Any]],
) -> bytes:
    """Возвращает PNG-график продаж/выручки за период (тёмный фон)."""
    plt.style.use("dark_background")
    fig, ax_sales = plt.subplots(figsize=(11, 6), dpi=130)

    if daily_stats:
        dates = [parse_iso_day(s["date"]) for s in daily_stats]
        sales = [s["sales_count"] for s in daily_stats]
        revenue = [s["revenue"] for s in daily_stats]
    else:
        dates, sales, revenue = [], [], []

    ax_sales.plot(
        dates,
        sales,
        color="#00d97a",
        linewidth=2.4,
        marker="o",
        markersize=4,
        label="Продажи, шт",
    )
    ax_sales.fill_between(dates, sales, color="#00d97a", alpha=0.15)
    ax_sales.set_ylabel("Продажи, шт", color="#00d97a")
    ax_sales.tick_params(axis="y", labelcolor="#00d97a")
    ax_sales.grid(True, color="#333", linestyle="--", alpha=0.5)

    ax_revenue = ax_sales.twinx()
    ax_revenue.plot(
        dates,
        revenue,
        color="#f4c542",
        linewidth=1.8,
        linestyle="--",
        label="Выручка, ₽",
    )
    ax_revenue.set_ylabel("Выручка, ₽", color="#f4c542")
    ax_revenue.tick_params(axis="y", labelcolor="#f4c542")
    ax_revenue.yaxis.set_major_formatter(FuncFormatter(_format_money))

    if dates:
        ax_sales.xaxis.set_major_locator(mdates.AutoDateLocator())
        ax_sales.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
        fig.autofmt_xdate()

    title = product_name or "Товар"
    if len(title) > 55:
        title = title[:52] + "…"
    ax_sales.set_title(
        f"{title}\nАртикул {article}",
        color="#ffffff",
        fontsize=12,
        pad=15,
    )

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.read()
