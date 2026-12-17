import rules
from django.utils import timezone
from django_fsm_log.models import StateLog
from rest_framework import serializers

from accounts.models import Delegation, Department, User

from ..models import DayPart, LeaveRequest, LeaveType, Status


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    department = serializers.CharField(source="department.name", default=None)

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "department"]

    def get_full_name(self, user) -> str:
        return user.get_full_name() or user.username


class HistoryEntrySerializer(serializers.ModelSerializer):
    by = serializers.SerializerMethodField()
    state_display = serializers.SerializerMethodField()

    class Meta:
        model = StateLog
        fields = ["id", "timestamp", "by", "transition", "source_state", "state", "state_display", "description"]

    def get_by(self, log) -> str | None:
        return (log.by.get_full_name() or log.by.username) if log.by else None

    def get_state_display(self, log) -> str:
        return Status(log.state).label if log.state in Status.values else log.state


class LeaveRequestSerializer(serializers.ModelSerializer):
    requester = UserSummarySerializer(read_only=True)
    leave_type_display = serializers.CharField(source="get_leave_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    days = serializers.FloatField(read_only=True)
    actions = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "requester",
            "leave_type",
            "leave_type_display",
            "start_date",
            "start_part",
            "end_date",
            "end_part",
            "half_days",
            "days",
            "comment",
            "status",
            "status_display",
            "planned_end_date",
            "planned_end_part",
            "planned_half_days",
            "created_at",
            "actions",
        ]

    def get_actions(self, obj) -> list[str]:
        """Actions que l'utilisateur courant peut tenter : le frontend n'affiche que celles-ci."""
        user = self.context["request"].user
        today = timezone.localdate()
        actions = []
        if obj.status == Status.PENDING_HEAD and rules.has_perm("leaves.approve_as_head", user, obj):
            actions += ["approve", "reject"]
        if obj.status == Status.PENDING_HR and rules.has_perm("leaves.approve_as_hr", user, obj):
            actions += ["approve", "reject"]
        if (
            obj.status in (Status.PENDING_HEAD, Status.PENDING_HR, Status.APPROVED)
            and obj.start_date > today
            and rules.has_perm("leaves.cancel_request", user, obj)
        ):
            actions.append("cancel")
        if (
            obj.status == Status.APPROVED
            and obj.start_date <= today <= obj.end_date
            and rules.has_perm("leaves.interrupt_request", user, obj)
        ):
            actions.append("interrupt")
        return actions


class LeaveRequestDetailSerializer(LeaveRequestSerializer):
    history = serializers.SerializerMethodField()

    class Meta(LeaveRequestSerializer.Meta):
        fields = [*LeaveRequestSerializer.Meta.fields, "history"]

    def get_history(self, obj) -> list[dict]:
        logs = StateLog.objects.for_(obj).select_related("by").order_by("timestamp", "id")
        return HistoryEntrySerializer(logs, many=True).data


class PeriodSerializer(serializers.Serializer):
    start_date = serializers.DateField()
    start_part = serializers.ChoiceField(choices=DayPart.choices, default=DayPart.MORNING)
    end_date = serializers.DateField()
    end_part = serializers.ChoiceField(choices=DayPart.choices, default=DayPart.AFTERNOON)


class LeaveRequestCreateSerializer(PeriodSerializer):
    leave_type = serializers.ChoiceField(choices=LeaveType.choices)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")


class ApproveSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000)


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")


class InterruptSerializer(serializers.Serializer):
    end_date = serializers.DateField()
    end_part = serializers.ChoiceField(choices=DayPart.choices)
    reason = serializers.CharField(max_length=1000)


class BalanceSerializer(serializers.Serializer):
    """Soldes exposés en jours (les calculs internes sont en demi-journées)."""

    year = serializers.IntegerField()
    carried_over = serializers.SerializerMethodField()
    carried_over_used = serializers.SerializerMethodField()
    carried_over_available = serializers.SerializerMethodField()
    carried_over_deadline = serializers.DateField()
    carried_over_expired = serializers.BooleanField()
    annual = serializers.SerializerMethodField()
    annual_used = serializers.SerializerMethodField()
    annual_available = serializers.SerializerMethodField()
    exceptional_limit = serializers.SerializerMethodField()
    exceptional_used = serializers.SerializerMethodField()
    exceptional_available = serializers.SerializerMethodField()
    pending = serializers.SerializerMethodField()

    def _days(self, value: int) -> float:
        return value / 2

    def get_carried_over(self, b) -> float:
        return self._days(b.carried_over)

    def get_carried_over_used(self, b) -> float:
        return self._days(b.carried_over_used)

    def get_carried_over_available(self, b) -> float:
        return self._days(b.carried_over_available)

    def get_annual(self, b) -> float:
        return self._days(b.annual)

    def get_annual_used(self, b) -> float:
        return self._days(b.annual_used)

    def get_annual_available(self, b) -> float:
        return self._days(b.annual_available)

    def get_exceptional_limit(self, b) -> float:
        return self._days(b.exceptional_limit)

    def get_exceptional_used(self, b) -> float:
        return self._days(b.exceptional_used)

    def get_exceptional_available(self, b) -> float:
        return self._days(b.exceptional_available)

    def get_pending(self, b) -> float:
        return self._days(b.pending)


class DepartmentSerializer(serializers.ModelSerializer):
    head = UserSummarySerializer(read_only=True)

    class Meta:
        model = Department
        fields = ["id", "name", "head"]


class DelegationSerializer(serializers.ModelSerializer):
    delegate = UserSummarySerializer(read_only=True)
    delegate_id = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True), write_only=True)

    class Meta:
        model = Delegation
        fields = ["id", "department", "delegate", "delegate_id", "start_date", "end_date", "created_at"]
        read_only_fields = ["department", "created_at"]
