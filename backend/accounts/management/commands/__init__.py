"""Données de démonstration. Idempotent : peut être relancé à chaque démarrage."""

import os
from datetime import date, timedelta

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.constants import HR_GROUP
from accounts.models import Delegation, Department, User
from leaves.models import DayPart, LeaveRequest, LeaveType, OpeningBalance
from leaves.services.approval import approve_request
from leaves.services.calendar import add_working_days
from leaves.services.submission import submit_request

# service -> (chef, [agents]) ; chaque personne : (identifiant, prénom, nom)
DEPARTMENTS = {
    "Comptabilité": (
        ("chef.compta", "Awa", "Mensah"),
        [
            ("agent1", "Koffi", "Amegah"),
            ("agent2", "Yawa", "Dossou"),
            ("agent3", "Kodjo", "Agbeko"),
            ("agent4", "Afi", "Lawson"),
        ],
    ),
    "Informatique": (
        ("chef.info", "Komi", "Adjovi"),
        [("agent5", "Ama", "Kpodar"), ("agent6", "Edem", "Sossou")],
    ),
    "Ressources humaines": (
        ("rh1", "Abla", "Tchalla"),
        [("rh2", "Mawuli", "Ayivi")],
    ),
}
HR_USERNAMES = {"rh1", "rh2"}
OPENING_CARRY_OVER = {"agent1": 12, "agent2": 6}  # en demi-journées


def next_monday(day: date, weeks: int = 0) -> date:
    return day + timedelta(days=(7 - day.weekday()) % 7 or 7) + timedelta(weeks=weeks)


class Command(BaseCommand):
    help = "Crée les services, comptes de test et demandes de démonstration."

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "Demo1234!")
        hr_group, _ = Group.objects.get_or_create(name=HR_GROUP)
        users: dict[str, User] = {}

        for dept_name, (head, agents) in DEPARTMENTS.items():
            department, _ = Department.objects.get_or_create(name=dept_name)
            for username, first_name, last_name in [head, *agents]:
                user, created = User.objects.get_or_create(
                    username=username,
                    defaults={"first_name": first_name, "last_name": last_name, "department": department},
                )
                if created:
                    user.set_password(password)
                    user.save()
                if username in HR_USERNAMES:
                    user.groups.add(hr_group)
                users[username] = user
            if department.head_id is None:
                department.head = users[head[0]]
                department.save(update_fields=["head"])

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", password=password, first_name="Admin", last_name="Technique")

        year = timezone.localdate().year
        for username, half_days in OPENING_CARRY_OVER.items():
            OpeningBalance.objects.get_or_create(
                user=users[username], year=year, defaults={"carried_over_half_days": half_days}
            )

        if LeaveRequest.objects.exists():
            self.stdout.write(self.style.SUCCESS("Comptes vérifiés, demandes déjà présentes."))
            return
        self._create_sample_requests(users)
        self.stdout.write(self.style.SUCCESS("Données de démonstration créées."))

    def _create_sample_requests(self, u: dict[str, User]) -> None:
        today = timezone.localdate()
        week = next_monday(add_working_days(today, 5), weeks=1)
        friday = week + timedelta(days=4)

        # Congé validé (chef puis RH) : occupe une place dans le service Comptabilité.
        req = submit_request(
            u["agent1"], leave_type=LeaveType.ANNUAL, start_date=week, end_date=friday, comment="Vacances en famille"
        )
        approve_request(u["chef.compta"], req, "Bon congé")
        approve_request(u["rh1"], LeaveRequest.objects.get(pk=req.pk))

        # Deux demandes sur la même semaine : la seconde validation bute sur la continuité du service.
        submit_request(u["agent2"], leave_type=LeaveType.ANNUAL, start_date=week, end_date=week + timedelta(days=2))
        submit_request(
            u["agent3"],
            leave_type=LeaveType.ANNUAL,
            start_date=week + timedelta(days=1),
            start_part=DayPart.AFTERNOON,
            end_date=friday,
            end_part=DayPart.MORNING,
        )

        # Demande d'un chef : directement chez les RH. Demande d'un RH : validée par l'autre RH.
        submit_request(
            u["chef.compta"],
            leave_type=LeaveType.ANNUAL,
            start_date=week + timedelta(weeks=2),
            end_date=week + timedelta(weeks=2, days=1),
        )
        submit_request(
            u["rh2"],
            leave_type=LeaveType.ANNUAL,
            start_date=week + timedelta(weeks=3),
            end_date=week + timedelta(weeks=3, days=4),
        )

        # Permission exceptionnelle déposée le jour même (pas de délai).
        submit_request(
            u["agent4"],
            leave_type=LeaveType.EXCEPTIONAL,
            start_date=next_monday(today),
            end_date=next_monday(today),
            comment="Mariage d'un proche",
        )

        # Congé déjà commencé : permet de tester l'interruption par les RH.
        start = today - timedelta(days=2)
        ongoing = submit_request(
            u["agent5"],
            leave_type=LeaveType.ANNUAL,
            start_date=start,
            end_date=today + timedelta(days=7),
            today=start - timedelta(days=14),
        )
        approve_request(u["chef.info"], ongoing)
        approve_request(u["rh1"], LeaveRequest.objects.get(pk=ongoing.pk))

        # Intérim en cours dans le service Comptabilité.
        Delegation.objects.create(
            department=u["chef.compta"].department,
            delegate=u["agent4"],
            start_date=today,
            end_date=today + timedelta(days=14),
            created_by=u["chef.compta"],
        )
