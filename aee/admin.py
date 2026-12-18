from django.contrib import admin

from .forms import AcompanhamentoForm
from .models import Acompanhamento, Estudante, HistoricoPEI, PEI


class AcompanhamentoAdminForm(AcompanhamentoForm):
    class Meta(AcompanhamentoForm.Meta):
        fields = (
            "estudante",
            "data",
            "autor",
            "orientacao_pedagogica",
            "observacao_sigilosa",
        )


admin.site.register(Estudante)
admin.site.register(Acompanhamento, form=AcompanhamentoAdminForm)
admin.site.register(PEI)
admin.site.register(HistoricoPEI)
