import rules
from django.utils import timezone

from accounts.constants import HR_GROUP
from accounts.models import Delegation, Department

is_hr = rules.is_group_member(HR_GROUP)


@rules.predicate
def is_requester(user, leave_request) -> bool:
    return leave_request is not None and leave_request.requester_id == user.id


def manages_department(user, department_id) -> bool:
    """Chef du service, ou intérimaire actif aujourd'hui."""
    if not department_id:
        return False
    if Department.objects.filter(pk=department_id, head=user).exists():
        return True
    return (
        Delegation.objects.active_on(timezone.localdate()).filter(department_id=department_id, delegate=user).exists()
    )


@rules.predicate
def is_department_approver(user, leave_request) -> bool:
    return leave_request is not None and manages_department(user, leave_request.requester.department_id)


@rules.predicate
def is_department_manager(user, department) -> bool:
    return department is not None and manages_department(user, department.pk)


@rules.predicate
def is_department_head(user, department) -> bool:
    return department is not None and department.head_id == user.id


rules.add_perm("leaves.approve_as_head", is_department_approver & ~is_requester)
rules.add_perm("leaves.approve_as_hr", is_hr & ~is_requester)
rules.add_perm("leaves.cancel_request", is_requester)
rules.add_perm("leaves.interrupt_request", is_hr & ~is_requester)
rules.add_perm("leaves.view_request", is_requester | is_department_approver | is_hr)
rules.add_perm("accounts.view_planning", is_department_manager | is_hr)
rules.add_perm("accounts.manage_delegations", is_department_head)
