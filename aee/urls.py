from django.urls import path

from . import views

urlpatterns = [
    path("painel/", views.painel_equipe, name="painel_equipe"),
    path("estudantes/", views.estudante_lista, name="estudante_lista"),
    path("estudantes/novo/", views.estudante_criar, name="estudante_criar"),
    path("estudantes/<int:estudante_pk>/acompanhamentos/novo/", views.acompanhamento_criar, name="acompanhamento_criar"),
    path("estudantes/<int:pk>/acompanhamentos/", views.estudante_acompanhamentos, name="estudante_acompanhamentos"),
    path("estudantes/<int:pk>/editar/", views.estudante_editar, name="estudante_editar"),
    path("estudantes/<int:pk>/inativar/", views.estudante_inativar, name="estudante_inativar"),
]
