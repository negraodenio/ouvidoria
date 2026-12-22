import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from manifestacoes.portal_comum import carregar_orgao_ativo, construir_contexto_portal
from notificacoes.forms import FormularioPesquisaSatisfacao, FormularioTemplateNotificacao
from notificacoes.models import Notificacao, StatusNotificacao, TemplateNotificacao
from notificacoes.servicos import processar_fila_notificacoes, salvar_template_notificacao
from notificacoes.servicos_pesquisa import (
    obter_pesquisa_por_token,
    responder_pesquisa_satisfacao,
)
from nucleo.contexto import contexto_orgao
from nucleo.permissoes import pode_executar

_TONS_STATUS_NOTIFICACAO = {
    StatusNotificacao.ENVIADA: "sucesso",
    StatusNotificacao.PENDENTE: "info",
    StatusNotificacao.FALHA: "aviso",
    StatusNotificacao.ESGOTADA: "perigo",
}


def _formatar_erro(exc: ValidationError) -> str:
    return "; ".join(exc.messages)


@require_http_methods(["GET", "POST"])
def pesquisa_satisfacao(request, slug: str, token: str):
    """Página pública da pesquisa de satisfação vinculada à resposta conclusiva (RF-NOT-04)."""
    orgao = carregar_orgao_ativo(slug)
    ctx_portal = construir_contexto_portal(orgao, pagina_ativa="consultar")

    with contexto_orgao(orgao.id):
        pesquisa = obter_pesquisa_por_token(orgao, token)
        if pesquisa is None:
            return render(
                request,
                "notificacoes/pesquisa_satisfacao.html",
                {**ctx_portal, "token_invalido": True, "pesquisa": None, "form": None},
                status=404,
            )

        if pesquisa.respondido_em is not None:
            aviso = (
                "Esta pesquisa já foi respondida anteriormente e não permite novo envio."
                if request.method == "POST"
                else ""
            )
            return render(
                request,
                "notificacoes/pesquisa_satisfacao.html",
                {
                    **ctx_portal,
                    "token_invalido": False,
                    "pesquisa": pesquisa,
                    "form": None,
                    "aviso": aviso,
                },
                status=409 if request.method == "POST" else 200,
            )

        erro = ""
        sucesso = ""
        form = FormularioPesquisaSatisfacao(request.POST or None)
        if request.method == "POST":
            if form.is_valid():
                try:
                    pesquisa = responder_pesquisa_satisfacao(
                        orgao,
                        token,
                        nota=int(form.cleaned_data["nota"]),
                        resolvido=(form.cleaned_data["resolvido"] == "sim"),
                        comentario=form.cleaned_data["comentario"],
                    )
                    sucesso = "Obrigado pela avaliação! Sua resposta foi registrada."
                    return render(
                        request,
                        "notificacoes/pesquisa_satisfacao.html",
                        {
                            **ctx_portal,
                            "token_invalido": False,
                            "pesquisa": pesquisa,
                            "form": None,
                            "sucesso": sucesso,
                        },
                    )
                except ValidationError as exc:
                    erro = _formatar_erro(exc)
            else:
                erro = "Revise os campos da pesquisa antes de enviar."

    return render(
        request,
        "notificacoes/pesquisa_satisfacao.html",
        {
            **ctx_portal,
            "token_invalido": False,
            "pesquisa": pesquisa,
            "form": form,
            "erro": erro,
            "sucesso": sucesso,
        },
        status=400 if request.method == "POST" else 200,
    )


@csrf_exempt
@require_POST
def api_public_pesquisa(request, slug: str, token: str):
    """Endpoint JSON público para envio único da pesquisa de satisfação (RF-NOT-04)."""
    orgao = carregar_orgao_ativo(slug)
    try:
        dados = json.loads((request.body or b"{}").decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"erro": "JSON inválido."}, status=400)

    if not isinstance(dados, dict):
        return JsonResponse({"erro": "Corpo da requisição deve ser um objeto JSON."}, status=400)

    with contexto_orgao(orgao.id):
        pesquisa = obter_pesquisa_por_token(orgao, token)
        if pesquisa is None:
            return JsonResponse({"erro": "Pesquisa de satisfação não encontrada."}, status=404)
        if pesquisa.respondido_em is not None:
            return JsonResponse(
                {
                    "erro": "Esta pesquisa já foi respondida e não pode ser alterada.",
                    "nota": pesquisa.nota,
                    "resolvido": pesquisa.resolvido,
                },
                status=409,
            )

        resolvido = dados.get("resolvido")
        if isinstance(resolvido, str):
            resolvido = resolvido.strip().lower() in ("true", "sim", "1")
        try:
            salva = responder_pesquisa_satisfacao(
                orgao,
                token,
                nota=dados.get("nota"),
                resolvido=resolvido,
                comentario=dados.get("comentario", ""),
            )
        except ValidationError as exc:
            return JsonResponse({"erro": _formatar_erro(exc)}, status=400)

    return JsonResponse(
        {
            "ok": True,
            "nota": salva.nota,
            "resolvido": salva.resolvido,
            "comentario": salva.comentario,
            "respondido_em": salva.respondido_em.isoformat(),
        }
    )


@require_http_methods(["GET", "POST"])
def painel_notificacoes(request):
    """Painel para acompanhamento da fila de notificações e modelos do órgão (RF-NOT-01, RNF-NOT-02)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    pode_ler = any(
        pode_executar(p, "gerenciar_modelos_resposta") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    )
    if not pode_ler:
        raise PermissionDenied("Seu perfil não possui acesso à gestão de notificações.")

    pode_gerenciar = any(pode_executar(p, "gerenciar_modelos_resposta") for p in papeis)
    sucesso = ""
    erro = ""
    form = FormularioTemplateNotificacao()

    if request.method == "POST":
        if not pode_gerenciar:
            raise PermissionDenied("Somente ouvidor ou administrador pode alterar modelos de notificação.")
        acao = str(request.POST.get("acao") or "salvar_template").strip()
        if acao == "processar_fila":
            resumo = processar_fila_notificacoes(orgao=orgao, limite=100)
            sucesso = (
                f"Fila processada: {resumo['processadas']} verificadas "
                f"({resumo['enviadas']} enviadas, {resumo['falhas']} em retentativa, "
                f"{resumo['esgotadas']} esgotadas)."
            )
        else:
            form = FormularioTemplateNotificacao(request.POST)
            if form.is_valid():
                salvar_template_notificacao(
                    orgao=orgao,
                    evento=form.cleaned_data["evento"],
                    canal=form.cleaned_data["canal"],
                    assunto=form.cleaned_data["assunto"],
                    corpo=form.cleaned_data["corpo"],
                    ativo=(form.cleaned_data["situacao"] == "ativo"),
                )
                sucesso = "Modelo de notificação salvo com sucesso."
                form = FormularioTemplateNotificacao()
            else:
                erro = "Revise os campos do modelo antes de salvar."

    with contexto_orgao(orgao.id):
        qs_notifs = Notificacao.objects.select_related("manifestacao").order_by("-criado_em", "-id")
        total_pendentes = qs_notifs.filter(
            status__in=[StatusNotificacao.PENDENTE, StatusNotificacao.FALHA]
        ).count()
        total_enviadas = qs_notifs.filter(status=StatusNotificacao.ENVIADA).count()
        total_esgotadas = qs_notifs.filter(status=StatusNotificacao.ESGOTADA).count()
        custo_centavos = qs_notifs.aggregate(total=Sum("custo_centavos")).get("total") or 0
        custo_reais = f"R$ {custo_centavos / 100:.2f}".replace(".", ",")

        linhas_notificacoes = []
        for n in qs_notifs[:30]:
            linhas_notificacoes.append(
                [
                    n.manifestacao.protocolo,
                    n.get_evento_display(),
                    n.get_canal_display(),
                    n.destino,
                    {
                        "texto": n.get_status_display(),
                        "tom": _TONS_STATUS_NOTIFICACAO.get(n.status, "neutro"),
                    },
                    f"{n.tentativas}/{n.max_tentativas}",
                    n.ultimo_erro[:80] if n.ultimo_erro else "—",
                ]
            )

        templates = list(TemplateNotificacao.objects.order_by("evento", "canal"))

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="notificacoes")
    return render(
        request,
        "notificacoes/painel_notificacoes.html",
        {
            **ctx_painel,
            "form": form,
            "pode_gerenciar": pode_gerenciar,
            "sucesso": sucesso,
            "erro": erro,
            "total_pendentes": total_pendentes,
            "total_enviadas": total_enviadas,
            "total_esgotadas": total_esgotadas,
            "custo_reais": custo_reais,
            "linhas_notificacoes": linhas_notificacoes,
            "cabecalhos_notificacoes": [
                "Protocolo",
                "Evento",
                "Canal",
                "Destino",
                "Situação",
                "Tentativas",
                "Último erro",
            ],
            "templates": templates,
        },
    )
