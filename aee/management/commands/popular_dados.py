from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from aee.models import Acompanhamento, Estudante, HistoricoPEI, PEI

DEMO_STUDENTS = [
    (
        "99999999999999",
        "Estudante de demonstração",
        date(2000, 1, 1),
        "Curso de demonstração",
        "Necessidade de demonstração",
    ),
    *[
        (
            f"990000000000{index:02d}",
            f"Estudante de demonstração {index:02d}",
            date(2000 + index, 1, index),
            f"Curso de demonstração {((index - 1) % 3) + 1}",
            (
                "Apoio à organização",
                "Adaptação de material",
                "Tecnologia assistiva",
            )[(index - 1) % 3],
        )
        for index in range(1, 10)
    ],
]

DEMO_USERS = (
    (
        "admin_demo",
        "admin_demo@aee.invalid",
        "Admin",
        "Demonstração",
        None,
        True,
    ),
    (
        "equipe_demo",
        "equipe_demo@aee.invalid",
        "Equipe",
        "Demonstração",
        "equipe_aee",
        False,
    ),
    (
        "coordenacao_demo",
        "coordenacao_demo@aee.invalid",
        "Coordenação",
        "Demonstração",
        "coordenacao_aee",
        False,
    ),
    (
        "docente_demo",
        "docente_demo@aee.invalid",
        "Docente",
        "Demonstração",
        None,
        False,
    ),
)

DEMO_PASSWORD = "AeeDemo2026!"
PEI_STATES = ("RASCUNHO", "EM_ANALISE", "APROVADO", "DEVOLVIDO")


class Command(BaseCommand):
    help = (
        "Cria 10 estudantes, acompanhamentos, PEIs e contas fictícias "
        "para demonstração e testes."
    )

    def handle(self, *args, **options):
        user_model = get_user_model()
        created_students = 0
        created_acompanhamentos = 0
        created_peis = 0

        with transaction.atomic():
            groups = {
                name: Group.objects.get_or_create(name=name)[0]
                for name in ("equipe_aee", "coordenacao_aee")
            }
            demo_users = {}
            for (
                username,
                email,
                first_name,
                last_name,
                group_name,
                is_admin,
            ) in DEMO_USERS:
                try:
                    user = user_model.objects.get(username=username)
                except user_model.DoesNotExist:
                    user = user_model.objects.create_user(
                        username=username,
                        email=email,
                        first_name=first_name,
                        last_name=last_name,
                        password=DEMO_PASSWORD,
                    )
                else:
                    if user.email != email:
                        raise CommandError(
                            f"O usuário {username!r} já existe e não é uma conta "
                            "de demonstração gerenciada por este comando."
                        )

                user.set_password(DEMO_PASSWORD)
                user.is_active = True
                user.is_staff = is_admin
                user.is_superuser = is_admin
                user.save(
                    update_fields=(
                        "password",
                        "is_active",
                        "is_staff",
                        "is_superuser",
                    )
                )
                if group_name:
                    user.groups.add(groups[group_name])
                demo_users[username] = user

            equipe = demo_users["equipe_demo"]
            coordenacao = demo_users["coordenacao_demo"]
            docente = demo_users["docente_demo"]
            estudantes = []

            for matricula, nome, nascimento, curso, necessidade in DEMO_STUDENTS:
                estudante, created = Estudante.objects.get_or_create(
                    matricula=matricula,
                    defaults={
                        "nome": nome,
                        "data_nascimento": nascimento,
                        "curso": curso,
                        "necessidade": necessidade,
                    },
                )
                if not created and estudante.nome != nome:
                    raise CommandError(
                        f"A matrícula de demonstração {matricula} já pertence "
                        "a um estudante não gerenciado pelo comando."
                    )
                created_students += int(created)
                estudantes.append(estudante)

            for index, estudante in enumerate(estudantes):
                if index < 5:
                    estudante.docentes.add(docente)

                for month in (1, 2):
                    data = date(2026, month, index + 1)
                    _, created = Acompanhamento.objects.get_or_create(
                        estudante=estudante,
                        data=data,
                        autor=equipe,
                        defaults={
                            "orientacao_pedagogica": (
                                f"Orientação pedagógica fictícia "
                                f"{month} para demonstração."
                            ),
                            "observacao_sigilosa": (
                                "Observação fictícia para testes locais; "
                                "não contém dados de pessoa real."
                            ),
                        },
                    )
                    created_acompanhamentos += int(created)

                situacao = PEI_STATES[index % len(PEI_STATES)]
                pei, created = PEI.objects.get_or_create(
                    estudante=estudante,
                    periodo="2026.1",
                    versao="1.0",
                    defaults={
                        "objetivos": "Objetivos educacionais fictícios para demonstração.",
                        "adaptacoes": "Adaptações pedagógicas fictícias para demonstração.",
                        "situacao": situacao,
                        "autor": equipe,
                    },
                )
                created_peis += int(created)
                if created:
                    self._create_history(pei, situacao, equipe, coordenacao)

        if options["verbosity"] > 0:
            self.stdout.write(
                self.style.SUCCESS(
                    "Dados fictícios verificados: "
                    f"{len(DEMO_STUDENTS)} estudantes, "
                    f"{Acompanhamento.objects.filter(estudante__in=estudantes).count()} "
                    f"acompanhamentos e "
                    f"{PEI.objects.filter(estudante__in=estudantes).count()} PEIs. "
                    f"Novos nesta execução: {created_students} estudantes, "
                    f"{created_acompanhamentos} acompanhamentos e {created_peis} PEIs."
                )
            )

    @staticmethod
    def _create_history(pei, situacao, equipe, coordenacao):
        transitions = {
            "RASCUNHO": (),
            "EM_ANALISE": (("RASCUNHO", "EM_ANALISE", equipe),),
            "APROVADO": (
                ("RASCUNHO", "EM_ANALISE", equipe),
                ("EM_ANALISE", "APROVADO", coordenacao),
            ),
            "DEVOLVIDO": (
                ("RASCUNHO", "EM_ANALISE", equipe),
                ("EM_ANALISE", "DEVOLVIDO", coordenacao),
            ),
        }
        for anterior, nova, usuario in transitions[situacao]:
            HistoricoPEI.objects.create(
                pei=pei,
                situacao_anterior=anterior,
                situacao_nova=nova,
                usuario=usuario,
                justificativa="Transição fictícia criada para demonstração.",
            )
