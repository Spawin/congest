from django.apps import AppConfig
from django.db.models.signals import post_migrate


def ensure_hr_group(sender, **kwargs):
    from django.contrib.auth.models import Group

    from .constants import HR_GROUP

    Group.objects.get_or_create(name=HR_GROUP)


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'
    verbose_name = "Comptes et services"

    def ready(self):
        # Le groupe RH est créé après chaque migrate : pas de migration de données écrite à la main.
        post_migrate.connect(ensure_hr_group, sender=self)
