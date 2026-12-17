from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .forms import AcompanhamentoForm, EstudanteForm, PEICreateForm
from .models import Acompanhamento, Estudante, PEI


class EstudanteHUTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.autorizado = user_model.objects.create_user(
            username="membro_aee",
            password="teste-seguro",
        )
        equipe = Group.objects.create(name="equipe_aee")
        cls.autorizado.groups.add(equipe)
        cls.nao_autorizado = user_model.objects.create_user(
            username="visitante",
            password="teste-seguro",
        )

    def dados_formulario(self, matricula="12345678901234", nascimento=None):
        return {
            "matricula": matricula,
            "nome": "Estudante Teste",
            "data_nascimento": (nascimento or date(2010, 5, 1)).isoformat(),
            "curso": "Curso de teste",
            "necessidade": "Apoio pedagógico",
            "docentes": [str(self.autorizado.pk)],
        }

    def criar_estudante(self, matricula, nome, necessidade="Apoio pedagógico", ativo=True):
        return Estudante.objects.create(
            matricula=matricula,
            nome=nome,
            data_nascimento=date(2010, 5, 1),
            curso="Curso de teste",
            necessidade=necessidade,
            ativo=ativo,
        )

    def test_form_valida_matricula_data_e_edicao(self):
        form_valido = EstudanteForm(data=self.dados_formulario())
        self.assertTrue(form_valido.is_valid(), form_valido.errors)

        matricula_curta = EstudanteForm(data=self.dados_formulario("1234567890123"))
        self.assertFalse(matricula_curta.is_valid())
        self.assertIn("matricula", matricula_curta.errors)
        self.assertIn(
            "exatamente 14 dígitos numéricos",
            str(matricula_curta.errors["matricula"]),
        )

        matricula_com_letras = EstudanteForm(
            data=self.dados_formulario("1234567890123A")
        )
        self.assertFalse(matricula_com_letras.is_valid())
        self.assertIn("matricula", matricula_com_letras.errors)

        matricula_longa = EstudanteForm(
            data=self.dados_formulario("123456789012345")
        )
        self.assertFalse(matricula_longa.is_valid())
        self.assertIn("matricula", matricula_longa.errors)

        duplicado = self.criar_estudante("12345678901234", "Registro existente")
        form_duplicado = EstudanteForm(data=self.dados_formulario())
        self.assertFalse(form_duplicado.is_valid())
        self.assertIn("Já existe", str(form_duplicado.errors["matricula"]))

        form_futuro = EstudanteForm(
            data=self.dados_formulario(
                "12345678901235",
                timezone.localdate() + timedelta(days=1),
            )
        )
        self.assertFalse(form_futuro.is_valid())
        self.assertIn("data_nascimento", form_futuro.errors)
        self.assertIn(
            "não pode ser futura",
            str(form_futuro.errors["data_nascimento"]),
        )

        form_edicao = EstudanteForm(
            data=self.dados_formulario(),
            instance=duplicado,
        )
        self.assertTrue(form_edicao.is_valid(), form_edicao.errors)

    def test_modelo_valida_no_save_e_banco_restringe_matricula(self):
        dados_invalidos = {
            "matricula": "1234567890123A",
            "nome": "Estudante inválido",
            "data_nascimento": date(2010, 5, 1),
            "curso": "Curso de teste",
            "necessidade": "Apoio pedagógico",
        }
        with self.assertRaises(ValidationError):
            Estudante.objects.create(**dados_invalidos)

        dados_invalidos["matricula"] = "12345678901234"
        dados_invalidos["data_nascimento"] = timezone.localdate() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            Estudante.objects.create(**dados_invalidos)

        estudante = self.criar_estudante("12345678901234", "Estudante válido")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Estudante.objects.filter(pk=estudante.pk).update(
                matricula="1234567890123A"
            )

    def test_cadastro_pela_view(self):
        self.client.force_login(self.autorizado)
        response = self.client.post(
            reverse("estudante_criar"),
            self.dados_formulario(),
        )
        self.assertRedirects(response, reverse("estudante_lista"))
        self.assertTrue(
            Estudante.objects.filter(matricula="12345678901234").exists()
        )

    def test_lista_filtra_ativos_nome_matricula_necessidade_e_pagina(self):
        for index in range(12):
            self.criar_estudante(
                f"{index:014d}",
                "Pessoa Busca" if index == 0 else f"Aluno {index}",
                "Apoio pedagógico" if index < 6 else "Acessibilidade visual",
            )
        inativo = self.criar_estudante(
            "99999999999998",
            "Pessoa Inativa",
            ativo=False,
        )
        self.client.force_login(self.autorizado)

        response = self.client.get(reverse("estudante_lista"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.count, 12)
        self.assertEqual(len(response.context["page_obj"]), 10)
        self.assertNotIn(inativo, response.context["page_obj"].object_list)

        por_nome = self.client.get(reverse("estudante_lista"), {"nome": "Pessoa Busca"})
        self.assertEqual(por_nome.context["page_obj"].paginator.count, 1)

        por_matricula = self.client.get(
            reverse("estudante_lista"),
            {"matricula": "000000000000"},
        )
        self.assertEqual(por_matricula.context["page_obj"].paginator.count, 12)

        por_necessidade = self.client.get(
            reverse("estudante_lista"),
            {"necessidade": "Acessibilidade visual"},
        )
        self.assertEqual(por_necessidade.context["page_obj"].paginator.count, 6)

    def test_edicao_pela_view_preserva_matricula(self):
        estudante = self.criar_estudante("12345678901234", "Antes")
        self.client.force_login(self.autorizado)
        dados = self.dados_formulario()
        dados["nome"] = "Depois"

        response = self.client.post(
            reverse("estudante_editar", args=[estudante.pk]),
            dados,
        )
        self.assertRedirects(response, reverse("estudante_lista"))
        estudante.refresh_from_db()
        self.assertEqual(estudante.matricula, "12345678901234")
        self.assertEqual(estudante.nome, "Depois")

    def test_inativacao_preserva_registro(self):
        estudante = self.criar_estudante("12345678901234", "Estudante")
        self.client.force_login(self.autorizado)

        response = self.client.post(
            reverse("estudante_inativar", args=[estudante.pk])
        )
        self.assertRedirects(response, reverse("estudante_lista"))
        estudante.refresh_from_db()
        self.assertFalse(estudante.ativo)
        self.assertTrue(Estudante.objects.filter(pk=estudante.pk).exists())

    def test_acesso_exige_grupo_equipe_aee(self):
        estudante = self.criar_estudante("12345678901234", "Estudante")
        urls = [
            reverse("estudante_lista"),
            reverse("estudante_criar"),
            reverse("estudante_editar", args=[estudante.pk]),
            reverse("estudante_inativar", args=[estudante.pk]),
        ]
        for url in urls:
            with self.subTest(url=url, user="anonymous"):
                self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.nao_autorizado)
        for url in urls:
            with self.subTest(url=url, user="not-in-group"):
                self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.autorizado)
        self.assertEqual(
            self.client.get(reverse("estudante_lista")).status_code,
            200,
        )

    def test_comando_popular_dados_e_idempotente(self):
        call_command("popular_dados", verbosity=0)
        call_command("popular_dados", verbosity=0)

        self.assertTrue(Group.objects.filter(name="equipe_aee").exists())
        self.assertEqual(
            Estudante.objects.filter(matricula="99999999999999").count(),
            1,
        )

    def test_painel_mostra_somente_ativos_com_acompanhamentos(self):
        acompanhado = self.criar_estudante(
            "12345678901234",
            "Estudante acompanhado",
        )
        inativo_com_acompanhamento = self.criar_estudante(
            "12345678901235",
            "Estudante inativo",
            ativo=False,
        )
        sem_acompanhamento = self.criar_estudante(
            "12345678901236",
            "Estudante sem acompanhamento",
        )
        Acompanhamento.objects.create(
            estudante=acompanhado,
            data=date(2026, 12, 1),
            autor=self.autorizado,
            orientacao_pedagogica="Orientação de teste",
            observacao_sigilosa="CONTEUDO_SIGILOSO",
        )
        Acompanhamento.objects.create(
            estudante=acompanhado,
            data=date(2026, 12, 10),
            autor=self.autorizado,
            orientacao_pedagogica="Outra orientação",
            observacao_sigilosa="OUTRO_CONTEUDO_SIGILOSO",
        )
        Acompanhamento.objects.create(
            estudante=inativo_com_acompanhamento,
            data=date(2026, 12, 11),
            autor=self.autorizado,
            orientacao_pedagogica="Orientação para estudante inativo",
            observacao_sigilosa="SEGREDO",
        )
        self.client.force_login(self.autorizado)

        response = self.client.get(reverse("painel_equipe"))

        self.assertEqual(response.status_code, 200)
        estudantes = list(response.context["estudantes"])
        self.assertEqual([estudante.pk for estudante in estudantes], [acompanhado.pk])
        self.assertEqual(estudantes[0].total_acompanhamentos, 2)
        self.assertEqual(
            estudantes[0].ultimo_acompanhamento,
            date(2026, 12, 10),
        )
        self.assertNotContains(response, "CONTEUDO_SIGILOSO")
        self.assertNotContains(response, "OUTRO_CONTEUDO_SIGILOSO")
        self.assertNotIn(sem_acompanhamento.pk, [est.pk for est in estudantes])

    def test_painel_permite_coordenacao_e_bloqueia_outros(self):
        url = reverse("painel_equipe")
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.nao_autorizado)
        self.assertEqual(self.client.get(url).status_code, 403)

        coordenacao = Group.objects.create(name="coordenacao_aee")
        usuario_coordenacao = get_user_model().objects.create_user(
            username="coordenacao",
            password="teste-seguro",
        )
        usuario_coordenacao.groups.add(coordenacao)
        self.client.force_login(usuario_coordenacao)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_acompanhamento_form_rejeita_data_futura(self):
        form = AcompanhamentoForm(
            data={
                "data": (timezone.localdate() + timedelta(days=1)).isoformat(),
                "orientacao_pedagogica": "Orientação de teste",
                "observacao_sigilosa": "Observação reservada",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("não pode ser futura", str(form.errors["data"]))

    def test_equipe_registra_acompanhamento_com_autor_automatico(self):
        estudante = self.criar_estudante("12345678901234", "Estudante")
        self.client.force_login(self.autorizado)

        response = self.client.post(
            reverse("acompanhamento_criar", args=[estudante.pk]),
            {
                "data": "2026-12-10",
                "orientacao_pedagogica": "Adaptar o material da aula.",
                "observacao_sigilosa": "Informação somente para equipe.",
                "autor": self.nao_autorizado.pk,
                "estudante": "",
            },
        )

        self.assertRedirects(response, reverse("estudante_lista"))
        acompanhamento = Acompanhamento.objects.get(estudante=estudante)
        self.assertEqual(acompanhamento.autor, self.autorizado)
        self.assertEqual(acompanhamento.data, date(2026, 12, 10))
        self.assertEqual(
            acompanhamento.observacao_sigilosa,
            "Informação somente para equipe.",
        )

    def test_docente_vinculado_ve_orientacoes_em_ordem_sem_sigilo(self):
        estudante = self.criar_estudante("12345678901234", "Estudante")
        estudante.docentes.add(self.nao_autorizado)
        Acompanhamento.objects.create(
            estudante=estudante,
            data=date(2026, 12, 1),
            autor=self.autorizado,
            orientacao_pedagogica="Orientação mais antiga.",
            observacao_sigilosa="SIGILO_ANTIGO",
        )
        Acompanhamento.objects.create(
            estudante=estudante,
            data=date(2026, 12, 10),
            autor=self.autorizado,
            orientacao_pedagogica="Orientação mais recente.",
            observacao_sigilosa="SIGILO_RECENTE",
        )
        self.client.force_login(self.nao_autorizado)

        response = self.client.get(
            reverse("estudante_acompanhamentos", args=[estudante.pk])
        )

        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertLess(
            html.index("Orientação mais recente."),
            html.index("Orientação mais antiga."),
        )
        self.assertContains(response, "Orientação mais recente.")
        self.assertContains(response, "Orientação mais antiga.")
        self.assertNotContains(response, "SIGILO_ANTIGO")
        self.assertNotContains(response, "SIGILO_RECENTE")

    def test_docente_nao_vinculado_nao_acessa_acompanhamentos(self):
        estudante = self.criar_estudante("12345678901234", "Estudante")
        url = reverse("estudante_acompanhamentos", args=[estudante.pk])
        self.client.force_login(self.nao_autorizado)

        self.assertEqual(self.client.get(url).status_code, 404)

        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_login_logout_e_inicio_com_acesso_por_perfil(self):
        response = self.client.get(reverse("home"))
        self.assertRedirects(response, reverse("login"))

        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bem-vindo ao AEE")
        self.assertContains(response, "bootstrap.min.css")
        self.assertContains(response, "form-control")

        response = self.client.post(
            reverse("login"),
            {"username": "membro_aee", "password": "teste-seguro"},
        )
        self.assertRedirects(response, reverse("home"))
        inicio_equipe = self.client.get(reverse("home"))
        self.assertContains(inicio_equipe, reverse("painel_equipe"))
        self.assertContains(inicio_equipe, reverse("estudante_lista"))

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))

        coordenacao = Group.objects.create(name="coordenacao_aee")
        usuario_coordenacao = get_user_model().objects.create_user(
            username="coordenacao_inicio",
            password="teste-seguro",
        )
        usuario_coordenacao.groups.add(coordenacao)
        self.client.force_login(usuario_coordenacao)
        inicio_coordenacao = self.client.get(reverse("home"))
        self.assertContains(inicio_coordenacao, reverse("painel_equipe"))
        self.assertNotContains(inicio_coordenacao, reverse("estudante_lista"))

    def test_inicio_e_lista_do_docente_mostram_apenas_vinculos(self):
        estudante_vinculado = self.criar_estudante(
            "12345678901234",
            "Estudante vinculado",
        )
        estudante_nao_vinculado = self.criar_estudante(
            "12345678901235",
            "Estudante de outra pessoa",
        )
        estudante_vinculado.docentes.add(self.nao_autorizado)
        self.client.force_login(self.nao_autorizado)

        inicio = self.client.get(reverse("home"))
        self.assertContains(inicio, reverse("meus_estudantes"))

        meus_estudantes = self.client.get(reverse("meus_estudantes"))
        self.assertContains(meus_estudantes, estudante_vinculado.nome)
        self.assertNotContains(meus_estudantes, estudante_nao_vinculado.nome)
        self.assertContains(
            meus_estudantes,
            reverse("estudante_acompanhamentos", args=[estudante_vinculado.pk]),
        )


class PEIAprovacaoHUTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.equipe = user_model.objects.create_user(
            username="pei_equipe",
            password="teste-seguro",
        )
        cls.coordenador = user_model.objects.create_user(
            username="pei_coordenador",
            password="teste-seguro",
        )
        cls.outro_usuario = user_model.objects.create_user(
            username="pei_visitante",
            password="teste-seguro",
        )
        cls.equipe.groups.add(Group.objects.create(name="equipe_aee"))
        cls.coordenador.groups.add(Group.objects.create(name="coordenacao_aee"))
        cls.estudante = Estudante.objects.create(
            matricula="98765432101234",
            nome="Estudante PEI",
            data_nascimento=date(2010, 5, 1),
            curso="Curso de teste",
            necessidade="Apoio pedagógico",
        )

    def criar_pei(self, situacao="RASCUNHO", versao="1.0", autor=None):
        return PEI.objects.create(
            estudante=self.estudante,
            periodo="2026.2",
            objetivos="Objetivos iniciais.",
            adaptacoes="Adaptações iniciais.",
            situacao=situacao,
            versao=versao,
            autor=autor or self.equipe,
        )

    def test_criacao_comeca_rascunho_versao_1_e_rejeita_segundo_pei(self):
        self.client.force_login(self.equipe)
        dados = {
            "estudante": self.estudante.pk,
            "periodo": "2026.2",
            "objetivos": "Objetivos do plano.",
            "adaptacoes": "Adaptações necessárias.",
        }
        response = self.client.post(reverse("pei_criar"), dados)
        pei = PEI.objects.get()
        self.assertRedirects(response, reverse("pei_detalhe", args=[pei.pk]))
        self.assertEqual(pei.situacao, "RASCUNHO")
        self.assertEqual(pei.versao, "1.0")
        self.assertEqual(pei.autor, self.equipe)

        form_duplicado = PEICreateForm(data=dados)
        self.assertFalse(form_duplicado.is_valid())
        self.assertIn("periodo", form_duplicado.errors)
        response = self.client.post(reverse("pei_criar"), dados)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PEI.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("pei_lista")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("pei_detalhe", args=[pei.pk])).status_code,
            200,
        )

    def test_transicoes_e_historico_registram_usuario_situacoes_e_justificativa(self):
        pei = self.criar_pei()
        self.client.force_login(self.equipe)
        response = self.client.post(
            reverse("pei_transicionar", args=[pei.pk, "EM_ANALISE"])
        )
        self.assertRedirects(response, reverse("pei_detalhe", args=[pei.pk]))
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "EM_ANALISE")
        historico = pei.historicos.get()
        self.assertEqual(historico.situacao_anterior, "RASCUNHO")
        self.assertEqual(historico.situacao_nova, "EM_ANALISE")
        self.assertEqual(historico.usuario, self.equipe)
        self.assertTrue(historico.justificativa)
        self.assertIsNotNone(historico.data_hora)

        self.client.force_login(self.coordenador)
        response = self.client.post(
            reverse("pei_transicionar", args=[pei.pk, "APROVADO"])
        )
        self.assertRedirects(response, reverse("pei_detalhe", args=[pei.pk]))
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "APROVADO")
        aprovacao = pei.historicos.order_by("-pk").first()
        self.assertEqual(aprovacao.situacao_anterior, "EM_ANALISE")
        self.assertEqual(aprovacao.situacao_nova, "APROVADO")
        self.assertEqual(aprovacao.usuario, self.coordenador)
        self.assertEqual(pei.historicos.count(), 2)

    def test_devolucao_exige_justificativa_e_guarda_no_historico(self):
        pei = self.criar_pei(situacao="EM_ANALISE")
        self.client.force_login(self.coordenador)
        url = reverse("pei_transicionar", args=[pei.pk, "DEVOLVIDO"])

        response = self.client.post(url, {"justificativa": "   "})
        self.assertEqual(response.status_code, 400)
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "EM_ANALISE")
        self.assertFalse(pei.historicos.exists())

        response = self.client.post(
            url,
            {"justificativa": "Completar as adaptações."},
        )
        self.assertRedirects(response, reverse("pei_detalhe", args=[pei.pk]))
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "DEVOLVIDO")
        self.assertEqual(
            pei.historicos.get().justificativa,
            "Completar as adaptações.",
        )
        self.client.force_login(self.equipe)
        response = self.client.post(
            reverse("pei_transicionar", args=[pei.pk, "EM_ANALISE"])
        )
        self.assertRedirects(response, reverse("pei_detalhe", args=[pei.pk]))
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "EM_ANALISE")
        self.assertEqual(pei.historicos.count(), 2)

    def test_transicoes_invalidas_perfis_errados_e_get_nao_alteram_estado(self):
        pei = self.criar_pei()
        self.client.force_login(self.equipe)
        self.assertEqual(
            self.client.post(
                reverse("pei_transicionar", args=[pei.pk, "APROVADO"])
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.get(
                reverse("pei_transicionar", args=[pei.pk, "EM_ANALISE"])
            ).status_code,
            405,
        )
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "RASCUNHO")
        self.assertFalse(pei.historicos.exists())

        pei.situacao = "EM_ANALISE"
        pei.save(update_fields=["situacao"])
        self.assertEqual(
            self.client.post(
                reverse("pei_transicionar", args=[pei.pk, "APROVADO"])
            ).status_code,
            403,
        )
        self.client.force_login(self.coordenador)
        self.assertEqual(
            self.client.post(
                reverse("pei_transicionar", args=[pei.pk, "EM_ANALISE"])
            ).status_code,
            400,
        )
        pei.refresh_from_db()
        self.assertEqual(pei.situacao, "EM_ANALISE")
        self.assertFalse(pei.historicos.exists())

    def test_aprovado_nao_edita_nova_versao_preserva_anterior(self):
        aprovado = self.criar_pei(situacao="APROVADO")
        self.client.force_login(self.equipe)
        edit_url = reverse("pei_editar", args=[aprovado.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 403)
        self.assertEqual(
            self.client.post(
                edit_url,
                {"objetivos": "Alteração não permitida", "adaptacoes": "x"},
            ).status_code,
            403,
        )

        new_version_url = reverse("pei_nova_versao", args=[aprovado.pk])
        self.assertEqual(self.client.get(new_version_url).status_code, 405)
        response = self.client.post(new_version_url)
        nova = PEI.objects.get(versao="2.0")
        self.assertRedirects(response, reverse("pei_detalhe", args=[nova.pk]))
        aprovado.refresh_from_db()
        self.assertEqual(aprovado.situacao, "APROVADO")
        self.assertEqual(aprovado.versao, "1.0")
        self.assertEqual(nova.situacao, "RASCUNHO")
        self.assertEqual(nova.objetivos, aprovado.objetivos)
        self.assertEqual(nova.adaptacoes, aprovado.adaptacoes)
        self.assertEqual(nova.autor, self.equipe)

    def test_rotas_pei_exigem_grupo_autorizado(self):
        pei = self.criar_pei()
        urls = [
            reverse("pei_lista"),
            reverse("pei_criar"),
            reverse("pei_detalhe", args=[pei.pk]),
            reverse("pei_editar", args=[pei.pk]),
        ]
        for url in urls:
            with self.subTest(url=url, user="anonymous"):
                self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.outro_usuario)
        for url in urls:
            with self.subTest(url=url, user="not-in-group"):
                self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.coordenador)
        self.assertEqual(self.client.get(reverse("pei_lista")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("pei_detalhe", args=[pei.pk])).status_code,
            200,
        )
        self.assertEqual(self.client.get(reverse("pei_criar")).status_code, 403)
