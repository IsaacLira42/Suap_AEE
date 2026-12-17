from django import forms
from django.utils import timezone

from .models import Acompanhamento, Estudante


class EstudanteForm(forms.ModelForm):
    class Meta:
        model = Estudante
        fields = ("matricula", "nome", "data_nascimento", "curso", "necessidade", "docentes",)
        error_messages = {
            "matricula": {
                "unique": "Já existe um estudante cadastrado com esta matrícula."
            }
        }
        widgets = {
            "data_nascimento": forms.DateInput(attrs={"type": "date"}),
            "docentes": forms.SelectMultiple(),
        }


class AcompanhamentoForm(forms.ModelForm):
    class Meta:
        model = Acompanhamento
        fields = ("data", "orientacao_pedagogica", "observacao_sigilosa",)
        widgets = {"data": forms.DateInput(attrs={"type": "date"})}

    def clean_data(self):
        data = self.cleaned_data["data"]

        if data > timezone.localdate():
            raise forms.ValidationError("A data do acompanhamento não pode ser futura.")
        
        return data
