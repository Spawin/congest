from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import BalanceView, DelegationViewSet, DepartmentViewSet, LeaveRequestViewSet

router = DefaultRouter()
router.register("leave-requests", LeaveRequestViewSet, basename="leave-request")
router.register("departments", DepartmentViewSet, basename="department")
router.register("delegations", DelegationViewSet, basename="delegation")

urlpatterns = [
    path("balance/", BalanceView.as_view(), name="balance"),
    *router.urls,
]
