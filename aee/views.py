from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Max
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import (
    AcompanhamentoForm,
    EstudanteForm,
    PEICreateForm,
    PEITransitionForm,
    PEIUpdateForm,
)
from .models import Acompanhamento, Estudante, HistoricoPEI, PEI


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
pei_access_required = groups_required("equipe_aee", "coordenacao_aee")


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


@pei_access_required
def pei_lista(request):
    peis = PEI.objects.select_related("estudante", "autor").order_by(
        "-periodo", "estudante__nome", "-versao", "pk"
    )
    return render(
        request,
        "aee/pei_lista.html",
        {
            "peis": peis,
            "is_equipe_aee": request.user.groups.filter(name="equipe_aee").exists(),
        },
    )


@equipe_aee_required
def pei_criar(request):
    form = PEICreateForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        pei = form.save(commit=False)
        pei.situacao = "RASCUNHO"
        pei.versao = "1.0"
        pei.autor = request.user
        try:
            pei.save()
        except IntegrityError:
            form.add_error(
                "periodo",
                "Já existe um PEI com esta versão para o estudante e período.",
            )
        else:
            messages.success(request, "PEI criado como rascunho.")
            return redirect("pei_detalhe", pk=pei.pk)
    return render(
        request,
        "aee/pei_form.html",
        {"form": form, "titulo": "Criar PEI"},
    )


@pei_access_required
def pei_detalhe(request, pk):
    pei = get_object_or_404(
        PEI.objects.select_related("estudante", "autor"),
        pk=pk,
    )
    return render(
        request,
        "aee/pei_detalhe.html",
        {
            "pei": pei,
            "historicos": pei.historicos.select_related("usuario").order_by(
                "-data_hora", "-pk"
            ),
            "transition_form": PEITransitionForm(
                justificativa_obrigatoria=True
            ),
            "is_equipe_aee": request.user.groups.filter(
                name="equipe_aee"
            ).exists(),
            "is_coordenacao_aee": request.user.groups.filter(
                name="coordenacao_aee"
            ).exists(),
        },
    )


@equipe_aee_required
def pei_editar(request, pk):
    pei = get_object_or_404(PEI, pk=pk)
    if pei.situacao == "APROVADO":
        return HttpResponseForbidden("PEIs aprovados não podem ser editados.")
    if pei.situacao not in {"RASCUNHO", "DEVOLVIDO"}:
        return HttpResponseForbidden("Este PEI não pode ser editado nesta situação.")

    form = PEIUpdateForm(
        request.POST if request.method == "POST" else None,
        instance=pei,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "PEI atualizado.")
        return redirect("pei_detalhe", pk=pei.pk)
    return render(
        request,
        "aee/pei_form.html",
        {"form": form, "titulo": "Editar PEI", "pei": pei},
    )


@pei_access_required
@require_POST
def pei_transicionar(request, pk, situacao_nova):
    pei = get_object_or_404(PEI, pk=pk)
    user_groups = set(request.user.groups.values_list("name", flat=True))
    situacao_anterior = pei.situacao
    transicoes_equipe = {
        ("RASCUNHO", "EM_ANALISE"),
        ("DEVOLVIDO", "EM_ANALISE"),
    }
    transicoes_coordenacao = {
        ("EM_ANALISE", "APROVADO"),
        ("EM_ANALISE", "DEVOLVIDO"),
    }

    if (situacao_anterior, situacao_nova) in transicoes_equipe:
        if "equipe_aee" not in user_groups:
            return HttpResponseForbidden("Somente a equipe AEE pode enviar PEIs.")
    elif (situacao_anterior, situacao_nova) in transicoes_coordenacao:
        if "coordenacao_aee" not in user_groups:
            return HttpResponseForbidden(
                "Somente a coordenação AEE pode revisar PEIs."
            )
    else:
        return HttpResponseBadRequest("Transição de situação inválida.")

    form = PEITransitionForm(
        request.POST,
        justificativa_obrigatoria=situacao_nova == "DEVOLVIDO",
    )
    if not form.is_valid():
        return render(
            request,
            "aee/pei_detalhe.html",
            {
                "pei": pei,
                "historicos": pei.historicos.select_related("usuario").order_by(
                    "-data_hora", "-pk"
                ),
                "transition_form": form,
                "is_equipe_aee": "equipe_aee" in user_groups,
                "is_coordenacao_aee": "coordenacao_aee" in user_groups,
            },
            status=400,
        )

    justificativa = form.cleaned_data["justificativa"].strip()
    if not justificativa:
        justificativa = {
            "EM_ANALISE": "PEI enviado para análise.",
            "APROVADO": "PEI aprovado.",
        }[situacao_nova]

    with transaction.atomic():
        pei = get_object_or_404(PEI.objects.select_for_update(), pk=pk)
        if pei.situacao != situacao_anterior:
            return HttpResponseBadRequest(
                "A situação do PEI mudou. Atualize a página e tente novamente."
            )
        pei.situacao = situacao_nova
        pei.save(update_fields=["situacao"])
        HistoricoPEI.objects.create(
            pei=pei,
            situacao_anterior=situacao_anterior,
            situacao_nova=situacao_nova,
            usuario=request.user,
            justificativa=justificativa,
        )

    messages.success(request, "Situação do PEI atualizada.")
    return redirect("pei_detalhe", pk=pei.pk)


@equipe_aee_required
@require_POST
def pei_nova_versao(request, pk):
    pei = get_object_or_404(PEI, pk=pk)
    if pei.situacao != "APROVADO":
        return HttpResponseBadRequest(
            "Só é possível criar uma nova versão a partir de um PEI aprovado."
        )

    versoes = PEI.objects.filter(
        estudante=pei.estudante,
        periodo=pei.periodo,
    ).values_list("versao", flat=True)
    try:
        proxima_versao = max(Decimal(versao) for versao in versoes) + Decimal("1.0")
    except (InvalidOperation, ValueError):
        return HttpResponseBadRequest("Não foi possível calcular a próxima versão.")

    nova_versao = format(proxima_versao, ".1f")
    try:
        with transaction.atomic():
            nova = PEI.objects.create(
                estudante=pei.estudante,
                periodo=pei.periodo,
                objetivos=pei.objetivos,
                adaptacoes=pei.adaptacoes,
                situacao="RASCUNHO",
                versao=nova_versao,
                autor=request.user,
            )
    except IntegrityError:
        return HttpResponseBadRequest(
            "Esta versão já foi criada. Atualize a página e tente novamente."
        )

    messages.success(request, f"Nova versão {nova.versao} criada como rascunho.")
    return redirect("pei_detalhe", pk=nova.pk)
