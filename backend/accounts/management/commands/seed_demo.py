"""Données de démonstration. Idempotent : peut être relancé à chaque démarrage."""
import os

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.constants import HR_GROUP
from accounts.models import Department, User

# (identifiant, service, chef du service, RH)
ACCOUNTS = [
    ("chef.compta", "Comptabilité", True, False),
    ("agent1", "Comptabilité", False, False),
    ("agent2", "Comptabilité", False, False),
    ("agent3", "Comptabilité", False, False),
    ("chef.info", "Informatique", True, False),
    ("agent4", "Informatique", False, False),
    ("rh1", "Ressources humaines", True, True),
    ("rh2", "Ressources humaines", False, True),
]


class Command(BaseCommand):
    help = "Crée les services et les comptes de test."

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "Demo1234!")
        hr_group, _ = Group.objects.get_or_create(name=HR_GROUP)

        for username, department_name, is_head, is_hr in ACCOUNTS:
            department, _ = Department.objects.get_or_create(name=department_name)
            user, created = User.objects.get_or_create(username=username, defaults={"department": department})
            if created:
                user.set_password(password)
                user.save()
            if is_hr:
                user.groups.add(hr_group)
            if is_head and department.head_id is None:
                department.head = user
                department.save(update_fields=["head"])

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", password=password)

        self.stdout.write(self.style.SUCCESS("Comptes de test prêts."))
