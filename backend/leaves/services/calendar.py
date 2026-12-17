"""Décompte des jours ouvrés en demi-journées. Module pur : aucune requête en base."""

from collections.abc import Iterator
from datetime import date, timedelta

from ..exceptions import BusinessRuleError
from ..models import DayPart

Slot = tuple[date, int]  # (jour, 0 = matin | 1 = après-midi)


def is_working_day(day: date) -> bool:
    return day.weekday() < 5  # du lundi au vendredi


def start_slot(start_date: date, start_part: str) -> Slot:
    return (start_date, 0 if start_part == DayPart.MORNING else 1)


def end_slot(end_date: date, end_part: str) -> Slot:
    return (end_date, 0 if end_part == DayPart.MORNING else 1)


def iter_half_days(start_date: date, start_part: str, end_date: date, end_part: str) -> Iterator[Slot]:
    """Demi-journées ouvrées de la période, bornes incluses, dans l'ordre chronologique."""
    first, last = start_slot(start_date, start_part), end_slot(end_date, end_part)
    day = start_date
    while day <= end_date:
        if is_working_day(day):
            for half in (0, 1):
                if first <= (day, half) <= last:
                    yield (day, half)
        day += timedelta(days=1)


def count_half_days(start_date: date, start_part: str, end_date: date, end_part: str) -> int:
    return sum(1 for _ in iter_half_days(start_date, start_part, end_date, end_part))


def add_working_days(day: date, count: int) -> date:
    """Jour ouvré situé `count` jours ouvrés après `day`."""
    current = day
    while count > 0:
        current += timedelta(days=1)
        if is_working_day(current):
            count -= 1
    return current


def validate_period(start_date: date, start_part: str, end_date: date, end_part: str) -> int:
    """Vérifie la cohérence de la période et renvoie le nombre de demi-journées décomptées."""
    if start_slot(start_date, start_part) > end_slot(end_date, end_part):
        raise BusinessRuleError("invalid_period", "La fin de la période précède son début.")
    half_days = count_half_days(start_date, start_part, end_date, end_part)
    if half_days == 0:
        raise BusinessRuleError("no_working_day", "La période ne contient aucun jour ouvré.")
    return half_days


def periods_overlap(a_start: Slot, a_end: Slot, b_start: Slot, b_end: Slot) -> bool:
    return a_start <= b_end and b_start <= a_end
