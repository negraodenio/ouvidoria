from datetime import date

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from manifestacoes.models import (
    EventoTramite,
    FluxoManifestacao,
    Manifestacao,
    RecursoLai,
    SituacaoRecursoLai,
    Tramite,
)
from manifestacoes.servicos import consultar_manifestacao_publica
from manifestacoes.servicos_fluxo import resolver_contexto_ator
from manifestacoes.servicos_prazos import calcular_data_prazo
from notificacoes.models import EventoNotificacao
from notificacoes.servicos import enfileirar_notificacao_evento
from nucleo.models import EstadoInterno, Orgao
from nucleo.permissoes import Papel, pode_executar
from nucleo.servicos_configuracao import obter_configuracao_orgao


def pode_interpor_recurso_lai(
    orgao: Orgao,
    manifestacao: Manifestacao,
    referencia: date | None = None,
) -> dict:
    """Informa se o pedido LAI está elegível a recurso de 1ª ou 2ª instância e sua data limite."""
    if manifestacao.fluxo != FluxoManifestacao.LAI:
        return {"elegivel": False, "instancia": None, "data_limite": None, "motivo": "Somente para LAI."}

    config = obter_configuracao_orgao(orgao)
    hoje = referencia or timezone.localdate()
    rec1 = RecursoLai.todos_orgaos.filter(manifestacao=manifestacao, instancia=1).first()
    rec2 = RecursoLai.todos_orgaos.filter(manifestacao=manifestacao, instancia=2).first()

    if rec1 is None:
        if manifestacao.status != EstadoInterno.RESPONDIDA:
            return {
                "elegivel": False,
                "instancia": None,
                "data_limite": None,
                "motivo": "O pedido precisa estar respondido para interpor recurso de 1ª instância.",
            }
        marco_ciencia = (
            manifestacao.ciencia_resposta_em or manifestacao.respondida_em or manifestacao.criado_em
        )
        data_ref = marco_ciencia.date()
        limite = calcular_data_prazo(orgao, data_ref, config.prazo_recurso_interposicao_dias)
        if hoje > limite:
            return {
                "elegivel": False,
                "instancia": 1,
                "data_limite": limite,
                "motivo": f"Prazo recursal encerrado em {limite:%d/%m/%Y}.",
            }
        return {"elegivel": True, "instancia": 1, "data_limite": limite, "motivo": ""}

    if rec2 is not None:
        return {
            "elegivel": False,
            "instancia": None,
            "data_limite": None,
            "motivo": "As duas instâncias recursais previstas na LAI já foram utilizadas.",
        }

    if rec1.situacao not in (SituacaoRecursoLai.INDEFERIDO, SituacaoRecursoLai.PARCIALMENTE_DEFERIDO):
        return {
            "elegivel": False,
            "instancia": None,
            "data_limite": None,
            "motivo": "Recurso de 2ª instância só cabe após decisão negativa da 1ª instância.",
        }

    data_ref = (rec1.decidido_em or rec1.criado_em).date()
    limite = calcular_data_prazo(orgao, data_ref, config.prazo_recurso_interposicao_dias)
    if hoje > limite:
        return {
            "elegivel": False,
            "instancia": 2,
            "data_limite": limite,
            "motivo": f"Prazo recursal da 2ª instância encerrado em {limite:%d/%m/%Y}.",
        }
    return {
        "elegivel": True,
        "instancia": 2,
        "recurso_anterior": rec1,
        "data_limite": limite,
        "motivo": "",
    }


def interpor_recurso_lai(
    orgao: Orgao,
    protocolo: str,
    codigo_acesso: str,
    justificativa: str,
    *,
    referencia: date | None = None,
) -> RecursoLai:
    """Registra recurso LAI de 1ª ou 2ª instância respeitando o prazo legal de 10 dias (RN-REC-01, 02)."""
    consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
    manif: Manifestacao = consulta["manifestacao"]

    justificativa_limpa = str(justificativa or "").strip()
    if not justificativa_limpa:
        raise ValidationError("Informe a justificativa do recurso LAI.")

    hoje = referencia or timezone.localdate()
    situacao = pode_interpor_recurso_lai(orgao, manif, referencia=hoje)
    if not situacao["elegivel"]:
        raise ValidationError(situacao["motivo"])

    config = obter_configuracao_orgao(orgao)
    prazo_decisao = calcular_data_prazo(orgao, hoje, config.prazo_recurso_decisao_dias)
    instancia = situacao["instancia"]

    with transaction.atomic():
        recurso = RecursoLai.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manif,
            instancia=instancia,
            recurso_anterior=situacao.get("recurso_anterior"),
            justificativa=justificativa_limpa,
            prazo_decisao=prazo_decisao,
            situacao=SituacaoRecursoLai.ABERTO,
        )
        manif.status = EstadoInterno.EM_RECURSO
        manif.save(update_fields=["status"])
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manif,
            evento=EventoTramite.RECURSO,
            texto=(
                f"Recurso LAI de {instancia}ª instância interposto (decisão até {prazo_decisao:%d/%m/%Y}). "
                f"Justificativa: {justificativa_limpa}"
            ),
            visivel_cidadao=True,
        )
        enfileirar_notificacao_evento(
            orgao,
            manif,
            EventoNotificacao.RECURSO,
            texto_evento=(
                f"Recurso LAI de {instancia}ª instância protocolado (decisão até {prazo_decisao:%d/%m/%Y})."
            ),
        )
    return recurso


def decidir_recurso_lai(
    orgao: Orgao,
    recurso: RecursoLai,
    usuario,
    decisao: str,
    texto: str,
) -> RecursoLai:
    """Decide recurso LAI em 1ª ou 2ª instância exigindo papel autorizado (RN-REC-02)."""
    pessoa, papeis, _ = resolver_contexto_ator(orgao, usuario)
    if not any(pode_executar(p, "decidir_recurso_lai") for p in papeis):
        raise PermissionDenied("Somente a autoridade de recurso pode decidir recursos LAI.")

    if recurso.orgao_id != orgao.id:
        raise ValidationError("Recurso não pertence ao órgão.")
    if recurso.situacao != SituacaoRecursoLai.ABERTO:
        raise ValidationError("Este recurso já foi decidido.")

    decisao_limpa = str(decisao or "").strip()
    if decisao_limpa not in (
        SituacaoRecursoLai.DEFERIDO,
        SituacaoRecursoLai.INDEFERIDO,
        SituacaoRecursoLai.PARCIALMENTE_DEFERIDO,
    ):
        raise ValidationError(f"Decisão inválida para recurso LAI: {decisao_limpa!r}.")

    texto_limpo = str(texto or "").strip()
    if not texto_limpo:
        raise ValidationError("Informe a fundamentação da decisão do recurso.")

    with transaction.atomic():
        rec = RecursoLai.todos_orgaos.select_for_update().get(id=recurso.id)
        rec.situacao = decisao_limpa
        rec.autoridade_pessoa = pessoa
        rec.decisao_texto = texto_limpo
        rec.decidido_em = timezone.now()
        rec.save(update_fields=["situacao", "autoridade_pessoa", "decisao_texto", "decidido_em"])

        manif = rec.manifestacao
        manif.status = EstadoInterno.RESPONDIDA
        manif.save(update_fields=["status"])

        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manif,
            evento=EventoTramite.DECISAO_RECURSO,
            autor_pessoa=pessoa,
            texto=(
                f"Decisão do recurso LAI ({rec.instancia}ª instância): "
                f"{rec.get_situacao_display()}. {texto_limpo}"
            ),
            visivel_cidadao=True,
        )
        enfileirar_notificacao_evento(
            orgao,
            manif,
            EventoNotificacao.DECISAO_RECURSO,
            texto_evento=(
                f"Decisão do recurso LAI ({rec.instancia}ª instância): "
                f"{rec.get_situacao_display()}. {texto_limpo}"
            ),
        )
    return rec


def listar_recursos_lai(
    orgao: Orgao,
    usuario,
    *,
    instancia: int | None = None,
    situacao: str = "",
) -> list[RecursoLai]:
    """Lista recursos LAI para autoridade de recurso, ouvidor e administrador do órgão."""
    _pessoa, papeis, _ = resolver_contexto_ator(orgao, usuario)
    autorizado = any(
        pode_executar(p, "visualizar_recursos_lai") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    )
    if not autorizado:
        raise PermissionDenied("Sem permissão para consultar recursos LAI.")

    qs = RecursoLai.todos_orgaos.select_related("manifestacao__assunto", "autoridade_pessoa").filter(
        orgao=orgao
    )
    if instancia in (1, 2):
        qs = qs.filter(instancia=instancia)
    if situacao:
        qs = qs.filter(situacao=situacao)
    return list(qs.order_by("situacao", "prazo_decisao", "-criado_em"))


def eh_autoridade_recurso(papeis: set[Papel]) -> bool:
    """Indica se o conjunto de papéis contém autorização para decidir recurso LAI."""
    return any(pode_executar(p, "decidir_recurso_lai") for p in papeis)
