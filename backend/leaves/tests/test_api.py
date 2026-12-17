from datetime import date

import pytest
from rest_framework.test import APIClient

from leaves.models import Status

from .helpers import make_leave

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_for():
    def _client(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    return _client


def test_anonymous_access_is_refused():
    assert APIClient().get("/api/leave-requests/").status_code == 403


def test_login_flow_with_csrf(org):
    client = APIClient(enforce_csrf_checks=True)
    assert client.get("/api/auth/me/").json() == {"authenticated": False}
    token = client.cookies["csrftoken"].value
    response = client.post(
        "/api/auth/login/", {"username": "agent1", "password": "Test1234!"}, format="json", HTTP_X_CSRFTOKEN=token
    )
    assert response.status_code == 200
    assert response.json()["user"]["username"] == "agent1"


def test_login_without_csrf_token_is_refused(org):
    client = APIClient(enforce_csrf_checks=True)
    response = client.post("/api/auth/login/", {"username": "agent1", "password": "Test1234!"}, format="json")
    assert response.status_code == 403


def test_wrong_password(org):
    response = APIClient().post("/api/auth/login/", {"username": "agent1", "password": "bad"}, format="json")
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_credentials"


def test_create_request_returns_status_and_history(org, client_for):
    response = client_for(org["agent1"]).post(
        "/api/leave-requests/",
        {"leave_type": "annual", "start_date": "2027-01-11", "end_date": "2027-01-12"},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == Status.PENDING_HEAD
    assert body["days"] == 2
    assert body["history"][0]["transition"] == "submit"
    assert "cancel" in body["actions"]


def test_business_rule_violation_returns_code(org, client_for):
    response = client_for(org["agent1"]).post(
        "/api/leave-requests/",
        {"leave_type": "annual", "start_date": "2027-01-05", "end_date": "2027-01-05"},
        format="json",
    )
    assert response.status_code == 400
    assert response.json()["code"] == "notice_too_short"


def test_agent_cannot_see_a_colleague_request(org, client_for):
    leave = make_leave(org["agent2"], date(2027, 1, 11), date(2027, 1, 12), status=Status.PENDING_HEAD)
    client = client_for(org["agent1"])
    assert client.get(f"/api/leave-requests/{leave.pk}/").status_code == 404
    assert client.post(f"/api/leave-requests/{leave.pk}/approve/", {}, format="json").status_code == 404


def test_agent_cannot_approve_own_request(org, client_for):
    leave = make_leave(org["agent1"], date(2027, 1, 11), date(2027, 1, 12), status=Status.PENDING_HEAD)
    assert client_for(org["agent1"]).post(f"/api/leave-requests/{leave.pk}/approve/", {}).status_code == 403


def test_head_sees_and_approves_department_requests(org, client_for):
    leave = make_leave(org["agent1"], date(2027, 1, 11), date(2027, 1, 12), status=Status.PENDING_HEAD)
    client = client_for(org["head"])
    pending = client.get("/api/leave-requests/approvals/").json()
    assert [item["id"] for item in pending] == [leave.pk]
    response = client.post(f"/api/leave-requests/{leave.pk}/approve/", {"comment": "OK"}, format="json")
    assert response.status_code == 200
    assert response.json()["status"] == Status.PENDING_HR


def test_reject_requires_reason_at_api_level(org, client_for):
    leave = make_leave(org["agent1"], date(2027, 1, 11), date(2027, 1, 12), status=Status.PENDING_HEAD)
    assert client_for(org["head"]).post(f"/api/leave-requests/{leave.pk}/reject/", {}).status_code == 400


def test_balance_is_expressed_in_days(org, client_for):
    make_leave(org["agent1"], date(2027, 1, 11), date(2027, 1, 12))
    body = client_for(org["agent1"]).get("/api/balance/?year=2027").json()
    assert body["annual_used"] == 2
    assert body["annual_available"] == 23


def test_planning_is_restricted_to_managers(org, client_for):
    department_id = org["head"].department_id
    make_leave(org["agent1"], date(2027, 1, 11), date(2027, 1, 12))
    response = client_for(org["head"]).get(
        f"/api/departments/{department_id}/planning/?start=2027-01-11&end=2027-01-15"
    )
    assert response.status_code == 200
    assert len(response.json()["working_days"]) == 5
    assert client_for(org["agent1"]).get(f"/api/departments/{department_id}/planning/").status_code == 404
    assert client_for(org["hr1"]).get(f"/api/departments/{department_id}/planning/").status_code == 200


def test_head_creates_delegation_for_department_member(org, client_for):
    client = client_for(org["head"])
    response = client.post(
        "/api/delegations/",
        {"delegate_id": org["agent2"].pk, "start_date": "2027-01-04", "end_date": "2027-01-08"},
        format="json",
    )
    assert response.status_code == 201
    response = client.post(
        "/api/delegations/",
        {"delegate_id": org["hr1"].pk, "start_date": "2027-02-01", "end_date": "2027-02-05"},
        format="json",
    )
    assert response.json()["code"] == "invalid_delegate"


def test_agent_cannot_create_delegation(org, client_for):
    response = client_for(org["agent1"]).post(
        "/api/delegations/",
        {"delegate_id": org["agent2"].pk, "start_date": "2027-01-04", "end_date": "2027-01-08"},
        format="json",
    )
    assert response.status_code == 403


def test_preview_counts_working_days(org, client_for):
    response = client_for(org["agent1"]).get(
        "/api/leave-requests/preview/?start_date=2027-01-08&end_date=2027-01-11&end_part=morning"
    )
    assert response.json() == {"half_days": 3, "days": 1.5}
