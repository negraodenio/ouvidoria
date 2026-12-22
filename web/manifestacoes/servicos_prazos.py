from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from manifestacoes.models import (
    AlertaPrazo,
    DestinatarioAlerta,
    Encaminhamento,
    EventoTramite,
    FluxoManifestacao,
    JobAgendado,
    Manifestacao,
    NivelAlertaPrazo,
    SituacaoEncaminhamento,
    StatusJob,
    Tramite,
)
from manifestacoes.servicos_tramitacao import atualizar_encaminhamentos_vencidos
from nucleo.contexto import contexto_requisicao
from nucleo.models import ContagemDias, EstadoInterno, Feriado, Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao

_ESTADOS_ATIVOS = (
    EstadoInterno.ABERTA,
    EstadoInterno.EM_ANALISE,
    EstadoInterno.EM_ANDAMENTO,
    EstadoInterno.PENDENTE,
    EstadoInterno.REABERTA,
)


def obter_feriados_orgao(orgao: Orgao) -> set[date]:
    """Carrega feriados nacionais (orgao nulo) e locais aplicáveis ao órgão (RN-PRZ-03)."""
    return set(
        Feriado.todos_orgaos.filter(Q(orgao=orgao) | Q(orgao__isnull=True)).values_list("data", flat=True)
    )


def eh_dia_util(orgao: Orgao, data_ref: date, feriados: set[date] | None = None) -> bool:
    """Retorna True se a data não for sábado, domingo nem feriado do órgão."""
    if data_ref.weekday() >= 5:
        return False
    lista_feriados = feriados if feriados is not None else obter_feriados_orgao(orgao)
    return data_ref not in lista_feriados


def ajustar_para_proximo_dia_util(orgao: Orgao, data_ref: date, feriados: set[date] | None = None) -> date:
    """Avança para o próximo dia útil sempre que a data cair em dia sem expediente (RN-PRZ-03)."""
    lista_feriados = feriados if feriados is not None else obter_feriados_orgao(orgao)
    atual = data_ref
    while not eh_dia_util(orgao, atual, lista_feriados):
        atual += timedelta(days=1)
    return atual


def calcular_data_prazo(
    orgao: Orgao,
    data_inicio: date,
    total_dias: int,
    *,
    contagem_dias: str | None = None,
    feriados: set[date] | None = None,
) -> date:
    """Calcula vencimento conforme dias corridos ou úteis com prorrogação automática de dia útil."""
    lista_feriados = feriados if feriados is not None else obter_feriados_orgao(orgao)
    modo = contagem_dias or obter_configuracao_orgao(orgao).contagem_dias
    dias = max(0, int(total_dias))

    if modo == ContagemDias.UTEIS:
        atual = data_inicio
        contados = 0
        while contados < dias:
            atual += timedelta(days=1)
            if eh_dia_util(orgao, atual, lista_feriados):
                contados += 1
        return ajustar_para_proximo_dia_util(orgao, atual, lista_feriados)

    vencimento = data_inicio + timedelta(days=dias)
    return ajustar_para_proximo_dia_util(orgao, vencimento, lista_feriados)


def recalcular_prazo_final(
    orgao: Orgao,
    manifestacao: Manifestacao,
    *,
    data_inicio: date | None = None,
    feriados: set[date] | None = None,
) -> date:
    """Recalcula registro + prazo do fluxo + dias prorrogados + dias suspensos (RN-PRZ-02)."""
    config = obter_configuracao_orgao(orgao)
    if manifestacao.assunto_id and manifestacao.assunto.prazo_dias:
        dias_base = int(manifestacao.assunto.prazo_dias)
    elif manifestacao.fluxo == FluxoManifestacao.LAI:
        dias_base = int(config.prazo_lai_dias)
    else:
        dias_base = int(config.prazo_ouvidoria_dias)

    total_dias = dias_base + int(manifestacao.dias_prorrogados) + int(manifestacao.dias_suspensos)
    inicio = data_inicio or (
        manifestacao.criado_em.date() if manifestacao.criado_em else timezone.localdate()
    )
    return calcular_data_prazo(orgao, inicio, total_dias, feriados=feriados)


def nivel_alerta_para_prazo(prazo_final: date, referencia: date | None = None) -> str:
    """Classifica o semáforo legal: 5d amarelo, 1d laranja e no vencimento/vencido vermelho."""
    hoje = referencia or timezone.localdate()
    restantes = (prazo_final - hoje).days
    if restantes <= 0:
        return NivelAlertaPrazo.VERMELHO
    if restantes == 1:
        return NivelAlertaPrazo.LARANJA
    if restantes <= 5:
        return NivelAlertaPrazo.AMARELO
    return NivelAlertaPrazo.VERDE


def _garantir_alerta_unico(
    orgao: Orgao,
    manifestacao: Manifestacao,
    *,
    nivel: str,
    destinatario_tipo: str,
    data_referencia: date,
    mensagem: str,
    encaminhamento: Encaminhamento | None = None,
    unidade=None,
) -> bool:
    filtro = {
        "orgao": orgao,
        "manifestacao": manifestacao,
        "encaminhamento": encaminhamento,
        "nivel": nivel,
        "destinatario_tipo": destinatario_tipo,
        "data_referencia": data_referencia,
        "unidade": unidade,
    }
    if AlertaPrazo.todos_orgaos.filter(**filtro).exists():
        return False
    AlertaPrazo.todos_orgaos.create(**filtro, mensagem=mensagem)
    return True


def _processar_orgao(orgao: Orgao, hoje: date) -> dict:
    agora = timezone.now()
    arquivadas = 0
    alertas_criados = 0

    with transaction.atomic():
        # 1. Arquivamento automático após decurso de complementação (RN-PRZ-05)
        expiradas = list(
            Manifestacao.todos_orgaos.select_for_update().filter(
                orgao=orgao,
                status=EstadoInterno.PENDENTE,
                suspensa_desde__isnull=False,
                prazo_complementacao_final__isnull=False,
                prazo_complementacao_final__lt=hoje,
            )
        )
        for manif in expiradas:
            manif.status = EstadoInterno.ENCERRADA
            manif.encerrada_em = agora
            manif.suspensa_desde = None
            manif.alerta_prazo = NivelAlertaPrazo.VERMELHO
            manif.save(update_fields=["status", "encerrada_em", "suspensa_desde", "alerta_prazo"])
            Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.ENCERRAMENTO,
                texto=(
                    "Manifestação arquivada automaticamente por falta de envio da complementação "
                    "dentro do prazo legal concedido."
                ),
                visivel_cidadao=True,
            )
            arquivadas += 1

        # 2. Encaminhamentos vencidos (RN-TRA-02)
        atualizar_encaminhamentos_vencidos(orgao, referencia=hoje)

        # 3. Semáforo e alertas diários para ouvidor e setor (RF-PRZ-06)
        ativas = list(
            Manifestacao.todos_orgaos.filter(orgao=orgao, status__in=_ESTADOS_ATIVOS).prefetch_related(
                "encaminhamentos"
            )
        )
        for manif in ativas:
            nivel = nivel_alerta_para_prazo(manif.prazo_final, hoje)
            if manif.alerta_prazo != nivel:
                manif.alerta_prazo = nivel
                manif.save(update_fields=["alerta_prazo"])

            if nivel != NivelAlertaPrazo.VERDE:
                criou_ouv = _garantir_alerta_unico(
                    orgao,
                    manif,
                    nivel=nivel,
                    destinatario_tipo=DestinatarioAlerta.OUVIDOR,
                    data_referencia=hoje,
                    mensagem=f"Protocolo {manif.protocolo} com prazo {manif.prazo_final:%d/%m/%Y} ({nivel}).",
                )
                if criou_ouv:
                    alertas_criados += 1

            for enc in manif.encaminhamentos.filter(
                situacao__in=[
                    SituacaoEncaminhamento.PENDENTE,
                    SituacaoEncaminhamento.EM_TRATAMENTO,
                    SituacaoEncaminhamento.VENCIDO,
                ]
            ).select_related("para_unidade"):
                nivel_enc = nivel_alerta_para_prazo(enc.prazo_final, hoje)
                nivel_final = nivel_enc if nivel_enc != NivelAlertaPrazo.VERDE else nivel
                if nivel_final != NivelAlertaPrazo.VERDE:
                    criou_setor = _garantir_alerta_unico(
                        orgao,
                        manif,
                        encaminhamento=enc,
                        nivel=nivel_final,
                        destinatario_tipo=DestinatarioAlerta.SETOR,
                        unidade=enc.para_unidade,
                        data_referencia=hoje,
                        mensagem=(
                            f"Encaminhamento do protocolo {manif.protocolo} para {enc.para_unidade.nome} "
                            f"vence em {enc.prazo_final:%d/%m/%Y} ({nivel_final})."
                        ),
                    )
                    if criou_setor:
                        alertas_criados += 1

    return {"arquivadas": arquivadas, "alertas": alertas_criados}


def processar_prazos_diarios(data_referencia: date | None = None, orgao: Orgao | None = None) -> dict:
    """Executa a rotina diária de prazos, alertas e arquivamento registrando JobAgendado."""
    hoje = data_referencia or timezone.localdate()
    orgaos = [orgao] if orgao is not None else list(Orgao.todos_orgaos.filter(ativo=True))
    job = JobAgendado.todos_orgaos.create(
        orgao=orgao,
        tipo="processar_prazos_diarios",
        referencia=hoje.isoformat(),
        executar_em=timezone.now(),
        status=StatusJob.EM_EXECUCAO,
        tentativas=1,
    )

    total_arquivadas = 0
    total_alertas = 0
    try:
        for item_orgao in orgaos:
            with contexto_requisicao(orgao_id=item_orgao.id):
                parcial = _processar_orgao(item_orgao, hoje)
                total_arquivadas += parcial["arquivadas"]
                total_alertas += parcial["alertas"]
    except Exception as exc:
        job.status = StatusJob.ERRO
        job.erro = str(exc)[:500]
        job.executado_em = timezone.now()
        job.save(update_fields=["status", "erro", "executado_em"])
        raise

    job.status = StatusJob.CONCLUIDO
    job.executado_em = timezone.now()
    job.save(update_fields=["status", "executado_em"])
    return {
        "data_referencia": hoje.isoformat(),
        "orgaos_processados": len(orgaos),
        "arquivadas_complementacao": total_arquivadas,
        "alertas_gerados": total_alertas,
    }
