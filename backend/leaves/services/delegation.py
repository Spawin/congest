from datetime import date

import rules
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.models import Delegation, Department

from ..exceptions import BusinessRuleError


@transaction.atomic
def create_delegation(actor, *, delegate, start_date: date, end_date: date, today: date | None = None) -> Delegation:
    today = today or timezone.localdate()
    department = Department.objects.select_for_update().filter(head=actor).first()
    if department is None or not rules.has_perm("accounts.manage_delegations", actor, department):
        raise PermissionDenied("Seul un chef de service peut désigner un intérimaire.")
    if delegate.pk == actor.pk:
        raise BusinessRuleError("invalid_delegate", "Le chef ne peut pas être son propre intérimaire.")
    if delegate.department_id != department.pk or not delegate.is_active:
        raise BusinessRuleError("invalid_delegate", "L'intérimaire doit être un agent actif du service.")
    if end_date < start_date:
        raise BusinessRuleError("invalid_period", "La fin de l'intérim précède son début.")
    if end_date < today:
        raise BusinessRuleError("invalid_period", "L'intérim ne peut pas être entièrement dans le passé.")
    if department.delegations.filter(start_date__lte=end_date, end_date__gte=start_date).exists():
        raise BusinessRuleError("delegation_overlap", "Un intérim existe déjà sur cette période.")
    return Delegation.objects.create(
        department=department, delegate=delegate, start_date=start_date, end_date=end_date, created_by=actor
    )


@transaction.atomic
def end_delegation(actor, delegation: Delegation, today: date | None = None) -> None:
    today = today or timezone.localdate()
    if not rules.has_perm("accounts.manage_delegations", actor, delegation.department):
        raise PermissionDenied("Seul le chef du service peut mettre fin à cet intérim.")
    if delegation.start_date > today:
        delegation.delete()
    elif delegation.end_date >= today:
        delegation.end_date = today
        delegation.save(update_fields=["end_date"])
    else:
        raise BusinessRuleError("delegation_finished", "Cet intérim est déjà terminé.")
