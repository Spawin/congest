"""Décisions sur une demande : validation, refus, annulation, interruption.

Chaque décision s'exécute dans une transaction, avec la demande verrouillée.
Les validations d'un même service sont sérialisées par un verrou sur la ligne du service,
ce qui garantit la règle de continuité même si plusieurs validations arrivent en même temps.
"""

from collections import defaultdict
from datetime import date

import rules
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.models import Department

from ..exceptions import BusinessRuleError
from ..models import ABSENCE_STATUSES, PENDING_STATUSES, LeaveRequest, Status
from .calendar import end_slot, iter_half_days, start_slot, validate_period


def _require(perm: str, user, obj) -> None:
    if not rules.has_perm(perm, user, obj):
        raise PermissionDenied("Vous n'êtes pas autorisé à effectuer cette action sur cette demande.")


def _lock_request(pk) -> LeaveRequest:
    return LeaveRequest.objects.select_for_update(of=("self",)).select_related("requester__department").get(pk=pk)


def absence_limit(headcount: int) -> int:
    """Au plus la moitié de l'effectif absente ; au moins une absence tolérée (service d'une personne)."""
    return max(1, headcount // 2)


def assert_service_continuity(leave_request: LeaveRequest) -> None:
    department = leave_request.requester.department
    if department is None:
        return
    headcount = department.members.filter(is_active=True).count()
    limit = absence_limit(headcount)

    requested_days = {
        day
        for day, _ in iter_half_days(
            leave_request.start_date, leave_request.start_part, leave_request.end_date, leave_request.end_part
        )
    }
    others = (
        LeaveRequest.objects.filter(
            requester__department=department,
            requester__is_active=True,
            status__in=ABSENCE_STATUSES,
            start_date__lte=leave_request.end_date,
            end_date__gte=leave_request.start_date,
        )
        .exclude(requester=leave_request.requester)
        .only("requester_id", "start_date", "start_part", "end_date", "end_part")
    )
    absent_by_day: dict[date, set[int]] = defaultdict(set)
    for other in others:
        for day, _ in iter_half_days(other.start_date, other.start_part, other.end_date, other.end_part):
            if day in requested_days:
                absent_by_day[day].add(other.requester_id)

    for day in sorted(requested_days):
        if len(absent_by_day[day]) + 1 > limit:
            raise BusinessRuleError(
                "service_continuity",
                f"Le {day:%d/%m/%Y}, plus de la moitié du service ({limit} sur {headcount} au maximum) serait absente.",
            )


@transaction.atomic
def approve_request(actor, leave_request: LeaveRequest, comment: str = "") -> LeaveRequest:
    department_id = leave_request.requester.department_id
    if department_id:
        # Sérialise toutes les validations du service : le décompte des absences reste exact.
        Department.objects.select_for_update().get(pk=department_id)
    locked = _lock_request(leave_request.pk)

    if locked.status == Status.PENDING_HEAD:
        _require("leaves.approve_as_head", actor, locked)
        assert_service_continuity(locked)
        locked.approve_as_head(by=actor, description=comment or None)
    elif locked.status == Status.PENDING_HR:
        _require("leaves.approve_as_hr", actor, locked)
        assert_service_continuity(locked)
        locked.approve_as_hr(by=actor, description=comment or None)
    else:
        raise BusinessRuleError("not_pending", "Cette demande n'est pas en attente de validation.")
    locked.save()
    return locked


@transaction.atomic
def reject_request(actor, leave_request: LeaveRequest, reason: str) -> LeaveRequest:
    if not reason or not reason.strip():
        raise BusinessRuleError("reason_required", "Un refus doit être motivé.")
    locked = _lock_request(leave_request.pk)
    if locked.status == Status.PENDING_HEAD:
        _require("leaves.approve_as_head", actor, locked)
    elif locked.status == Status.PENDING_HR:
        _require("leaves.approve_as_hr", actor, locked)
    else:
        raise BusinessRuleError("not_pending", "Cette demande n'est pas en attente de validation.")
    locked.reject(by=actor, description=reason.strip())
    locked.save()
    return locked


@transaction.atomic
def cancel_request(actor, leave_request: LeaveRequest, reason: str = "", today: date | None = None) -> LeaveRequest:
    today = today or timezone.localdate()
    locked = _lock_request(leave_request.pk)
    _require("leaves.cancel_request", actor, locked)
    if locked.status not in (*PENDING_STATUSES, Status.APPROVED):
        raise BusinessRuleError("not_cancellable", "Cette demande ne peut plus être annulée.")
    if locked.start_date <= today:
        raise BusinessRuleError("already_started", "Le congé a commencé : seule une interruption RH est possible.")
    locked.cancel(by=actor, description=reason.strip() or None)
    locked.save()
    return locked


@transaction.atomic
def interrupt_request(
    actor, leave_request: LeaveRequest, *, end_date: date, end_part: str, reason: str, today: date | None = None
) -> LeaveRequest:
    today = today or timezone.localdate()
    if not reason or not reason.strip():
        raise BusinessRuleError("reason_required", "Une interruption doit être motivée.")
    locked = _lock_request(leave_request.pk)
    _require("leaves.interrupt_request", actor, locked)
    if locked.status != Status.APPROVED:
        raise BusinessRuleError("not_interruptible", "Seul un congé validé peut être interrompu.")
    if locked.start_date > today:
        raise BusinessRuleError("not_started", "Le congé n'a pas commencé : il doit être annulé, pas interrompu.")
    if locked.end_date < today:
        raise BusinessRuleError("already_finished", "Le congé est déjà terminé.")
    if end_slot(end_date, end_part) >= end_slot(locked.end_date, locked.end_part):
        raise BusinessRuleError("invalid_interruption", "La nouvelle fin doit précéder la fin prévue.")
    if end_slot(end_date, end_part) < start_slot(locked.start_date, locked.start_part):
        raise BusinessRuleError("invalid_interruption", "La nouvelle fin précède le début du congé.")

    half_days = validate_period(locked.start_date, locked.start_part, end_date, end_part)
    locked.interrupt(end_date, end_part, half_days, by=actor, description=reason.strip())
    locked.save()
    return locked
