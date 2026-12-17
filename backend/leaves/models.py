from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _
from django_fsm import RETURN_VALUE, ConcurrentTransitionMixin, FSMField, transition
from django_fsm_log.decorators import fsm_log_by, fsm_log_description

from .policy import MAX_CARRY_OVER_HALF_DAYS


class LeaveType(models.TextChoices):
    ANNUAL = "annual", _("Congé annuel")
    EXCEPTIONAL = "exceptional", _("Permission exceptionnelle")

class DayPart(models.TextChoices):
    MORNING = "morning", _("Matin")
    AFTERNOON = "afternoon", _("Après-midi")

class Status(models.TextChoices):
    DRAFT = "draft", _("Brouillon")
    PENDING_HEAD = "pending_head", _("En attente de l'administrateur")
    PENDING_HR = "pending_hr", _("En attente du service RH")
    APPROVED = "approved", _("Approuvé")
    REJECTED = "rejected", _("Rejeté")
    CANCELLED = "cancelled", _("Annulé")
    INTERRUPTED = "interrupted", _("Interrompu")

# Demandes qui réservent du solde et occupent la période de l'agent.
CONSUMING_STATUSES = (Status.PENDING_HEAD, Status.PENDING_HR, Status.APPROVED, Status.INTERRUPTED)
# Demandes comptées comme absences pour la règle de continuité du service.
ABSENCE_STATUSES = (Status.PENDING_HR, Status.APPROVED, Status.INTERRUPTED)
PENDING_STATUSES = (Status.PENDING_HEAD, Status.PENDING_HR)


class LeaveRequest(ConcurrentTransitionMixin, models.Model):
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="demandeur", on_delete=models.PROTECT, related_name="leave_requests"
    )
    leave_type = models.CharField("type", max_length=12, choices=LeaveType.choices)
    start_date = models.DateField("début")
    start_part = models.CharField(max_length=9, choices=DayPart.choices, default=DayPart.MORNING)
    end_date = models.DateField("fin")
    end_part = models.CharField(max_length=9, choices=DayPart.choices, default=DayPart.AFTERNOON)
    half_days = models.PositiveSmallIntegerField("demi-journées décomptées")
    comment = models.TextField("commentaire", blank=True)
    status = FSMField("statut", default=Status.DRAFT, choices=Status.choices, protected=True, db_index=True)
    # Renseignés uniquement en cas d'interruption : le prévu est conservé, le réel remplace end_*.
    planned_end_date = models.DateField(null=True, blank=True)
    planned_end_part = models.CharField(max_length=9, choices=DayPart.choices, blank=True)
    planned_half_days = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date", "-id"]
        verbose_name = "demande de congé"
        verbose_name_plural = "demandes de congé"
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="leave_end_after_start"),
        ]
        indexes = [models.Index(fields=["requester", "start_date", "end_date"])]

    def __str__(self) -> str:
        return f"{self.requester} : {self.start_date} → {self.end_date} ({self.get_status_display()})"

    @property
    def days(self) -> float:
        return self.half_days / 2

    # --- Transitions : seules voies de modification du statut (champ protégé) ---

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=Status.DRAFT, target=RETURN_VALUE(Status.PENDING_HEAD, Status.PENDING_HR))
    def submit(self, needs_head_approval: bool, by=None, description=None):
        return Status.PENDING_HEAD if needs_head_approval else Status.PENDING_HR

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=Status.PENDING_HEAD, target=Status.PENDING_HR)
    def approve_as_head(self, by=None, description=None):
        pass

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=Status.PENDING_HR, target=Status.APPROVED)
    def approve_as_hr(self, by=None, description=None):
        pass

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=[Status.PENDING_HEAD, Status.PENDING_HR], target=Status.REJECTED)
    def reject(self, by=None, description=None):
        pass

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=[*PENDING_STATUSES, Status.APPROVED], target=Status.CANCELLED)
    def cancel(self, by=None, description=None):
        pass

    @fsm_log_by
    @fsm_log_description
    @transition(field=status, source=Status.APPROVED, target=Status.INTERRUPTED)
    def interrupt(self, end_date, end_part, half_days, by=None, description=None):
        self.planned_end_date = self.end_date
        self.planned_end_part = self.end_part
        self.planned_half_days = self.half_days
        self.end_date = end_date
        self.end_part = end_part
        self.half_days = half_days


class OpeningBalance(models.Model):
    """Report repris à la mise en service (soldes papier). Les années suivantes sont calculées."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="opening_balances")
    year = models.PositiveSmallIntegerField("année")
    carried_over_half_days = models.PositiveSmallIntegerField("report (demi-journées)", default=0)

    class Meta:
        verbose_name = "solde d'ouverture"
        verbose_name_plural = "soldes d'ouverture"
        constraints = [
            models.UniqueConstraint(fields=["user", "year"], name="one_opening_balance_per_year"),
            models.CheckConstraint(
                condition=Q(carried_over_half_days__lte=MAX_CARRY_OVER_HALF_DAYS), name="opening_balance_within_cap"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user} {self.year} : {self.carried_over_half_days / 2} j reportés"
