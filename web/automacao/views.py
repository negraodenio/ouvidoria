from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from automacao.models import AcaoAutomacao, ExecucaoRegra, GatilhoAutomacao, RegraAutomacao
from automacao.servicos import criar_regra_automacao
from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from nucleo.contexto import contexto_orgao
from nucleo.models import Assunto, Unidade
from nucleo.permissoes import pode_executar


@require_http_methods(["GET", "POST"])
def painel_automacao(request):
    """Cadastro e acompanhamento de regras quando-se-então do órgão (RF-AUT-01..03)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    if not any(pode_executar(p, "configurar_orgao") or pode_executar(p, "responder_cidadao") for p in papeis):
        raise PermissionDenied("Seu perfil não possui acesso às regras de automação.")

    sucesso = ""
    erro = ""
    if request.method == "POST":
        try:
            assunto_id = request.POST.get("condicao_assunto")
            unidade_id = request.POST.get("destino_unidade")
            prazo_raw = request.POST.get("prazo_acao_dias")
            assunto = (
                Assunto.todos_orgaos.filter(orgao=orgao, id=int(assunto_id)).first() if assunto_id else None
            )
            unidade = (
                Unidade.todos_orgaos.filter(orgao=orgao, id=int(unidade_id)).first() if unidade_id else None
            )
            regra = criar_regra_automacao(
                orgao,
                nome=request.POST.get("nome", ""),
                gatilho=request.POST.get("gatilho", ""),
                acao=request.POST.get("acao", ""),
                condicao_assunto=assunto,
                destino_unidade=unidade,
                prazo_acao_dias=int(prazo_raw) if prazo_raw else None,
            )
            sucesso = f"Regra '{regra.nome}' cadastrada com sucesso."
        except (ValueError, ValidationError) as exc:
            erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    with contexto_orgao(orgao.id):
        regras = list(
            RegraAutomacao.objects.select_related("condicao_assunto", "destino_unidade").order_by(
                "-criado_em"
            )
        )
        execucoes = list(
            ExecucaoRegra.objects.select_related("regra", "manifestacao").order_by("-criado_em")[:30]
        )
        assuntos = list(Assunto.objects.filter(ativo=True).order_by("nome"))
        unidades = list(Unidade.objects.filter(ativo=True).order_by("nome"))

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="automacao")
    return render(
        request,
        "automacao/painel_automacao.html",
        {
            **ctx_painel,
            "regras": regras,
            "execucoes": execucoes,
            "assuntos": assuntos,
            "unidades": unidades,
            "gatilhos": GatilhoAutomacao.choices,
            "acoes": AcaoAutomacao.choices,
            "sucesso": sucesso,
            "erro": erro,
        },
    )
