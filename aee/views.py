from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Max
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import AcompanhamentoForm, EstudanteForm
from .models import Acompanhamento, Estudante


def groups_required(*group_names):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated or not user.groups.filter(name__in=group_names).exists():
                return HttpResponseForbidden("Acesso permitido somente a grupos autorizados.")
            return view_func(request, *args, **kwargs)

        return wrapper
    return decorator


equipe_aee_required = groups_required("equipe_aee")


def inicio(request):
    if not request.user.is_authenticated:
        return redirect("login")

    grupos = set(request.user.groups.values_list("name", flat=True))
    return render(
        request,
        "aee/inicio.html",
        {
            "is_equipe_aee": "equipe_aee" in grupos,
            "is_coordenacao_aee": "coordenacao_aee" in grupos,
            "is_docente": Estudante.objects.filter(
                docentes=request.user
            ).exists(),
        },
    )


@login_required
def meus_estudantes(request):
    estudantes = (
        Estudante.objects.filter(docentes=request.user)
        .order_by("-ativo", "nome", "pk")
    )
    return render(
        request,
        "aee/meus_estudantes.html",
        {"estudantes": estudantes},
    )


@groups_required("equipe_aee", "coordenacao_aee")
def painel_equipe(request):
    estudantes = (
        Estudante.objects.filter(ativo=True, acompanhamentos__isnull=False)
        .annotate(
            total_acompanhamentos=Count("acompanhamentos"),
            ultimo_acompanhamento=Max("acompanhamentos__data"),
        ).order_by("nome", "pk")
    )
    return render(request,"aee/painel_equipe.html", {"estudantes": estudantes})

@equipe_aee_required
def estudante_lista(request):
    estudantes = Estudante.objects.filter(ativo=True)
    nome = request.GET.get("nome", "").strip()
    matricula = request.GET.get("matricula", "").strip()
    necessidade = request.GET.get("necessidade", "").strip()

    if nome:
        estudantes = estudantes.filter(nome__icontains=nome)
    if matricula:
        estudantes = estudantes.filter(matricula__icontains=matricula)
    if necessidade:
        estudantes = estudantes.filter(necessidade=necessidade)

    necessidades = (Estudante.objects.filter(ativo=True).values_list("necessidade", flat=True).distinct().order_by("necessidade"))
    paginator = Paginator(estudantes.order_by("nome", "pk"), 10)
    page_obj = paginator.get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)

    return render(request, "aee/estudante_lista.html", {
            "page_obj": page_obj,
            "necessidades": necessidades,
            "query_string": query_params.urlencode(),
        },
    )


@equipe_aee_required
def estudante_criar(request):
    form = EstudanteForm(request.POST if request.method == "POST" else None)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Estudante cadastrado com sucesso.")

        return redirect("estudante_lista")
    return render(request,"aee/estudante_form.html", {"form": form, "titulo": "Cadastrar estudante"})


@equipe_aee_required
def estudante_editar(request, pk):
    estudante = get_object_or_404(Estudante, pk=pk)

    form = EstudanteForm(request.POST if request.method == "POST" else None, instance=estudante)
    
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Estudante atualizado com sucesso.")
        return redirect("estudante_lista")
    
    return render(request, "aee/estudante_form.html", {"form": form, "titulo": "Editar estudante"},)


@equipe_aee_required
@require_POST
def estudante_inativar(request, pk):
    estudante = get_object_or_404(Estudante, pk=pk)
    estudante.ativo = False
    estudante.save(update_fields=["ativo"])
    messages.success(request, "Estudante inativado com sucesso.")
    return redirect("estudante_lista")


@equipe_aee_required
def acompanhamento_criar(request, estudante_pk):
    estudante = get_object_or_404(Estudante, pk=estudante_pk)
    form = AcompanhamentoForm(
        request.POST if request.method == "POST" else None
    )
    if request.method == "POST" and form.is_valid():
        acompanhamento = form.save(commit=False)
        acompanhamento.estudante = estudante
        acompanhamento.autor = request.user
        acompanhamento.save()
        messages.success(request, "Acompanhamento registrado com sucesso.")
        return redirect("estudante_lista")
    return render(
        request,
        "aee/acompanhamento_form.html",
        {"form": form, "estudante": estudante},
    )


def estudante_acompanhamentos(request, pk):
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Acesso permitido somente a docentes vinculados.")

    estudante = get_object_or_404(Estudante.objects.filter(docentes=request.user), pk=pk)
    
    acompanhamentos = (
        Acompanhamento.objects.filter(estudante=estudante)
        .only("data", "orientacao_pedagogica")
        .order_by("-data", "-pk")
    )
    return render(request, "aee/estudante_acompanhamentos.html",{
            "estudante": estudante,
            "acompanhamentos": acompanhamentos,
        },
    )
