"""Calcul des soldes. Aucun compteur n'est stocké : tout est recalculé depuis les demandes."""

from dataclasses import dataclass
from datetime import date

from django.utils import timezone

from ..exceptions import BusinessRuleError
from ..models import CONSUMING_STATUSES, PENDING_STATUSES, LeaveRequest, LeaveType, OpeningBalance
from ..policy import ANNUAL_HALF_DAYS, CARRY_OVER_DEADLINE, EXCEPTIONAL_MAX_HALF_DAYS, MAX_CARRY_OVER_HALF_DAYS
from .calendar import iter_half_days


@dataclass(frozen=True)
class Period:
    leave_type: str
    start_date: date
    start_part: str
    end_date: date
    end_part: str
    pending: bool = True


@dataclass(frozen=True)
class Balance:
    year: int
    carried_over: int
    carried_over_used: int
    carried_over_deadline: date
    annual: int
    annual_used: int
    exceptional_limit: int
    exceptional_used: int
    pending: int
    today: date

    @property
    def carried_over_expired(self) -> bool:
        return self.today > self.carried_over_deadline

    @property
    def carried_over_available(self) -> int:
        return 0 if self.carried_over_expired else self.carried_over - self.carried_over_used

    @property
    def annual_available(self) -> int:
        return self.annual - self.annual_used

    @property
    def exceptional_available(self) -> int:
        return self.exceptional_limit - self.exceptional_used


def carry_over_deadline(year: int) -> date:
    return date(year, *CARRY_OVER_DEADLINE)


def _periods(user, year: int, exclude_pk=None) -> list[Period]:
    qs = LeaveRequest.objects.filter(
        requester=user,
        status__in=CONSUMING_STATUSES,
        start_date__lte=date(year, 12, 31),
        end_date__gte=date(year, 1, 1),
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return [
        Period(r.leave_type, r.start_date, r.start_part, r.end_date, r.end_part, r.status in PENDING_STATUSES)
        for r in qs.only("leave_type", "start_date", "start_part", "end_date", "end_part", "status")
    ]


def carried_over(user, year: int) -> int:
    """Report disponible au 1er janvier de `year`.

    Priorité au solde d'ouverture saisi ; sinon calcul à partir de l'année précédente :
    min(10 jours, jours annuels non pris). Aucun report avant l'année d'arrivée de l'agent.
    """
    opening = OpeningBalance.objects.filter(user=user, year=year).first()
    if opening:
        return opening.carried_over_half_days
    if year <= timezone.localtime(user.date_joined).year:
        return 0
    previous = compute_balance(user, year - 1)
    return min(MAX_CARRY_OVER_HALF_DAYS, max(0, previous.annual_available))


def compute_balance(user, year: int, *, extra: Period | None = None, exclude_pk=None, today: date | None = None):
    """Répartit chaque demi-journée de l'année, dans l'ordre chronologique.

    Les jours reportés sont consommés en premier, uniquement pour les jours jusqu'au 31 mars.
    """
    periods = _periods(user, year, exclude_pk)
    if extra:
        periods.append(extra)

    annual_slots, exceptional_used, pending = [], 0, 0
    for period in periods:
        for day, _ in iter_half_days(period.start_date, period.start_part, period.end_date, period.end_part):
            if day.year != year:
                continue
            pending += period.pending
            if period.leave_type == LeaveType.ANNUAL:
                annual_slots.append(day)
            else:
                exceptional_used += 1

    carried = carried_over(user, year)
    deadline = carry_over_deadline(year)
    carried_used = annual_used = 0
    for day in sorted(annual_slots):
        if day <= deadline and carried_used < carried:
            carried_used += 1
        else:
            annual_used += 1

    return Balance(
        year=year,
        carried_over=carried,
        carried_over_used=carried_used,
        carried_over_deadline=deadline,
        annual=ANNUAL_HALF_DAYS,
        annual_used=annual_used,
        exceptional_limit=EXCEPTIONAL_MAX_HALF_DAYS,
        exceptional_used=exceptional_used,
        pending=pending,
        today=today or timezone.localdate(),
    )


def assert_sufficient_balance(user, period: Period, *, exclude_pk=None) -> None:
    """Simule l'ajout de la demande (demandes en attente comprises) sur chaque année touchée."""
    for year in range(period.start_date.year, period.end_date.year + 1):
        balance = compute_balance(user, year, extra=period, exclude_pk=exclude_pk)
        if period.leave_type == LeaveType.ANNUAL and balance.annual_used > balance.annual:
            raise BusinessRuleError(
                "insufficient_balance",
                f"Solde de congé annuel insuffisant pour {year} (demandes en attente comprises).",
            )
        if period.leave_type == LeaveType.EXCEPTIONAL and balance.exceptional_used > balance.exceptional_limit:
            raise BusinessRuleError(
                "exceptional_limit_reached",
                f"Plafond de 10 jours de permission exceptionnelle dépassé pour {year}.",
            )
