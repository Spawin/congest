from django.contrib import admin
from django_fsm_log.admin import StateLogInline

from .models import LeaveRequest, OpeningBalance


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    """Consultation seule : toute décision passe par l'API et ses règles."""

    list_display = ("requester", "leave_type", "start_date", "end_date", "half_days", "status")
    list_filter = ("status", "leave_type", "requester__department")
    search_fields = ("requester__username", "requester__last_name")
    inlines = [StateLogInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OpeningBalance)
class OpeningBalanceAdmin(admin.ModelAdmin):
    list_display = ("user", "year", "carried_over_half_days")
    list_filter = ("year",)
