from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from accounts.roles import GRUPO_TECNICOS


class Command(BaseCommand):
    help = "Crea el grupo de técnicos (no hace nada si ya existe)"

    def handle(self, *args, **options):
        grupo, creado = Group.objects.get_or_create(name=GRUPO_TECNICOS)
        if creado:
            self.stdout.write(self.style.SUCCESS(f"Grupo '{grupo.name}' creado"))
        else:
            self.stdout.write(f"El grupo '{grupo.name}' ya existía")