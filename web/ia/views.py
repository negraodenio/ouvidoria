from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from ia.models import DecisaoIaSugestao, IaSugestao
from ia.servicos import (
    gerar_resumo_ia,
    gerar_sugestao_destino_ia,
    gerar_sugestao_resposta_ia,
    registrar_decisao_sugestao,
)
from manifestacoes.models import Manifestacao
from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from nucleo.contexto import contexto_orgao
from nucleo.permissoes import pode_executar


@require_http_methods(["GET", "POST"])
def painel_ia(request):
    """Painel de geração e revisão humana obrigatória de sugestões de IA (RN-IA-01)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    if not any(
        pode_executar(p, "responder_cidadao") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    ):
        raise PermissionDenied("Seu perfil não possui acesso ao painel de IA de apoio.")

    sucesso = ""
    erro = ""
    if request.method == "POST":
        acao = str(request.POST.get("acao") or "").strip()
        try:
            if acao in ("gerar_resumo", "gerar_resposta", "gerar_destino"):
                manif_id = int(request.POST.get("manifestacao_id") or 0)
                manifestacao = Manifestacao.todos_orgaos.filter(orgao=orgao, id=manif_id).first()
                if manifestacao is None:
                    raise ValidationError("Manifestação não encontrada neste órgão.")
                if acao == "gerar_resumo":
                    gerar_resumo_ia(orgao, manifestacao)
                    sucesso = f"Resumo gerado para revisão no protocolo {manifestacao.protocolo}."
                elif acao == "gerar_resposta":
                    gerar_sugestao_resposta_ia(orgao, manifestacao)
                    sucesso = (
                        f"Sugestão de resposta gerada para revisão no protocolo {manifestacao.protocolo}."
                    )
                else:
                    gerar_sugestao_destino_ia(orgao, manifestacao)
                    sucesso = (
                        f"Sugestão de destino gerada para revisão no protocolo {manifestacao.protocolo}."
                    )
            elif acao in (
                DecisaoIaSugestao.ACEITA,
                DecisaoIaSugestao.EDITADA,
                DecisaoIaSugestao.REJEITADA,
            ):
                sugestao_id = int(request.POST.get("sugestao_id") or 0)
                sugestao = (
                    IaSugestao.todos_orgaos.select_related("manifestacao")
                    .filter(orgao=orgao, id=sugestao_id)
                    .first()
                )
                if sugestao is None:
                    raise ValidationError("Sugestão não encontrada neste órgão.")
                registrar_decisao_sugestao(
                    orgao=orgao,
                    sugestao=sugestao,
                    usuario=request.user,
                    pessoa=ctx_ator["pessoa"],
                    decisao=acao,
                    texto_final=request.POST.get("texto_final", ""),
                )
                sucesso = f"Decisão '{acao}' registrada com sucesso."
            else:
                raise ValidationError("Ação inválida.")
        except (ValueError, ValidationError) as exc:
            erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    with contexto_orgao(orgao.id):
        manifestacoes = list(Manifestacao.objects.select_related("assunto").order_by("-criado_em")[:30])
        sugestoes = list(
            IaSugestao.objects.select_related("manifestacao", "unidade_sugerida", "revisado_por").order_by(
                "-criado_em"
            )[:50]
        )

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="ia")
    return render(
        request,
        "ia/painel_ia.html",
        {
            **ctx_painel,
            "manifestacoes": manifestacoes,
            "sugestoes": sugestoes,
            "sucesso": sucesso,
            "erro": erro,
        },
    )
