from datetime import date, timedelta

import rules
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Delegation, Department

from ..exceptions import BusinessRuleError
from ..models import ABSENCE_STATUSES, PENDING_STATUSES, LeaveRequest
from ..policy import MAX_PLANNING_DAYS
from ..services import approval, delegation, queries
from ..services.balance import compute_balance
from ..services.calendar import is_working_day, validate_period
from ..services.submission import submit_request
from . import serializers as s


class LeaveRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Demandes de congé. La liste renvoie les demandes de l'utilisateur connecté."""

    queryset = LeaveRequest.objects.none()
    filterset_fields = ["status", "leave_type"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return LeaveRequest.objects.none()
        user = self.request.user
        if self.action == "list":
            return queries.visible_requests(user).filter(requester=user)
        return queries.visible_requests(user)

    def get_serializer_class(self):
        return s.LeaveRequestDetailSerializer if self.action == "retrieve" else s.LeaveRequestSerializer

    def _respond(self, leave_request, code=status.HTTP_200_OK):
        leave_request = self.get_queryset().get(pk=leave_request.pk)
        return Response(
            s.LeaveRequestDetailSerializer(leave_request, context={"request": self.request}).data, status=code
        )

    @extend_schema(request=s.LeaveRequestCreateSerializer, responses=s.LeaveRequestDetailSerializer)
    def create(self, request):
        payload = s.LeaveRequestCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        leave_request = submit_request(request.user, **payload.validated_data)
        return self._respond(leave_request, status.HTTP_201_CREATED)

    @extend_schema(request=s.ApproveSerializer, responses=s.LeaveRequestDetailSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        payload = s.ApproveSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        leave_request = approval.approve_request(request.user, self.get_object(), payload.validated_data["comment"])
        return self._respond(leave_request)

    @extend_schema(request=s.ReasonSerializer, responses=s.LeaveRequestDetailSerializer)
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        payload = s.ReasonSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        leave_request = approval.reject_request(request.user, self.get_object(), payload.validated_data["reason"])
        return self._respond(leave_request)

    @extend_schema(request=s.CancelSerializer, responses=s.LeaveRequestDetailSerializer)
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        payload = s.CancelSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        leave_request = approval.cancel_request(request.user, self.get_object(), payload.validated_data["reason"])
        return self._respond(leave_request)

    @extend_schema(request=s.InterruptSerializer, responses=s.LeaveRequestDetailSerializer)
    @action(detail=True, methods=["post"])
    def interrupt(self, request, pk=None):
        payload = s.InterruptSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        leave_request = approval.interrupt_request(request.user, self.get_object(), **payload.validated_data)
        return self._respond(leave_request)

    @extend_schema(responses=s.LeaveRequestSerializer(many=True))
    @action(detail=False, methods=["get"])
    def approvals(self, request):
        """Demandes en attente sur lesquelles l'utilisateur peut statuer."""
        data = s.LeaveRequestSerializer(
            queries.requests_to_decide(request.user), many=True, context={"request": request}
        )
        return Response(data.data)

    @extend_schema(responses=s.LeaveRequestSerializer(many=True))
    @action(detail=False, methods=["get"])
    def ongoing(self, request):
        """Congés en cours (RH) : point d'entrée pour une interruption."""
        data = s.LeaveRequestSerializer(queries.ongoing_leaves(request.user), many=True, context={"request": request})
        return Response(data.data)

    @extend_schema(parameters=[s.PeriodSerializer])
    @action(detail=False, methods=["get"])
    def preview(self, request):
        """Nombre de jours décomptés pour une période, calculé par le backend."""
        payload = s.PeriodSerializer(data=request.query_params)
        payload.is_valid(raise_exception=True)
        half_days = validate_period(**payload.validated_data)
        return Response({"half_days": half_days, "days": half_days / 2})


class BalanceView(APIView):
    @extend_schema(parameters=[OpenApiParameter("year", int)], responses=s.BalanceSerializer)
    def get(self, request):
        try:
            year = int(request.query_params.get("year", timezone.localdate().year))
        except ValueError as exc:
            raise ValidationError({"year": "Année invalide."}) from exc
        return Response(s.BalanceSerializer(compute_balance(request.user, year)).data)


class DepartmentViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Services que l'utilisateur peut superviser (chef, intérimaire ou RH)."""

    serializer_class = s.DepartmentSerializer
    queryset = Department.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Department.objects.none()
        return queries.manageable_departments(self.request.user).select_related("head__department")

    @extend_schema(
        parameters=[OpenApiParameter("start", date), OpenApiParameter("end", date)],
        responses={200: dict},
    )
    @action(detail=True, methods=["get"])
    def planning(self, request, pk=None):
        department = self.get_object()
        if not rules.has_perm("accounts.view_planning", request.user, department):
            raise PermissionDenied
        today = timezone.localdate()
        try:
            start = date.fromisoformat(request.query_params.get("start", today.replace(day=1).isoformat()))
            end = date.fromisoformat(request.query_params.get("end", (start + timedelta(days=30)).isoformat()))
        except ValueError as exc:
            raise ValidationError({"detail": "Dates invalides (format AAAA-MM-JJ)."}) from exc
        if end < start or (end - start).days > MAX_PLANNING_DAYS:
            raise BusinessRuleError("invalid_period", f"Période invalide (au plus {MAX_PLANNING_DAYS} jours).")

        members = department.members.filter(is_active=True).order_by("last_name", "first_name")
        leaves = LeaveRequest.objects.filter(
            requester__in=members,
            status__in=(*ABSENCE_STATUSES, *PENDING_STATUSES),
            start_date__lte=end,
            end_date__gte=start,
        ).order_by("start_date")
        by_member: dict[int, list] = {}
        for leave in leaves:
            by_member.setdefault(leave.requester_id, []).append(
                {
                    "id": leave.id,
                    "leave_type": leave.leave_type,
                    "status": leave.status,
                    "status_display": leave.get_status_display(),
                    "start_date": leave.start_date,
                    "start_part": leave.start_part,
                    "end_date": leave.end_date,
                    "end_part": leave.end_part,
                }
            )
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        return Response(
            {
                "department": s.DepartmentSerializer(department).data,
                "start": start,
                "end": end,
                "working_days": [d for d in days if is_working_day(d)],
                "members": [{**s.UserSummarySerializer(m).data, "absences": by_member.get(m.id, [])} for m in members],
            }
        )

    @extend_schema(responses=s.UserSummarySerializer(many=True))
    @action(detail=True, methods=["get"])
    def members(self, request, pk=None):
        department = self.get_object()
        members = department.members.filter(is_active=True).select_related("department")
        return Response(s.UserSummarySerializer(members, many=True).data)


class DelegationViewSet(mixins.ListModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Intérims du service dont l'utilisateur est chef."""

    serializer_class = s.DelegationSerializer
    queryset = Delegation.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Delegation.objects.none()
        return Delegation.objects.filter(department__head=self.request.user).select_related("delegate__department")

    @extend_schema(request=s.DelegationSerializer, responses=s.DelegationSerializer)
    def create(self, request):
        payload = s.DelegationSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        created = delegation.create_delegation(
            request.user,
            delegate=payload.validated_data["delegate_id"],
            start_date=payload.validated_data["start_date"],
            end_date=payload.validated_data["end_date"],
        )
        return Response(s.DelegationSerializer(created).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        delegation.end_delegation(self.request.user, instance)
