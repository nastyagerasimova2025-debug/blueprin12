"""Сборка Excel-отчёта с тремя листами для Premium-пользователей."""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="2F5496")
NUMBER_FORMAT = "#,##0"
MONEY_FORMAT = "#,##0 ₽"


def _style_header_row(ws, row: int, columns: int) -> None:
    for col in range(1, columns + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _autosize(ws) -> None:
    for col in ws.columns:
        column = col[0].column_letter
        max_len = 0
        for cell in col:
            value = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(value))
        ws.column_dimensions[column].width = max(12, min(40, max_len + 2))


def build_excel_report(
    product: dict[str, Any],
    daily_stats: list[dict[str, Any]],
    snapshots: list[dict[str, Any]],
    summary: dict[str, Any],
) -> bytes:
    """Сводка + продажи по дням + история цен. Возвращает байты xlsx."""
    wb = Workbook()

    # ---------------- 1. Сводка ----------------
    ws = wb.active
    ws.title = "Сводка"
    rows = [
        ("Название", product.get("product_name") or "—"),
        ("Артикул", product.get("article") or "—"),
        ("Продавец", product.get("seller_name") or "—"),
        ("Категория", product.get("category") or "—"),
        ("Цена без скидки", product.get("price")),
        ("Цена со скидкой", product.get("price_sale")),
        ("Скидка, %", product.get("sale_percent")),
        ("Рейтинг", product.get("rating")),
        ("Отзывов", product.get("reviews_count")),
        ("Остаток сейчас", product.get("stock_total")),
        ("Продаж за период", summary.get("sales_count")),
        ("Выручка за период", summary.get("revenue")),
        ("Средняя цена", summary.get("avg_price")),
    ]
    ws.cell(row=1, column=1, value="Показатель").font = HEADER_FONT
    ws.cell(row=1, column=1).fill = HEADER_FILL
    ws.cell(row=1, column=2, value="Значение").font = HEADER_FONT
    ws.cell(row=1, column=2).fill = HEADER_FILL
    _style_header_row(ws, 1, 2)

    for i, (label, value) in enumerate(rows, start=2):
        ws.cell(row=i, column=1, value=label).font = Font(bold=True)
        cell = ws.cell(row=i, column=2, value=value)
        if label.startswith("Цена") or label.startswith("Выручка") or label == "Средняя цена":
            cell.number_format = MONEY_FORMAT
        elif isinstance(value, (int, float)) and label not in ("Рейтинг",):
            cell.number_format = NUMBER_FORMAT
    _autosize(ws)

    # ---------------- 2. Продажи по дням ----------------
    ws_sales = wb.create_sheet("Продажи по дням")
    headers = ["Дата", "Продажи, шт", "Выручка, ₽", "Средняя цена, ₽"]
    for col, h in enumerate(headers, start=1):
        ws_sales.cell(row=1, column=col, value=h)
    _style_header_row(ws_sales, 1, len(headers))
    for i, s in enumerate(daily_stats, start=2):
        ws_sales.cell(row=i, column=1, value=s["date"])
        c2 = ws_sales.cell(row=i, column=2, value=s["sales_count"])
        c2.number_format = NUMBER_FORMAT
        c3 = ws_sales.cell(row=i, column=3, value=s["revenue"])
        c3.number_format = MONEY_FORMAT
        c4 = ws_sales.cell(row=i, column=4, value=s.get("avg_price"))
        c4.number_format = MONEY_FORMAT
    _autosize(ws_sales)

    # ---------------- 3. История цен ----------------
    ws_prices = wb.create_sheet("История цен")
    headers = ["Дата/время", "Цена, ₽", "Цена со скидкой, ₽", "Скидка, %", "Остаток"]
    for col, h in enumerate(headers, start=1):
        ws_prices.cell(row=1, column=col, value=h)
    _style_header_row(ws_prices, 1, len(headers))
    for i, snap in enumerate(snapshots, start=2):
        ws_prices.cell(row=i, column=1, value=snap.get("recorded_at"))
        c2 = ws_prices.cell(row=i, column=2, value=snap.get("price"))
        c2.number_format = MONEY_FORMAT
        c3 = ws_prices.cell(row=i, column=3, value=snap.get("price_sale"))
        c3.number_format = MONEY_FORMAT
        c4 = ws_prices.cell(row=i, column=4, value=snap.get("sale_percent"))
        c4.number_format = NUMBER_FORMAT
        c5 = ws_prices.cell(row=i, column=5, value=snap.get("stock_total"))
        c5.number_format = NUMBER_FORMAT
    _autosize(ws_prices)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()
