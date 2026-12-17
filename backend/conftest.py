"""Fixtures partagées. Date de référence des tests : lundi 4 janvier 2027."""

from datetime import date, datetime

import pytest
import time_machine
from django.contrib.auth.models import Group
from django.utils import timezone

from accounts.constants import HR_GROUP
from accounts.models import Department, User
from leaves.models import LeaveRequest

TODAY = date(2027, 1, 4)  # lundi


@pytest.fixture(autouse=True)
def frozen_today():
    with time_machine.travel(datetime(2027, 1, 4, 9, 0, tzinfo=timezone.get_current_timezone()), tick=False):
        yield TODAY


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def make_user(db):
    def _make(username, department=None, *, hr=False, joined=date(2027, 1, 1)):
        user = User.objects.create_user(
            username=username, password="Test1234!", department=department, first_name=username.title()
        )
        user.date_joined = timezone.make_aware(datetime.combine(joined, datetime.min.time()))
        user.save(update_fields=["date_joined"])
        if hr:
            group, _ = Group.objects.get_or_create(name=HR_GROUP)
            user.groups.add(group)
        return User.objects.get(pk=user.pk)

    return _make


@pytest.fixture
def org(make_user):
    """Service Compta : 1 chef + 5 agents (6 personnes, au plus 3 absents). Service RH : 2 gestionnaires."""
    compta = Department.objects.create(name="Compta")
    rh = Department.objects.create(name="RH")
    other = Department.objects.create(name="Info")
    people = {
        "head": make_user("head", compta),
        **{f"agent{i}": make_user(f"agent{i}", compta) for i in range(1, 6)},
        "hr1": make_user("hr1", rh, hr=True),
        "hr2": make_user("hr2", rh, hr=True),
        "other_head": make_user("other_head", other),
    }
    compta.head = people["head"]
    compta.save()
    rh.head = people["hr1"]
    rh.save()
    other.head = people["other_head"]
    other.save()
    # Recharge : les propriétés en cache (is_department_head) doivent refléter les chefs.
    return {key: User.objects.get(pk=user.pk) for key, user in people.items()}


@pytest.fixture
def reload_request():
    def _reload(leave_request) -> LeaveRequest:
        return LeaveRequest.objects.get(pk=leave_request.pk)

    return _reload
