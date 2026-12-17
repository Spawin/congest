"""Requêtes de lecture. Chaque utilisateur ne voit que ce que ses droits lui permettent."""

from django.db.models import Q
from django.utils import timezone

from accounts.models import Delegation, Department

from ..models import LeaveRequest, Status


def managed_department_ids(user) -> set[int]:
    """Services dont l'utilisateur est chef, ou intérimaire actif aujourd'hui."""
    ids = set(Department.objects.filter(head=user).values_list("pk", flat=True))
    ids |= set(
        Delegation.objects.active_on(timezone.localdate()).filter(delegate=user).values_list("department_id", flat=True)
    )
    return ids


def _base():
    return LeaveRequest.objects.select_related("requester__department").exclude(status=Status.DRAFT)


def visible_requests(user):
    if user.is_hr:
        return _base()
    return _base().filter(Q(requester=user) | Q(requester__department_id__in=managed_department_ids(user)))


def requests_to_decide(user):
    """Demandes sur lesquelles l'utilisateur peut statuer maintenant (jamais les siennes)."""
    condition = Q(status=Status.PENDING_HEAD, requester__department_id__in=managed_department_ids(user))
    if user.is_hr:
        condition |= Q(status=Status.PENDING_HR)
    return _base().filter(condition).exclude(requester=user).order_by("start_date")


def ongoing_leaves(user):
    """Congés validés en cours ou à venir : base de travail des RH pour une interruption."""
    if not user.is_hr:
        return LeaveRequest.objects.none()
    today = timezone.localdate()
    return _base().filter(status=Status.APPROVED, start_date__lte=today, end_date__gte=today).order_by("end_date")


def manageable_departments(user):
    if user.is_hr:
        return Department.objects.all()
    return Department.objects.filter(pk__in=managed_department_ids(user))
