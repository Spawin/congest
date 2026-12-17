"""Dépôt d'une demande : délai, chevauchement, solde, puis routage vers le bon valideur."""

from datetime import date

from django.db import transaction
from django.utils import timezone

from accounts.models import User

from ..exceptions import BusinessRuleError
from ..models import CONSUMING_STATUSES, DayPart, LeaveRequest, LeaveType
from ..policy import ANNUAL_NOTICE_WORKING_DAYS
from .balance import Period, assert_sufficient_balance
from .calendar import add_working_days, end_slot, periods_overlap, start_slot, validate_period


def assert_notice(leave_type: str, start_date: date, today: date) -> None:
    if leave_type == LeaveType.ANNUAL:
        earliest = add_working_days(today, ANNUAL_NOTICE_WORKING_DAYS)
        if start_date < earliest:
            raise BusinessRuleError(
                "notice_too_short",
                f"Un congé annuel doit être demandé {ANNUAL_NOTICE_WORKING_DAYS} jours ouvrés à l'avance "
                f"(début possible au plus tôt le {earliest:%d/%m/%Y}).",
            )
    elif start_date < today:
        raise BusinessRuleError("start_in_past", "La permission ne peut pas commencer dans le passé.")


def assert_no_overlap(user, period: Period, *, exclude_pk=None) -> None:
    new_start = start_slot(period.start_date, period.start_part)
    new_end = end_slot(period.end_date, period.end_part)
    candidates = LeaveRequest.objects.filter(
        requester=user,
        status__in=CONSUMING_STATUSES,
        start_date__lte=period.end_date,
        end_date__gte=period.start_date,
    )
    if exclude_pk:
        candidates = candidates.exclude(pk=exclude_pk)
    for other in candidates:
        if periods_overlap(
            new_start, new_end, start_slot(other.start_date, other.start_part), end_slot(other.end_date, other.end_part)
        ):
            raise BusinessRuleError(
                "overlap",
                f"La période chevauche une autre demande ({other.start_date:%d/%m/%Y} → {other.end_date:%d/%m/%Y}).",
            )


def needs_head_approval(user) -> bool:
    """Chef de service et RH passent directement aux RH. Service sans chef : RH directement."""
    if user.is_hr or user.is_department_head:
        return False
    return user.department is not None and user.department.head_id is not None


@transaction.atomic
def submit_request(
    requester,
    *,
    leave_type: str,
    start_date: date,
    end_date: date,
    start_part: str = DayPart.MORNING,
    end_part: str = DayPart.AFTERNOON,
    comment: str = "",
    today: date | None = None,
) -> LeaveRequest:
    today = today or timezone.localdate()
    if requester.department_id is None:
        raise BusinessRuleError("no_department", "Votre compte n'est rattaché à aucun service.")

    # Verrou sur l'agent : deux dépôts simultanés ne peuvent pas consommer le même solde.
    User.objects.select_for_update().get(pk=requester.pk)

    half_days = validate_period(start_date, start_part, end_date, end_part)
    period = Period(leave_type, start_date, start_part, end_date, end_part)
    assert_notice(leave_type, start_date, today)
    assert_no_overlap(requester, period)
    assert_sufficient_balance(requester, period)

    leave_request = LeaveRequest.objects.create(
        requester=requester,
        leave_type=leave_type,
        start_date=start_date,
        start_part=start_part,
        end_date=end_date,
        end_part=end_part,
        half_days=half_days,
        comment=comment,
    )
    leave_request.submit(needs_head_approval(requester), by=requester, description=comment or None)
    leave_request.save()
    return leave_request
