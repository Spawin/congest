from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils.functional import cached_property

from .constants import HR_GROUP


class Department(models.Model):
    """Service administratif. Le chef est une relation, pas un rôle global."""

    name = models.CharField("nom", max_length=100, unique=True)
    head = models.OneToOneField(
        "accounts.User",
        verbose_name="chef de service",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="headed_department",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "service"
        verbose_name_plural = "services"

    def __str__(self) -> str:
        return self.name

    def clean(self):
        if self.head_id and self.head.department_id != self.pk:
            raise ValidationError({"head": "Le chef doit appartenir au service."})


class User(AbstractUser):
    department = models.ForeignKey(
        Department,
        verbose_name="service",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="members",
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = "utilisateur"

    def __str__(self) -> str:
        return self.get_full_name() or self.username

    @cached_property
    def is_hr(self) -> bool:
        return self.groups.filter(name=HR_GROUP).exists()

    @cached_property
    def is_department_head(self) -> bool:
        return Department.objects.filter(head=self).exists()


class DelegationQuerySet(models.QuerySet):
    def active_on(self, day):
        return self.filter(start_date__lte=day, end_date__gte=day)


class Delegation(models.Model):
    """Intérim : un agent du service valide à la place du chef sur une période."""

    department = models.ForeignKey(
        Department, verbose_name="service", on_delete=models.CASCADE, related_name="delegations"
    )
    delegate = models.ForeignKey(
        User, verbose_name="intérimaire", on_delete=models.PROTECT, related_name="delegations_received"
    )
    start_date = models.DateField("début")
    end_date = models.DateField("fin")
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = DelegationQuerySet.as_manager()

    class Meta:
        ordering = ["-start_date"]
        verbose_name = "intérim"
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="delegation_end_after_start"),
        ]

    def __str__(self) -> str:
        return f"{self.delegate} ({self.start_date} → {self.end_date})"
