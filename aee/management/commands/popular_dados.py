from datetime import date

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from aee.models import Estudante


class Command(BaseCommand):
    help = "Cria o grupo da equipe AEE e um estudante de demonstração."

    def handle(self, *args, **options):
        Group.objects.get_or_create(name="equipe_aee")
        _, created = Estudante.objects.get_or_create(
            matricula="99999999999999",
            defaults={
                "nome": "Estudante de demonstração",
                "data_nascimento": date(2000, 1, 1),
                "curso": "Curso de demonstração",
                "necessidade": "Necessidade de demonstração",
            },
        )

        if created:
            self.stdout.write(
                self.style.SUCCESS("Grupo equipe_aee e estudante de demonstração criados.")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Grupo equipe_aee verificado; estudante já existente.")
            )
