from django.contrib.auth.forms import AuthenticationForm
from django import forms
from django.utils import timezone

from .models import Acompanhamento, Estudante, PEI


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css_class = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css_class = "form-select"
            else:
                css_class = "form-control"
            widget.attrs["class"] = css_class


class AEEAuthenticationForm(BootstrapFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs["autocomplete"] = "username"
        self.fields["password"].widget.attrs["autocomplete"] = "current-password"


class EstudanteForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Estudante
        fields = (
            "matricula",
            "nome",
            "data_nascimento",
            "curso",
            "necessidade",
            "docentes",
        )
        error_messages = {
            "matricula": {
                "unique": "Já existe um estudante cadastrado com esta matrícula."
            }
        }
        widgets = {
            "data_nascimento": forms.DateInput(attrs={"type": "date"}),
            "docentes": forms.SelectMultiple(),
        }


class AcompanhamentoForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Acompanhamento
        fields = (
            "data",
            "orientacao_pedagogica",
            "observacao_sigilosa",
        )
        widgets = {"data": forms.DateInput(attrs={"type": "date"})}

    def clean_data(self):
        data = self.cleaned_data["data"]

        if data > timezone.localdate():
            raise forms.ValidationError(
                "A data do acompanhamento não pode ser futura."
            )

        return data


class PEICreateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PEI
        fields = (
            "estudante",
            "periodo",
            "objetivos",
            "adaptacoes",
        )

    def clean(self):
        cleaned_data = super().clean()
        estudante = cleaned_data.get("estudante")
        periodo = cleaned_data.get("periodo")
        if estudante and periodo and PEI.objects.filter(
            estudante=estudante,
            periodo=periodo,
        ).exists():
            self.add_error(
                "periodo",
                "Já existe um PEI para este estudante e período. "
                "Use a ação de nova versão se o PEI anterior estiver aprovado.",
            )
        return cleaned_data


class PEIUpdateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = PEI
        fields = ("objetivos", "adaptacoes")


class PEITransitionForm(BootstrapFormMixin, forms.Form):
    justificativa = forms.CharField(
        label="Justificativa",
        widget=forms.Textarea(attrs={"rows": 4}),
        required=False,
    )

    def __init__(self, *args, justificativa_obrigatoria=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["justificativa"].required = justificativa_obrigatoria
        if justificativa_obrigatoria:
            self.fields["justificativa"].error_messages["required"] = (
                "Informe a justificativa para devolver o PEI."
            )

    def clean_justificativa(self):
        justificativa = self.cleaned_data["justificativa"].strip()
        if self.fields["justificativa"].required and not justificativa:
            raise forms.ValidationError(
                "Informe a justificativa para devolver o PEI."
            )
        return justificativa
