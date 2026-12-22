import re
import textwrap

from app.mascaramento import mascarar_dados_pessoais


def _tokens(texto: str) -> set[str]:
    return {t for t in re.findall(r"[a-zA-ZÀ-ÿ0-9]+", str(texto or "").lower()) if len(t) >= 3}


def classificar(texto: str, assuntos: list[dict], unidades: list[dict]) -> dict:
    """Classifica relato sugerindo tipo, assunto, unidade e urgência (RF-IA-02)."""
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

    melhor_assunto = None
    melhor_score = -1
    for a in assuntos:
        nome = str(a.get("nome") or "")
        score = len(toks & _tokens(nome))
        if score > melhor_score:
            melhor_score = score
            melhor_assunto = a

    unidade_nome = ""
    unidade_id = None
    if melhor_assunto and melhor_assunto.get("unidade_padrao_id"):
        unidade_id = melhor_assunto.get("unidade_padrao_id")
        unidade_nome = str(melhor_assunto.get("unidade_padrao_nome") or "")
    elif unidades:
        unidade_id = unidades[0].get("id")
        unidade_nome = str(unidades[0].get("nome") or "")

    return {
        "tipo": tipo,
        "assunto_id": melhor_assunto.get("id") if melhor_assunto else None,
        "assunto_nome": str(melhor_assunto.get("nome") or "") if melhor_assunto else "",
        "unidade_id": unidade_id,
        "unidade_nome": unidade_nome,
        "urgencia": urgencia,
        "texto_mascarado": texto_limpo,
    }


def resumir(relato: str, pareceres: list[str] | None = None) -> dict:
    """Gera resumo objetivo de até 3 linhas (RF-IA-06)."""
    base = mascarar_dados_pessoais(relato)
    pareceres_m = [mascarar_dados_pessoais(p) for p in (pareceres or []) if str(p or "").strip()]
    primeira = textwrap.shorten(" ".join(base.split()), width=140, placeholder="...")
    linhas = [f"Relato: {primeira}"]
    if pareceres_m:
        consolidado = textwrap.shorten(" / ".join(pareceres_m), width=140, placeholder="...")
        linhas.append(f"Pareceres ({len(pareceres_m)}): {consolidado}")
    linhas.append("Sugestão automática da IA — sujeita à revisão humana.")
    return {
        "resultado": "\n".join(linhas[:3]),
        "texto_mascarado": base + ("\n" + "\n".join(pareceres_m) if pareceres_m else ""),
    }


def sugerir_resposta(
    relato: str, pareceres: list[str] | None = None, modelos: list[str] | None = None
) -> dict:
    """Consolida pareceres das unidades no tom dos modelos do órgão (RF-IA-07)."""
    base = mascarar_dados_pessoais(relato)
    pareceres_m = [mascarar_dados_pessoais(p) for p in (pareceres or []) if str(p or "").strip()]
    abertura = (
        mascarar_dados_pessoais(modelos[0])
        if modelos
        else "Prezado(a) cidadão(ã), agradecemos seu contato com a Ouvidoria."
    )
    corpo_pareceres = (
        " ".join(f"Retorno técnico: {p}" for p in pareceres_m)
        if pareceres_m
        else "Sua manifestação foi analisada pelas áreas competentes."
    )
    return {
        "resultado": f"{abertura}\n\n{corpo_pareceres}\n\nPermanecemos à disposição.",
        "texto_mascarado": base + ("\n" + "\n".join(pareceres_m) if pareceres_m else ""),
    }


def sugerir_destino(relato: str, unidades: list[dict], unidade_excluida_id: int | None = None) -> dict:
    """Sugere unidade de destino alternativa com justificativa curta (RF-IA-08)."""
    base = mascarar_dados_pessoais(relato)
    toks = _tokens(base)
    candidatas = [u for u in unidades if u.get("id") != unidade_excluida_id]
    melhor = None
    melhor_score = -1
    for u in candidatas:
        score = len(toks & _tokens(str(u.get("nome") or "")))
        if "obra" in str(u.get("nome") or "").lower() and any(
            p in toks for p in ("buraco", "asfalto", "rua", "poste", "avenida", "calçada")
        ):
            score += 3
        if score > melhor_score:
            melhor_score = score
            melhor = u
    if melhor is None:
        return {"unidade_id": None, "unidade_nome": "", "resultado": "Sem unidade alternativa.", "texto_mascarado": base}
    return {
        "unidade_id": melhor.get("id"),
        "unidade_nome": melhor.get("nome"),
        "resultado": (
            f"Sugere-se encaminhar para '{melhor.get('nome')}' "
            "por maior aderência técnica ao relato informado."
        ),
        "texto_mascarado": base,
    }
