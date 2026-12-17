from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


def validate_data_nascimento(value):
    if value > timezone.localdate():
        raise ValidationError(
            "A data de nascimento não pode ser futura.",
            code="future",
        )


class Estudante(models.Model):
    matricula = models.CharField(
        max_length=20,
        unique=True,
        validators=[
            RegexValidator(
                regex=r"\A[0-9]{14}\Z",
                message="A matrícula deve conter exatamente 14 dígitos numéricos.",
                code="invalid_matricula",
            )
        ],
        verbose_name="Matrícula",
    )
    nome = models.CharField(max_length=150, verbose_name="Nome")
    data_nascimento = models.DateField(
        validators=[validate_data_nascimento],
        verbose_name="Data de Nascimento",
    )
    curso = models.CharField(max_length=100, verbose_name="Curso")
    necessidade = models.TextField(verbose_name="Necessidade (lista de opções)")
    ativo = models.BooleanField(default=True, verbose_name="Ativo")
    docentes = models.ManyToManyField(User, related_name="estudantes_docente", verbose_name="Docentes")

    class Meta:
        verbose_name = "Estudante"
        verbose_name_plural = "Estudantes"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(matricula__regex=r"\A[0-9]{14}\Z"),
                name="estud_matricula_14_digits",
            )
        ]

    def __str__(self):
        return f"{self.matricula} - {self.nome}"

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class PEI(models.Model):
    SITUACAO_CHOICES = [
        ('RASCUNHO', 'Rascunho'),
        ('EM_ANALISE', 'Em Análise'),
        ('APROVADO', 'Aprovado'),
        ('DEVOLVIDO', 'Devolvido'),
    ]

    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="peis", verbose_name="Estudante")
    periodo = models.CharField(max_length=10, verbose_name="Período (ex: 2026.2)")
    objetivos = models.TextField(verbose_name="Objetivos")
    adaptacoes = models.TextField(verbose_name="Adaptações")
    situacao = models.CharField(max_length=20, choices=SITUACAO_CHOICES, default='RASCUNHO', verbose_name="Situação")
    versao = models.CharField(max_length=10, default="1.0", verbose_name="Versão")
    autor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="peis_criados", verbose_name="Autor")

    class Meta:
        verbose_name = "PEI"
        verbose_name_plural = "PEIs"
        constraints = [
            models.UniqueConstraint(
                fields=("estudante", "periodo", "versao"),
                name="pei_estud_period_ver_uniq",
            )
        ]

    def __str__(self):
        return f"PEI - {self.estudante.nome} ({self.periodo})"


class HistoricoPEI(models.Model):
    SITUACAO_CHOICES = [
        ('RASCUNHO', 'Rascunho'),
        ('EM_ANALISE', 'Em Análise'),
        ('APROVADO', 'Aprovado'),
        ('DEVOLVIDO', 'Devolvido'),
    ]

    pei = models.ForeignKey(PEI, on_delete=models.CASCADE, related_name="historicos", verbose_name="PEI")
    situacao_anterior = models.CharField(max_length=20, choices=SITUACAO_CHOICES, blank=True, null=True, verbose_name="Situação Anterior")
    situacao_nova = models.CharField(max_length=20, choices=SITUACAO_CHOICES, verbose_name="Situação Nova")
    usuario = models.ForeignKey(User, on_delete=models.PROTECT, related_name="historicos_alterados", verbose_name="Usuário")
    data_hora = models.DateTimeField(auto_now_add=True, verbose_name="Data e Hora")
    justificativa = models.TextField(verbose_name="Justificativa")

    class Meta:
        verbose_name = "Histórico PEI"
        verbose_name_plural = "Históricos PEI"

    def __str__(self):
        return f"Histórico PEI #{self.pei.id} - {self.situacao_nova}"


class Acompanhamento(models.Model):
    estudante = models.ForeignKey(Estudante, on_delete=models.CASCADE, related_name="acompanhamentos", verbose_name="Estudante")
    data = models.DateField(verbose_name="Data")
    autor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="acompanhamentos_criados", verbose_name="Autor")
    orientacao_pedagogica = models.TextField(verbose_name="Orientação Pedagógica")
    observacao_sigilosa = models.TextField(verbose_name="Observação Sigilosa")

    class Meta:
        verbose_name = "Acompanhamento"
        verbose_name_plural = "Acompanhamentos"

    def __str__(self):
        return f"Acompanhamento {self.data} - {self.estudante.nome}"