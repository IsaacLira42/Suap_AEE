from django import forms

from .models import Estudante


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
