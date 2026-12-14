"""Cuadrícula de un mes (lunes a domingo) con las competiciones de cada día."""

import calendar
from datetime import date, timedelta

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def shift(year, month, delta):
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_title(year, month):
    return f"{MONTHS[month - 1].capitalize()} {year}"


def events_by_day(events, year, month):
    """{día: [eventos]} del mes. Cada evento: dict con name, start (ISO), end (ISO, opcional) y status; los de varios días ocupan todos."""
    out = {}
    for e in events:
        try:
            start = date.fromisoformat(str(e["start"])[:10])
            end = date.fromisoformat(str(e.get("end") or e["start"])[:10])
        except ValueError:
            continue
        day = start
        while day <= max(start, end) and (day - start).days < 31:
            if (day.year, day.month) == (year, month):
                out.setdefault(day.day, []).append(e)
            day += timedelta(days=1)
    return out


def weeks(year, month):
    """Semanas del mes como listas de 7 días (0 = fuera del mes)."""
    return calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
