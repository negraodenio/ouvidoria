from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from automacao.models import (
    AcaoAutomacao,
    ExecucaoRegra,
    GatilhoAutomacao,
    RegraAutomacao,
    ReiteracaoManifestacao,
)
from manifestacoes.models import (
    Encaminhamento,
    EventoTramite,
    Manifestacao,
    SituacaoEncaminhamento,
    Tramite,
)
from manifestacoes.servicos_fluxo import executar_acao
from manifestacoes.servicos_tramitacao import encaminhar_manifestacao
from nucleo.models import Assunto, Orgao, Pessoa, Unidade

LIMITE_REITERACOES_PADRAO = 2


def criar_regra_automacao(
    orgao: Orgao,
    *,
    nome: str,
    gatilho: str,
    acao: str,
    condicao_tipo: str = "",
    condicao_assunto: Assunto | None = None,
    condicao_canal: str = "",
    condicao_identificacao: str = "",
    condicao_resultado_parecer: str = "",
    destino_unidade: Unidade | None = None,
    prazo_acao_dias: int | None = None,
) -> RegraAutomacao:
    """Cadastra regra quando-se-então bloqueando ações ilegais (RF-AUT-01, RN-AUT-02)."""
    nome_limpo = str(nome or "").strip()
    if not nome_limpo:
        raise ValidationError("Nome da regra é obrigatório.")
    if gatilho not in GatilhoAutomacao.values:
        raise ValidationError(f"Gatilho inválido: {gatilho!r}.")
    if acao not in AcaoAutomacao.values:
        raise ValidationError(
            "Ação não permitida: regras não podem responder ao cidadão nem alterar prazo legal."
        )
    if acao == AcaoAutomacao.ENCAMINHAR and destino_unidade is None:
        raise ValidationError("Informe a unidade de destino para regras de encaminhamento.")

    return RegraAutomacao.todos_orgaos.create(
        orgao=orgao,
        nome=nome_limpo,
        gatilho=gatilho,
        condicao_tipo=condicao_tipo,
        condicao_assunto=condicao_assunto,
        condicao_canal=condicao_canal,
        condicao_identificacao=condicao_identificacao,
        condicao_resultado_parecer=condicao_resultado_parecer,
        acao=acao,
        destino_unidade=destino_unidade,
        prazo_acao_dias=prazo_acao_dias,
    )


def _regra_casa(regra: RegraAutomacao, manifestacao: Manifestacao, resultado_parecer: str = "") -> bool:
    if regra.condicao_tipo and manifestacao.tipo != regra.condicao_tipo:
        return False
    if regra.condicao_assunto_id and manifestacao.assunto_id != regra.condicao_assunto_id:
        return False
    if regra.condicao_canal and manifestacao.canal != regra.condicao_canal:
        return False
    if regra.condicao_identificacao and manifestacao.identificacao != regra.condicao_identificacao:
        return False
    if regra.condicao_resultado_parecer and resultado_parecer != regra.condicao_resultado_parecer:
        return False
    return True


def executar_regras_gatilho(
    orgao: Orgao,
    gatilho: str,
    manifestacao: Manifestacao,
    resultado_parecer: str = "",
) -> list[ExecucaoRegra]:
    """Avalia e executa regras ativas do gatilho mantendo rastro explícito (RF-AUT-01, RF-AUT-03)."""
    regras = list(
        RegraAutomacao.todos_orgaos.select_related("destino_unidade")
        .filter(orgao=orgao, gatilho=gatilho, ativa=True)
        .order_by("id")
    )
    execucoes: list[ExecucaoRegra] = []
    for regra in regras:
        if not _regra_casa(regra, manifestacao, resultado_parecer=resultado_parecer):
            continue

        detalhe = ""
        if regra.acao == AcaoAutomacao.ENCAMINHAR and regra.destino_unidade is not None:
            prazo_dias = regra.prazo_acao_dias or 20
            prazo_enc = timezone.localdate() + timedelta(days=prazo_dias)
            Encaminhamento.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manifestacao,
                para_unidade=regra.destino_unidade,
                despacho=f"Encaminhamento automático (regra {regra.nome}).",
                prazo_final=prazo_enc,
                situacao=SituacaoEncaminhamento.PENDENTE,
                automatico=True,
            )
            detalhe = f"Encaminhado para {regra.destino_unidade.nome} ({prazo_dias} dias)."
        elif regra.acao == AcaoAutomacao.AVISAR:
            detalhe = "Aviso interno registrado automaticamente."
        elif regra.acao == AcaoAutomacao.ESCALAR:
            detalhe = "Manifestação escalada automaticamente para a chefia da ouvidoria."
        elif regra.acao == AcaoAutomacao.ENVIAR_COMISSAO:
            detalhe = "Sinalizada para avaliação da comissão de apuração."
        elif regra.acao == AcaoAutomacao.ENCERRAR_SEM_RETORNO:
            detalhe = "Sinalizada para encerramento sem retorno conforme regra."

        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            evento=EventoTramite.NOTA_INTERNA,
            texto=f"Ação automática: automático (regra {regra.nome}). {detalhe}".strip(),
            visivel_cidadao=False,
        )
        execucoes.append(
            ExecucaoRegra.todos_orgaos.create(
                orgao=orgao,
                regra=regra,
                manifestacao=manifestacao,
                sucesso=True,
                detalhe=detalhe,
            )
        )
    return execucoes


def executar_acao_em_lote(
    orgao: Orgao,
    manifestacoes_ids: list[int],
    acao: str,
    usuario,
    pessoa: Pessoa,
    unidade_destino: Unidade | None = None,
    despacho: str = "",
    texto_conclusivo: str = "",
) -> dict:
    """Aplica encaminhamento ou conclusão em lote gerando trâmite individual por demanda (RF-LOT-01)."""
    if not manifestacoes_ids:
        raise ValidationError("Selecione ao menos uma manifestação para a ação em lote.")

    manifs = list(Manifestacao.todos_orgaos.filter(orgao=orgao, id__in=manifestacoes_ids).order_by("id"))
    if not manifs:
        raise ValidationError("Nenhuma manifestação válida encontrada para o lote.")

    processadas = 0
    with transaction.atomic():
        for manif in manifs:
            if acao == "encaminhar":
                if unidade_destino is None:
                    raise ValidationError("Selecione a unidade de destino para encaminhamento em lote.")
                encaminhar_manifestacao(
                    orgao,
                    manif,
                    pessoa,
                    destinos=[{"unidade": unidade_destino}],
                    despacho=despacho or "Encaminhamento em lote.",
                )
            elif acao == "concluir":
                if not str(texto_conclusivo or "").strip():
                    raise ValidationError("Informe a resposta conclusiva para conclusão em lote.")
                executar_acao(
                    orgao,
                    manif,
                    usuario,
                    "responder_conclusiva",
                    {
                        "texto": texto_conclusivo,
                        "justificativa_pendencia": "Conclusão em lote registrada pela ouvidoria.",
                    },
                )
            else:
                raise ValidationError("Ação em lote inválida.")
            processadas += 1

    return {"processadas": processadas}


def reiterar_manifestacao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    canal: str = "web",
    observacao: str = "",
    limite_escalonamento: int = LIMITE_REITERACOES_PADRAO,
) -> dict:
    """Registra reiteração do cidadão e escala à chefia ao atingir o limite (RF-REI-01, RN-REI-02)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")

    with transaction.atomic():
        total_atual = (
            ReiteracaoManifestacao.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).count() + 1
        )
        escalada = total_atual >= max(1, int(limite_escalonamento))

        ReiteracaoManifestacao.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            canal=canal or "web",
            observacao=str(observacao or "").strip(),
            escalou_chefia=escalada,
        )
        texto_tramite = f"Reiteração nº {total_atual} registrada pelo cidadão ({canal}). " + (
            "ESCALADA PARA A CHEFIA DA OUVIDORIA com destaque."
            if escalada
            else "Ouvidoria notificada para acompanhamento."
        )
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            evento=EventoTramite.NOTA_INTERNA,
            texto=texto_tramite,
            visivel_cidadao=True,
        )
        executar_regras_gatilho(orgao, GatilhoAutomacao.REITERACAO, manifestacao)

    return {"total_reiteracoes": total_atual, "escalada_chefia": escalada}
