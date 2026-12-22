from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from manifestacoes.models import (
    Encaminhamento,
    EventoTramite,
    FluxoManifestacao,
    Manifestacao,
    MeioResposta,
    Resposta,
    SituacaoEncaminhamento,
    TipoResposta,
    TipoVinculo,
    Tramite,
    VinculoManifestacao,
)
from manifestacoes.validadores import validar_tipo_e_fluxo
from notificacoes.models import EventoNotificacao
from notificacoes.servicos import enfileirar_notificacao_evento
from notificacoes.servicos_pesquisa import garantir_pesquisa_satisfacao, montar_url_pesquisa
from nucleo.models import Assunto, EstadoInterno, Orgao, Pessoa, StatusExibicao
from nucleo.permissoes import Papel, papeis_ativos_usuario_no_orgao, pode_executar
from nucleo.servicos_configuracao import obter_configuracao_orgao

# Mapeamento canônico dos 8 estados internos nas 5 situações exibidas ao painel e cidadão (RN-ATE-10)
SITUACOES_CANONICAS: dict[str, str] = {
    EstadoInterno.ABERTA: "aberta",
    EstadoInterno.EM_ANALISE: "em_andamento",
    EstadoInterno.EM_ANDAMENTO: "em_andamento",
    EstadoInterno.REABERTA: "em_andamento",
    EstadoInterno.EM_RECURSO: "em_andamento",
    EstadoInterno.PENDENTE: "pendente",
    EstadoInterno.RESPONDIDA: "respondida",
    EstadoInterno.ENCERRADA: "encerrada",
}

ROTULOS_PADRAO_SITUACAO: dict[str, tuple[str, str]] = {
    "aberta": ("Aberta", "info"),
    "em_andamento": ("Em andamento", "info"),
    "pendente": ("Pendente", "aviso"),
    "respondida": ("Respondida", "sucesso"),
    "encerrada": ("Encerrada", "neutro"),
}

ESTADOS_POR_SITUACAO: dict[str, tuple[str, ...]] = {
    "aberta": (EstadoInterno.ABERTA,),
    "em_andamento": (
        EstadoInterno.EM_ANALISE,
        EstadoInterno.EM_ANDAMENTO,
        EstadoInterno.REABERTA,
        EstadoInterno.EM_RECURSO,
    ),
    "pendente": (EstadoInterno.PENDENTE,),
    "respondida": (EstadoInterno.RESPONDIDA,),
    "encerrada": (EstadoInterno.ENCERRADA,),
}

PERMISSAO_POR_ACAO: dict[str, str] = {
    "iniciar_triagem": "triar_manifestacao",
    "reclassificar": "reclassificar_manifestacao",
    "juntar_duplicada": "juntar_duplicadas",
    "arquivar": "arquivar_manifestacao",
    "encaminhar": "encaminhar_manifestacao",
    "reencaminhar": "reencaminhar_manifestacao",
    "devolver": "devolver_manifestacao",
    "registrar_parecer": "registrar_parecer",
    "responder_intermediaria": "responder_intermediaria",
    "pedir_complementacao": "solicitar_complementacao",
    "prorrogar": "prorrogar_prazo",
    "responder_conclusiva": "responder_cidadao",
    "encerrar": "encerrar_manifestacao",
    "reabrir": "reabrir_manifestacao",
    "nota_interna": "registrar_nota_interna",
}

_ESTADOS_ATIVOS_TRAMITE = frozenset(
    {
        EstadoInterno.ABERTA,
        EstadoInterno.EM_ANALISE,
        EstadoInterno.EM_ANDAMENTO,
        EstadoInterno.PENDENTE,
        EstadoInterno.REABERTA,
    }
)

TRANSICOES_PERMITIDAS: dict[str, frozenset[str]] = {
    "iniciar_triagem": frozenset({EstadoInterno.ABERTA, EstadoInterno.REABERTA}),
    "reclassificar": _ESTADOS_ATIVOS_TRAMITE,
    "juntar_duplicada": frozenset({EstadoInterno.ABERTA, EstadoInterno.EM_ANALISE, EstadoInterno.PENDENTE}),
    "arquivar": frozenset({EstadoInterno.ABERTA, EstadoInterno.EM_ANALISE, EstadoInterno.REABERTA}),
    "encaminhar": _ESTADOS_ATIVOS_TRAMITE,
    "reencaminhar": frozenset({EstadoInterno.PENDENTE, EstadoInterno.EM_ANDAMENTO, EstadoInterno.EM_ANALISE}),
    "devolver": frozenset({EstadoInterno.PENDENTE, EstadoInterno.EM_ANDAMENTO}),
    "registrar_parecer": frozenset({EstadoInterno.PENDENTE, EstadoInterno.EM_ANDAMENTO}),
    "responder_intermediaria": _ESTADOS_ATIVOS_TRAMITE,
    "pedir_complementacao": _ESTADOS_ATIVOS_TRAMITE,
    "prorrogar": _ESTADOS_ATIVOS_TRAMITE,
    "responder_conclusiva": _ESTADOS_ATIVOS_TRAMITE,
    "encerrar": frozenset({EstadoInterno.RESPONDIDA, EstadoInterno.EM_ANALISE, EstadoInterno.REABERTA}),
    "reabrir": frozenset({EstadoInterno.ENCERRADA}),
    "nota_interna": frozenset(EstadoInterno.values),
}


def obter_situacao_manifestacao(orgao: Orgao, manifestacao: Manifestacao) -> dict:
    """Resolve a situação exibida (5 situações configuráveis por órgão) preservando o estado interno."""
    situacao = SITUACOES_CANONICAS.get(manifestacao.status, "em_andamento")
    rotulo_padrao, tom = ROTULOS_PADRAO_SITUACAO[situacao]

    custom = (
        StatusExibicao.todos_orgaos.filter(
            orgao=orgao,
            estado_interno__in=[manifestacao.status, situacao],
        )
        .order_by("-estado_interno")
        .first()
    )
    return {
        "situacao": situacao,
        "estado_interno": manifestacao.status,
        "nome_exibido": custom.nome_exibido if custom is not None else rotulo_padrao,
        "cor": custom.cor if custom is not None else "",
        "tom": tom,
    }


def calcular_semaforo_prazo(prazo_final: date, referencia: date | None = None) -> dict:
    """Calcula o semáforo visual de prazo sem alterar a situação da manifestação (RN-ATE-10, RF-PRZ-06)."""
    hoje = referencia or timezone.localdate()
    restantes = (prazo_final - hoje).days
    if restantes <= 0:
        texto = "Vence hoje" if restantes == 0 else f"Vencida há {abs(restantes)} dia(s)"
        return {"semaforo": "vermelho", "tom": "perigo", "texto": texto}
    if restantes == 1:
        return {"semaforo": "laranja", "tom": "aviso", "texto": "Vence amanhã"}
    if restantes <= 5:
        return {"semaforo": "amarelo", "tom": "aviso", "texto": f"Vence em {restantes} dias"}
    return {"semaforo": "verde", "tom": "sucesso", "texto": f"Faltam {restantes} dias"}


def resolver_contexto_ator(
    orgao: Orgao, usuario, acao: str | None = None
) -> tuple[Pessoa, set[Papel], Papel]:
    """Valida se o usuário possui lotação ativa no órgão e retorna pessoa e papel autorizado."""
    if usuario is None or not getattr(usuario, "is_authenticated", False):
        raise PermissionDenied("Usuário não autenticado.")
    papeis = papeis_ativos_usuario_no_orgao(usuario, orgao.id)
    if not papeis:
        raise PermissionDenied("Usuário sem lotação ativa neste órgão.")

    pessoa = Pessoa.objects.filter(user=usuario).first()
    if pessoa is None:
        raise PermissionDenied("Usuário autenticado não possui cadastro de pessoa vinculado.")

    if acao is not None:
        permissao = PERMISSAO_POR_ACAO.get(acao)
        if not permissao:
            raise ValidationError(f"Ação desconhecida: {acao!r}.")
        papel_autorizado = next((p for p in papeis if pode_executar(p, permissao)), None)
        if papel_autorizado is None:
            raise PermissionDenied(f"Seu perfil não possui permissão para executar '{acao}'.")
        return pessoa, papeis, papel_autorizado

    prioridade = (
        Papel.ADMIN_ORGAO,
        Papel.OUVIDOR,
        Papel.AUTORIDADE_RECURSO,
        Papel.GESTOR,
        Papel.RESPONDENTE,
        Papel.RESPONDENTE_EXTERNO,
    )
    papel_principal = next((p for p in prioridade if p in papeis), next(iter(papeis)))
    return pessoa, papeis, papel_principal


def _exigir_texto(dados: dict, chave: str, mensagem: str) -> str:
    texto = str(dados.get(chave) or "").strip()
    if not texto:
        raise ValidationError(mensagem)
    return texto


def _acao_reclassificar(
    orgao: Orgao,
    manif: Manifestacao,
    pessoa: Pessoa,
    dados: dict,
) -> dict:
    justificativa = _exigir_texto(dados, "justificativa", "Informe a justificativa da reclassificação.")
    novo_tipo = str(dados.get("tipo") or manif.tipo).strip()
    tipo_validado, fluxo_derivado = validar_tipo_e_fluxo(novo_tipo)
    if fluxo_derivado != manif.fluxo:
        raise ValidationError("Não é permitido alterar o regime legal (Ouvidoria/LAI) na reclassificação.")

    assunto_id = dados.get("assunto_id") or manif.assunto_id
    novo_assunto = Assunto.todos_orgaos.filter(orgao=orgao, id=assunto_id, ativo=True).first()
    if novo_assunto is None:
        raise ValidationError("O assunto informado para reclassificação não pertence ao órgão.")

    campos_update = ["tipo", "assunto"]
    if not manif.classificacao_original_tipo:
        manif.classificacao_original_tipo = manif.tipo
        manif.classificacao_original_assunto_id = manif.assunto_id
        campos_update.extend(["classificacao_original_tipo", "classificacao_original_assunto"])

    manif.tipo = tipo_validado
    manif.assunto = novo_assunto
    if manif.status == EstadoInterno.ABERTA:
        manif.status = EstadoInterno.EM_ANALISE
        campos_update.append("status")
    manif.save(update_fields=campos_update)

    tramite = Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        evento=EventoTramite.TRIAGEM,
        autor_pessoa=pessoa,
        texto=f"Classificação alterada para {manif.get_tipo_display()} / {novo_assunto.nome}. "
        f"Justificativa: {justificativa}",
        visivel_cidadao=True,
    )
    enfileirar_notificacao_evento(
        orgao,
        manif,
        EventoNotificacao.ANDAMENTO,
        texto_evento=tramite.texto,
    )
    return {"manifestacao": manif, "tramite": tramite}


def _acao_juntar_duplicada(
    orgao: Orgao,
    manif: Manifestacao,
    pessoa: Pessoa,
    dados: dict,
) -> dict:
    justificativa = _exigir_texto(dados, "justificativa", "Informe o motivo da unificação da duplicada.")
    principal_id = dados.get("manifestacao_principal_id")
    principal = Manifestacao.todos_orgaos.filter(orgao=orgao, id=principal_id).exclude(id=manif.id).first()
    if principal is None:
        raise ValidationError("Informe uma manifestação principal válida do mesmo órgão.")

    agora = timezone.now()
    manif.manifestacao_principal = principal
    manif.status = EstadoInterno.ENCERRADA
    manif.encerrada_em = agora
    manif.save(update_fields=["manifestacao_principal", "status", "encerrada_em"])

    VinculoManifestacao.todos_orgaos.get_or_create(
        orgao=orgao,
        origem=manif,
        destino=principal,
        tipo=TipoVinculo.DUPLICADA,
        defaults={"justificativa": justificativa, "criado_por": pessoa},
    )
    tramite = Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        evento=EventoTramite.ENCERRAMENTO,
        autor_pessoa=pessoa,
        texto=f"Manifestação unificada como duplicada do protocolo {principal.protocolo}. "
        f"Motivo: {justificativa}",
        visivel_cidadao=True,
    )
    enfileirar_notificacao_evento(
        orgao,
        manif,
        EventoNotificacao.ANDAMENTO,
        texto_evento=tramite.texto,
    )
    return {"manifestacao": manif, "tramite": tramite}


def _acao_responder_conclusiva(
    orgao: Orgao,
    manif: Manifestacao,
    pessoa: Pessoa,
    dados: dict,
) -> dict:
    texto = _exigir_texto(dados, "texto", "Informe o texto da resposta conclusiva.")
    justificativa_pendencia = str(dados.get("justificativa_pendencia") or "").strip()
    enc_abertos = Encaminhamento.todos_orgaos.filter(
        manifestacao=manif,
        situacao__in=[
            SituacaoEncaminhamento.PENDENTE,
            SituacaoEncaminhamento.EM_TRATAMENTO,
            SituacaoEncaminhamento.VENCIDO,
        ],
    ).exists()
    if enc_abertos and not justificativa_pendencia:
        raise ValidationError(
            "Há encaminhamento(s) ainda sem retorno concluído. Informe justificativa para consolidar."
        )

    meio = str(dados.get("meio") or MeioResposta.PORTAL).strip()
    if meio not in MeioResposta.values:
        raise ValidationError(f"Meio de resposta inválido: {meio!r}.")

    agora = timezone.now()
    resposta = Resposta.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        tipo=TipoResposta.CONCLUSIVA,
        texto=texto,
        autor_pessoa=pessoa,
        meio=meio,
        justificativa_pendencia=justificativa_pendencia,
    )
    manif.status = EstadoInterno.RESPONDIDA
    manif.respondida_em = agora
    manif.save(update_fields=["status", "respondida_em"])
    tramite = Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        evento=EventoTramite.RESPOSTA_CONCLUSIVA,
        autor_pessoa=pessoa,
        texto=texto,
        visivel_cidadao=True,
    )
    _pesquisa, token_pesquisa = garantir_pesquisa_satisfacao(orgao, manif)
    link_pesquisa = montar_url_pesquisa(orgao, token_pesquisa) if token_pesquisa else ""
    enfileirar_notificacao_evento(
        orgao,
        manif,
        EventoNotificacao.RESPOSTA_CONCLUSIVA,
        texto_evento=texto,
        link_pesquisa=link_pesquisa,
    )
    return {
        "manifestacao": manif,
        "resposta": resposta,
        "tramite": tramite,
        "pesquisa_token": token_pesquisa,
    }


def _acao_reabrir(
    orgao: Orgao,
    manif: Manifestacao,
    pessoa: Pessoa,
    dados: dict,
) -> dict:
    justificativa = _exigir_texto(dados, "justificativa", "Informe a justificativa para reabertura.")
    config = obter_configuracao_orgao(orgao)
    limite_dias = config.prazo_reabertura_dias
    if manif.encerrada_em is not None:
        dias_desde_encerramento = (timezone.localdate() - manif.encerrada_em.date()).days
        if dias_desde_encerramento > limite_dias:
            raise ValidationError(
                f"O prazo máximo para reabertura ({limite_dias} dias) expirou há "
                f"{dias_desde_encerramento} dias. Registre um novo registro vinculado."
            )

    manif.status = EstadoInterno.REABERTA
    manif.encerrada_em = None
    manif.save(update_fields=["status", "encerrada_em"])
    tramite = Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        evento=EventoTramite.REABERTURA,
        autor_pessoa=pessoa,
        texto=f"Manifestação reaberta. Justificativa: {justificativa}",
        visivel_cidadao=True,
    )
    enfileirar_notificacao_evento(
        orgao,
        manif,
        EventoNotificacao.ANDAMENTO,
        texto_evento=tramite.texto,
    )
    return {"manifestacao": manif, "tramite": tramite}


def _delegar_tramitacao(
    orgao: Orgao,
    manif: Manifestacao,
    pessoa: Pessoa,
    acao: str,
    dados: dict,
) -> dict:
    from manifestacoes.servicos_tramitacao import (
        devolver_encaminhamento,
        encaminhar_manifestacao,
        reencaminhar_encaminhamento,
        responder_encaminhamento,
    )
    from nucleo.models import Unidade

    if acao == "encaminhar":
        return encaminhar_manifestacao(
            orgao,
            manif,
            pessoa,
            destinos=dados.get("destinos") or [],
            despacho=dados.get("despacho", ""),
            prazo_dias=dados.get("prazo_dias"),
            automatico=bool(dados.get("automatico")),
        )

    enc_id = dados.get("encaminhamento_id")
    enc = Encaminhamento.todos_orgaos.filter(orgao=orgao, manifestacao=manif, id=enc_id).first()
    if enc is None:
        raise ValidationError("Encaminhamento não encontrado para esta manifestação.")

    if acao == "reencaminhar":
        unid = Unidade.todos_orgaos.filter(orgao=orgao, id=dados.get("para_unidade_id"), ativo=True).first()
        if unid is None:
            raise ValidationError("Unidade de destino inválida para reencaminhamento.")
        para_pessoa = None
        if dados.get("para_pessoa_id"):
            para_pessoa = Pessoa.objects.filter(id=dados["para_pessoa_id"]).first()
        novo = reencaminhar_encaminhamento(
            orgao,
            enc,
            de_pessoa=pessoa,
            para_unidade=unid,
            despacho=dados.get("despacho", ""),
            para_pessoa=para_pessoa,
            prazo_dias=dados.get("prazo_dias"),
        )
        return {"manifestacao": manif, "encaminhamento": novo}

    if acao == "devolver":
        enc_dev = devolver_encaminhamento(orgao, enc, pessoa, dados.get("despacho", ""))
        return {"manifestacao": manif, "encaminhamento": enc_dev}

    enc_resp = responder_encaminhamento(
        orgao,
        enc,
        pessoa,
        resultado=dados.get("resultado", ""),
        texto=dados.get("texto", ""),
    )
    return {"manifestacao": manif, "encaminhamento": enc_resp}


def executar_acao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    usuario,
    acao: str,
    dados: dict | None = None,
) -> dict:
    """Porta única para toda transição de estado da manifestação, validando papel e gravando trâmite."""
    payload = dados or {}
    pessoa, _papeis, _papel_usado = resolver_contexto_ator(orgao, usuario, acao=acao)

    with transaction.atomic():
        manif = Manifestacao.todos_orgaos.select_for_update().filter(orgao=orgao, id=manifestacao.id).first()
        if manif is None:
            raise ValidationError("Manifestação não encontrada neste órgão.")

        estados_validos = TRANSICOES_PERMITIDAS.get(acao, frozenset())
        if manif.status not in estados_validos:
            estado_atual = manif.get_status_display()
            raise ValidationError(
                f"A ação '{acao}' não é permitida enquanto a manifestação está '{estado_atual}'."
            )

        if acao == "iniciar_triagem":
            manif.status = EstadoInterno.EM_ANALISE
            manif.save(update_fields=["status"])
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.TRIAGEM,
                autor_pessoa=pessoa,
                texto=str(payload.get("texto") or "Manifestação em triagem pela ouvidoria.").strip(),
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.ANDAMENTO,
                texto_evento=tramite.texto,
            )
            return {"manifestacao": manif, "tramite": tramite}

        if acao == "reclassificar":
            return _acao_reclassificar(orgao, manif, pessoa, payload)

        if acao == "juntar_duplicada":
            return _acao_juntar_duplicada(orgao, manif, pessoa, payload)

        if acao == "arquivar":
            justificativa = _exigir_texto(
                payload, "justificativa", "Informe a justificativa do arquivamento."
            )
            manif.status = EstadoInterno.ENCERRADA
            manif.encerrada_em = timezone.now()
            manif.save(update_fields=["status", "encerrada_em"])
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.ENCERRAMENTO,
                autor_pessoa=pessoa,
                texto=f"Manifestação arquivada fora de escopo. Justificativa: {justificativa}",
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.ANDAMENTO,
                texto_evento=tramite.texto,
            )
            return {"manifestacao": manif, "tramite": tramite}

        if acao in ("encaminhar", "reencaminhar", "devolver", "registrar_parecer"):
            return _delegar_tramitacao(orgao, manif, pessoa, acao, payload)

        if acao == "responder_intermediaria":
            texto = _exigir_texto(payload, "texto", "Informe o texto da resposta intermediária.")
            meio = str(payload.get("meio") or MeioResposta.PORTAL).strip()
            resposta = Resposta.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                tipo=TipoResposta.INTERMEDIARIA,
                texto=texto,
                autor_pessoa=pessoa,
                meio=meio if meio in MeioResposta.values else MeioResposta.PORTAL,
            )
            if manif.status == EstadoInterno.ABERTA:
                manif.status = EstadoInterno.EM_ANDAMENTO
                manif.save(update_fields=["status"])
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.RESPOSTA_INTERMEDIARIA,
                autor_pessoa=pessoa,
                texto=texto,
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.RESPOSTA_INTERMEDIARIA,
                texto_evento=texto,
            )
            return {"manifestacao": manif, "resposta": resposta, "tramite": tramite}

        if acao == "pedir_complementacao":
            from manifestacoes.servicos_prazos import calcular_data_prazo

            texto = _exigir_texto(payload, "texto", "Descreva quais informações complementares faltam.")
            config = obter_configuracao_orgao(orgao)
            prazo_comp = calcular_data_prazo(orgao, timezone.localdate(), config.prazo_complementacao_dias)
            manif.status = EstadoInterno.PENDENTE
            manif.prazo_complementacao_final = prazo_comp
            campos = ["status", "prazo_complementacao_final"]
            if manif.suspensa_desde is None:
                manif.suspensa_desde = timezone.now()
                campos.append("suspensa_desde")
            manif.save(update_fields=campos)
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.PEDIDO_COMPLEMENTACAO,
                autor_pessoa=pessoa,
                texto=f"{texto} (Prazo para complementação: {prazo_comp:%d/%m/%Y}).",
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.PEDIDO_COMPLEMENTACAO,
                texto_evento=tramite.texto,
            )
            return {"manifestacao": manif, "tramite": tramite}

        if acao == "prorrogar":
            if manif.prorrogada:
                raise ValidationError("Esta manifestação já utilizou a prorrogação única permitida por lei.")
            justificativa = _exigir_texto(
                payload, "justificativa", "Informe a justificativa legal da prorrogação."
            )
            from manifestacoes.servicos_prazos import (
                ajustar_para_proximo_dia_util,
                recalcular_prazo_final,
            )

            config = obter_configuracao_orgao(orgao)
            dias_adic = (
                config.prazo_prorrogacao_lai_dias
                if manif.fluxo == FluxoManifestacao.LAI
                else config.prazo_prorrogacao_ouvidoria_dias
            )
            manif.prorrogada = True
            manif.dias_prorrogados += int(dias_adic)
            prazo_rec = recalcular_prazo_final(orgao, manif)
            prazo_adj = ajustar_para_proximo_dia_util(
                orgao, manif.prazo_final + timedelta(days=int(dias_adic))
            )
            manif.prazo_final = max(prazo_rec, prazo_adj)
            manif.save(update_fields=["prorrogada", "dias_prorrogados", "prazo_final"])
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.PRORROGACAO,
                autor_pessoa=pessoa,
                texto=(
                    f"Prazo prorrogado em {dias_adic} dias (novo vencimento: {manif.prazo_final:%d/%m/%Y}). "
                    f"Justificativa: {justificativa}"
                ),
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.PRORROGACAO,
                texto_evento=tramite.texto,
            )
            return {"manifestacao": manif, "tramite": tramite}

        if acao == "responder_conclusiva":
            return _acao_responder_conclusiva(orgao, manif, pessoa, payload)

        if acao == "encerrar":
            texto = str(payload.get("justificativa") or "Manifestação encerrada pela ouvidoria.").strip()
            manif.status = EstadoInterno.ENCERRADA
            manif.encerrada_em = timezone.now()
            manif.save(update_fields=["status", "encerrada_em"])
            tramite = Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                evento=EventoTramite.ENCERRAMENTO,
                autor_pessoa=pessoa,
                texto=texto,
                visivel_cidadao=True,
            )
            enfileirar_notificacao_evento(
                orgao,
                manif,
                EventoNotificacao.ANDAMENTO,
                texto_evento=texto,
            )
            return {"manifestacao": manif, "tramite": tramite}

        if acao == "reabrir":
            return _acao_reabrir(orgao, manif, pessoa, payload)

        texto = _exigir_texto(payload, "texto", "Informe o texto da nota interna.")
        tramite = Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manif,
            evento=EventoTramite.NOTA_INTERNA,
            autor_pessoa=pessoa,
            texto=texto,
            visivel_cidadao=False,
        )
        return {"manifestacao": manif, "tramite": tramite}
