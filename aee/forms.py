from django.contrib.auth.forms import AuthenticationForm
from django import forms
from django.utils import timezone

from .models import Acompanhamento, Estudante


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
