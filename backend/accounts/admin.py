from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Delegation, Department, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "first_name", "last_name", "department", "is_active")
    list_filter = ("department", "groups", "is_active")
    fieldsets = BaseUserAdmin.fieldsets + (("Service", {"fields": ("department",)}),)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "head")
    autocomplete_fields = ("head",)
    search_fields = ("name",)


@admin.register(Delegation)
class DelegationAdmin(admin.ModelAdmin):
    list_display = ("department", "delegate", "start_date", "end_date", "created_by")
    list_filter = ("department",)
