import re
import textwrap
import time
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ia.models import DecisaoIaSugestao, IaSugestao, TipoIaSugestao
from manifestacoes.models import (
    Anexo,
    Encaminhamento,
    Manifestacao,
    ModeloResposta,
    OrigemAnexo,
    SituacaoEncaminhamento,
)
from manifestacoes.servicos_fluxo import executar_acao
from nucleo.models import Assunto, Orgao, Pessoa, Unidade

_REGEX_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_REGEX_CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_REGEX_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_REGEX_TELEFONE = re.compile(r"\b(?:\+55\s?)?(?:\(?\d{2}\)?\s?)?\d{4,5}-?\d{4}\b")


def mascarar_dados_pessoais(texto: str) -> str:
    """Mascara CPF, CNPJ, e-mail e telefone antes de enviar ao modelo (RNF-IA-03)."""
    saida = str(texto or "")
    saida = _REGEX_CNPJ.sub("[CNPJ]", saida)
    saida = _REGEX_CPF.sub("[CPF]", saida)
    saida = _REGEX_EMAIL.sub("[EMAIL]", saida)
    saida = _REGEX_TELEFONE.sub("[TELEFONE]", saida)
    return saida


def _tokens(texto: str) -> set[str]:
    return {t for t in re.findall(r"[a-zA-ZÀ-ÿ0-9]+", str(texto or "").lower()) if len(t) >= 3}


def classificar_texto_ia(orgao: Orgao, texto: str) -> dict:
    """Classifica relato localmente com mascaramento prévio (RF-IA-02, RNF-IA-03)."""
    texto_limpo = mascarar_dados_pessoais(texto)
    toks = _tokens(texto_limpo)
    txt_low = texto_limpo.lower()

    if any(p in txt_low for p in ("urgente", "risco", "emergência", "emergencia", "perigo", "acidente")):
        urgencia = "alta"
    elif any(p in txt_low for p in ("elogio", "parabéns", "parabens", "sugestão", "sugestao")):
        urgencia = "baixa"
    else:
        urgencia = "media"

    if any(p in txt_low for p in ("denúncia", "denuncia", "fraude", "assédio", "assedio")):
        tipo = "denuncia"
    elif any(p in txt_low for p in ("elogio", "parabéns", "parabens")):
        tipo = "elogio"
    elif any(p in txt_low for p in ("sugestão", "sugestao")):
        tipo = "sugestao"
    elif any(p in txt_low for p in ("informação", "informacao", "lai", "balancete")):
        tipo = "pedido_informacao"
    else:
        tipo = "reclamacao"

    assuntos = list(
        Assunto.todos_orgaos.select_related("unidade_padrao").filter(orgao=orgao, ativo=True).order_by("id")
    )
    unidades = list(Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("id"))

    melhor_assunto = None
    melhor_score = -1
    for assunto in assuntos:
        score = len(toks & _tokens(assunto.nome))
        if score > melhor_score:
            melhor_score = score
            melhor_assunto = assunto

    unidade_id = None
    unidade_nome = ""
    if melhor_assunto is not None and melhor_assunto.unidade_padrao_id:
        unidade_id = melhor_assunto.unidade_padrao_id
        unidade_nome = melhor_assunto.unidade_padrao.nome
    elif unidades:
        unidade_id = unidades[0].id
        unidade_nome = unidades[0].nome

    return {
        "tipo": tipo,
        "assunto_id": melhor_assunto.id if melhor_assunto else None,
        "assunto_nome": melhor_assunto.nome if melhor_assunto else "",
        "unidade_id": unidade_id,
        "unidade_nome": unidade_nome,
        "urgencia": urgencia,
        "texto_mascarado": texto_limpo,
    }


def gerar_resumo_ia(orgao: Orgao, manifestacao: Manifestacao) -> IaSugestao:
    """Gera resumo de até 3 linhas com texto previamente mascarado (RF-IA-06, RNF-IA-03)."""
    t0 = time.monotonic()
    base = mascarar_dados_pessoais(manifestacao.descricao)
    pareceres = list(
        Encaminhamento.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao)
        .exclude(parecer_texto="")
        .values_list("parecer_texto", flat=True)
    )
    pareceres_m = [mascarar_dados_pessoais(p) for p in pareceres if str(p or "").strip()]
    primeira = textwrap.shorten(" ".join(base.split()), width=140, placeholder="...")
    linhas = [f"Relato: {primeira}"]
    if pareceres_m:
        consolidado = textwrap.shorten(" / ".join(pareceres_m), width=140, placeholder="...")
        linhas.append(f"Pareceres ({len(pareceres_m)}): {consolidado}")
    linhas.append("Sugestão automática da IA — sujeita à revisão humana.")
    texto_enviado = base + ("\n" + "\n".join(pareceres_m) if pareceres_m else "")
    duracao_ms = max(0, int((time.monotonic() - t0) * 1000))

    return IaSugestao.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        tipo_sugestao=TipoIaSugestao.RESUMO,
        conteudo_sugerido="\n".join(linhas[:3]),
        texto_enviado_mascarado=texto_enviado,
        decisao=DecisaoIaSugestao.PENDENTE,
        provedor="local",
        tempo_ms=duracao_ms,
    )


def gerar_sugestao_resposta_ia(orgao: Orgao, manifestacao: Manifestacao) -> IaSugestao:
    """Consolida pareceres no tom dos modelos do órgão sem enviar automaticamente (RF-IA-07, RN-IA-01)."""
    t0 = time.monotonic()
    base = mascarar_dados_pessoais(manifestacao.descricao)
    pareceres = list(
        Encaminhamento.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao)
        .exclude(parecer_texto="")
        .values_list("parecer_texto", flat=True)
    )
    pareceres_m = [mascarar_dados_pessoais(p) for p in pareceres if str(p or "").strip()]
    modelo = ModeloResposta.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("id").first()
    if modelo is not None:
        abertura = mascarar_dados_pessoais(modelo.corpo.replace("{protocolo}", manifestacao.protocolo))
    else:
        abertura = "Prezado(a) cidadão(ã), agradecemos seu contato com a Ouvidoria."
    corpo_pareceres = (
        " ".join(f"Retorno técnico: {p}" for p in pareceres_m)
        if pareceres_m
        else "Sua manifestação foi analisada pelas áreas competentes."
    )
    texto_enviado = base + ("\n" + "\n".join(pareceres_m) if pareceres_m else "")
    duracao_ms = max(0, int((time.monotonic() - t0) * 1000))

    return IaSugestao.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        tipo_sugestao=TipoIaSugestao.RESPOSTA,
        conteudo_sugerido=f"{abertura}\n\n{corpo_pareceres}\n\nPermanecemos à disposição.",
        texto_enviado_mascarado=texto_enviado,
        decisao=DecisaoIaSugestao.PENDENTE,
        provedor="local",
        tempo_ms=duracao_ms,
    )


def gerar_sugestao_destino_ia(
    orgao: Orgao,
    manifestacao: Manifestacao,
    unidade_excluida: Unidade | None = None,
) -> IaSugestao:
    """Sugere unidade alternativa com justificativa curta (RF-IA-08)."""
    t0 = time.monotonic()
    base = mascarar_dados_pessoais(manifestacao.descricao)
    toks = _tokens(base)
    unidades = list(Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("id"))
    if unidade_excluida is not None:
        unidades = [u for u in unidades if u.id != unidade_excluida.id]

    melhor = None
    melhor_score = -1
    for unidade in unidades:
        nome_low = unidade.nome.lower()
        score = len(toks & _tokens(unidade.nome))
        if manifestacao.assunto_id and manifestacao.assunto.unidade_padrao_id == unidade.id:
            score += 5
        if "obra" in nome_low and any(
            p in toks for p in ("buraco", "asfalto", "rua", "poste", "avenida", "calçada")
        ):
            score += 3
        if score > melhor_score:
            melhor_score = score
            melhor = unidade

    duracao_ms = max(0, int((time.monotonic() - t0) * 1000))
    if melhor is None:
        conteudo = "Não há unidade alternativa ativa disponível para sugestão."
    else:
        conteudo = (
            f"Sugere-se encaminhar para '{melhor.nome}' "
            "por maior aderência técnica ao relato e ao assunto informado."
        )

    return IaSugestao.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        tipo_sugestao=TipoIaSugestao.DESTINO,
        conteudo_sugerido=conteudo,
        texto_enviado_mascarado=base,
        unidade_sugerida=melhor,
        decisao=DecisaoIaSugestao.PENDENTE,
        provedor="local",
        tempo_ms=duracao_ms,
    )


def transcrever_audio_manifestacao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    nome_arquivo: str,
    conteudo_audio: bytes,
    texto_transcricao_mock: str = "",
) -> IaSugestao:
    """Preserva o áudio original como anexo e cria transcrição pendente de revisão (RF-IA-04)."""
    t0 = time.monotonic()
    if not conteudo_audio:
        raise ValidationError("Conteúdo de áudio não pode ser vazio.")
    nome_limpo = Path(nome_arquivo or "audio.mp3").name
    storage_path = f"orgaos/{orgao.id}/manifestacoes/{manifestacao.id}/audios/{nome_limpo}"

    with transaction.atomic():
        Anexo.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            storage_path=storage_path,
            nome_original=nome_limpo,
            mime_detectado="audio/mpeg",
            tamanho_bytes=len(conteudo_audio),
            origem=OrigemAnexo.CIDADAO,
        )
        texto_bruto = texto_transcricao_mock.strip() or (
            f"Transcrição automática preliminar do áudio '{nome_limpo}' (revisão obrigatória)."
        )
        texto_mascarado = mascarar_dados_pessoais(texto_bruto)
        duracao_ms = max(0, int((time.monotonic() - t0) * 1000))
        return IaSugestao.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            tipo_sugestao=TipoIaSugestao.TRANSCRICAO,
            conteudo_sugerido=texto_bruto,
            texto_enviado_mascarado=texto_mascarado,
            decisao=DecisaoIaSugestao.PENDENTE,
            provedor="local",
            tempo_ms=duracao_ms,
        )


def registrar_decisao_sugestao(
    orgao: Orgao,
    sugestao: IaSugestao,
    usuario,
    pessoa: Pessoa,
    decisao: str,
    texto_final: str = "",
) -> IaSugestao:
    """Registra revisão humana obrigatória; resposta aceita/editada dispara envio conclusivo (RN-IA-01)."""
    if sugestao.orgao_id != orgao.id:
        raise ValidationError("Sugestão não pertence ao órgão informado.")
    decisoes_validas = {
        DecisaoIaSugestao.ACEITA,
        DecisaoIaSugestao.EDITADA,
        DecisaoIaSugestao.REJEITADA,
    }
    if decisao not in decisoes_validas:
        raise ValidationError("Decisão de revisão inválida.")

    if decisao == DecisaoIaSugestao.EDITADA and not str(texto_final or "").strip():
        raise ValidationError("Informe o texto final ao editar uma sugestão.")

    texto_efetivo = (
        str(texto_final).strip() if decisao == DecisaoIaSugestao.EDITADA else sugestao.conteudo_sugerido
    )

    with transaction.atomic():
        sugestao.decisao = decisao
        sugestao.texto_final = "" if decisao == DecisaoIaSugestao.REJEITADA else texto_efetivo
        sugestao.revisado_por = pessoa
        sugestao.revisado_em = timezone.now()
        sugestao.save(update_fields=["decisao", "texto_final", "revisado_por", "revisado_em"])

        if sugestao.tipo_sugestao == TipoIaSugestao.RESPOSTA and decisao in (
            DecisaoIaSugestao.ACEITA,
            DecisaoIaSugestao.EDITADA,
        ):
            payload = {"texto": texto_efetivo}
            ha_enc_aberto = Encaminhamento.todos_orgaos.filter(
                orgao=orgao,
                manifestacao=sugestao.manifestacao,
                situacao__in=[
                    SituacaoEncaminhamento.PENDENTE,
                    SituacaoEncaminhamento.EM_TRATAMENTO,
                    SituacaoEncaminhamento.VENCIDO,
                ],
            ).exists()
            if ha_enc_aberto:
                payload["justificativa_pendencia"] = (
                    "Conclusão registrada pelo ouvidor após revisão da sugestão de IA."
                )
            executar_acao(orgao, sugestao.manifestacao, usuario, "responder_conclusiva", payload)

    return sugestao
