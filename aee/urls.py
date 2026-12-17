from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import AEEAuthenticationForm
from . import views

urlpatterns = [
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="aee/login.html",
            authentication_form=AEEAuthenticationForm,
        ),
        name="login",
    ),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("meus-estudantes/", views.meus_estudantes, name="meus_estudantes"),
    path("", views.inicio, name="home"),
    path("painel/", views.painel_equipe, name="painel_equipe"),
    path("estudantes/", views.estudante_lista, name="estudante_lista"),
    path("estudantes/novo/", views.estudante_criar, name="estudante_criar"),
    path("estudantes/<int:estudante_pk>/acompanhamentos/novo/", views.acompanhamento_criar, name="acompanhamento_criar"),
    path("estudantes/<int:pk>/acompanhamentos/", views.estudante_acompanhamentos, name="estudante_acompanhamentos"),
    path("estudantes/<int:pk>/editar/", views.estudante_editar, name="estudante_editar"),
    path("estudantes/<int:pk>/inativar/", views.estudante_inativar, name="estudante_inativar"),
]
