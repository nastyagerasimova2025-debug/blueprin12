"""Простые тренды по дневной статистике продаж."""
from __future__ import annotations

from typing import Any


def sales_trend(stats: list[dict[str, Any]]) -> dict[str, Any]:
    """Сравнивает первую и вторую половину периода и возвращает тренд."""
    if len(stats) < 4:
        return {"direction": "flat", "change_pct": 0, "label": "Недостаточно данных"}

    half = len(stats) // 2
    first = sum(s["sales_count"] for s in stats[:half])
    second = sum(s["sales_count"] for s in stats[half:])

    if first == 0 and second == 0:
        return {"direction": "flat", "change_pct": 0, "label": "Без изменений"}
    if first == 0:
        return {"direction": "up", "change_pct": 100, "label": "Растут"}

    change_pct = round((second - first) / first * 100)
    if change_pct >= 10:
        direction = "up"
        label = f"▲ Растут (+{change_pct}% за период)"
    elif change_pct <= -10:
        direction = "down"
        label = f"▼ Падают ({change_pct}% за период)"
    else:
        direction = "flat"
        label = "→ Стабильны"

    return {"direction": direction, "change_pct": change_pct, "label": label}
