import json
import math
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from automacao.models import ReiteracaoManifestacao
from geointeligencia.models import (
    AlertaCriseTerritorial,
    ApoioGeografico,
    BoletimExecutivo,
    CriticidadeCrise,
    EtapaEvidencia,
    EvidenciaResolucao,
    RotaRegional,
    SituacaoAlertaCrise,
)
from ia.servicos import classificar_texto_ia, mascarar_dados_pessoais
from manifestacoes.models import (
    Encaminhamento,
    EventoTramite,
    Manifestacao,
    SituacaoEncaminhamento,
    TipoManifestacao,
    Tramite,
)
from nucleo.models import Assunto, EstadoInterno, Orgao, Regiao, Unidade

RAIO_TERRA_METROS = 6371000.0


def calcular_distancia_metros(lat1, lng1, lat2, lng2) -> float:
    """Distância Haversine em metros entre duas coordenadas decimais."""
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lng2) - float(lng1))
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * RAIO_TERRA_METROS * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def buscar_chamados_proximos(
    orgao: Orgao,
    lat,
    lng,
    *,
    raio_metros: int = 200,
    dias: int = 30,
    assunto_id: int | None = None,
) -> list[dict]:
    """Localiza manifestações públicas abertas próximas sem vazar denúncias (RF-GEO-01)."""
    if lat is None or lng is None:
        return []
    limite = timezone.now() - timedelta(days=max(1, int(dias)))
    qs = (
        Manifestacao.todos_orgaos.select_related("assunto", "regiao")
        .filter(
            orgao=orgao,
            criado_em__gte=limite,
            local_lat__isnull=False,
            local_lng__isnull=False,
        )
        .exclude(tipo=TipoManifestacao.DENUNCIA)
        .exclude(status__in=[EstadoInterno.ENCERRADA, EstadoInterno.RESPONDIDA])
        .annotate(total_apoios=Count("apoios_geograficos"))
    )
    if assunto_id:
        qs = qs.filter(assunto_id=assunto_id)

    encontrados: list[dict] = []
    for m in qs.order_by("-criado_em")[:200]:
        dist = calcular_distancia_metros(lat, lng, m.local_lat, m.local_lng)
        if dist <= raio_metros:
            encontrados.append(
                {
                    "id": m.id,
                    "protocolo": m.protocolo,
                    "tipo": m.tipo,
                    "assunto_nome": m.assunto.nome if m.assunto_id else "",
                    "regiao_nome": m.regiao.nome if m.regiao_id else "",
                    "status": m.status,
                    "distancia_metros": round(dist, 1),
                    "total_apoios": m.total_apoios,
                    "resumo_local": m.local_complemento or m.local_referencia or "Local georreferenciado",
                    "lat": round(float(m.local_lat), 3),
                    "lng": round(float(m.local_lng), 3),
                }
            )
    encontrados.sort(key=lambda item: (item["distancia_metros"], -item["total_apoios"]))
    return encontrados[:10]


def apoiar_manifestacao_proxima(
    orgao: Orgao,
    manifestacao: Manifestacao,
    *,
    email_contato: str = "",
    telefone_contato: str = "",
    local_lat=None,
    local_lng=None,
    observacao: str = "",
) -> dict:
    """Registra apoio em 1 clique sobre chamado público próximo evitando duplicidade (RF-GEO-01)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")
    if manifestacao.tipo == TipoManifestacao.DENUNCIA:
        raise ValidationError("Denúncias sigilosas não aceitam apoio público.")

    with transaction.atomic():
        apoio = ApoioGeografico.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            email_contato=str(email_contato or "").strip(),
            telefone_contato=str(telefone_contato or "").strip(),
            local_lat=local_lat,
            local_lng=local_lng,
            observacao=str(observacao or "").strip()[:240],
        )
        total_apoios = ApoioGeografico.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).count()
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            evento=EventoTramite.NOTA_INTERNA,
            texto=(f"Apoio geográfico registrado ({total_apoios} cidadão(s) apoiando este mesmo ponto)."),
            visivel_cidadao=True,
        )
    return {"apoio_id": apoio.id, "total_apoios": total_apoios, "protocolo": manifestacao.protocolo}


def _extrair_anel_poligono(contorno_texto: str) -> list[tuple[float, float]]:
    """Extrai vértices (lng, lat) de GeoJSON Polygon ou WKT POLYGON((lng lat, ...))."""
    txt = str(contorno_texto or "").strip()
    if not txt:
        return []
    if txt.startswith("{"):
        try:
            obj = json.loads(txt)
            if obj.get("type") == "Polygon" and obj.get("coordinates"):
                return [(float(p[0]), float(p[1])) for p in obj["coordinates"][0]]
            if obj.get("type") == "Feature" and obj.get("geometry", {}).get("type") == "Polygon":
                return [(float(p[0]), float(p[1])) for p in obj["geometry"]["coordinates"][0]]
        except (ValueError, KeyError, IndexError, TypeError):
            return []
    m = re.search(r"POLYGON\s*\(\(\s*([^)]+)\s*\)\)", txt, flags=re.IGNORECASE)
    if m:
        pontos: list[tuple[float, float]] = []
        for par in m.group(1).split(","):
            partes = par.strip().split()
            if len(partes) >= 2:
                try:
                    pontos.append((float(partes[0]), float(partes[1])))
                except ValueError:
                    return []
        return pontos
    return []


def ponto_em_poligono(lat, lng, contorno_texto: str) -> bool:
    """Algoritmo ray-casting para verificar se (lat, lng) pertence ao polígono da região."""
    anel = _extrair_anel_poligono(contorno_texto)
    if len(anel) < 3:
        return False
    x = float(lng)
    y = float(lat)
    dentro = False
    n = len(anel)
    for i in range(n):
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % n]
        cruza_y = (y1 > y) != (y2 > y)
        if cruza_y:
            x_intersec = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < x_intersec:
                dentro = not dentro
    return dentro


def identificar_regiao_por_coordenada(orgao: Orgao, lat, lng) -> Regiao | None:
    """Retorna a primeira região ativa cujo polígono contém a coordenada (RF-GEO-04)."""
    if lat is None or lng is None:
        return None
    for regiao in Regiao.todos_orgaos.filter(orgao=orgao).exclude(contorno="").order_by("id"):
        if ponto_em_poligono(lat, lng, regiao.contorno):
            return regiao
    return None


def resolver_unidade_por_regiao(
    orgao: Orgao,
    lat,
    lng,
    assunto: Assunto | None = None,
) -> tuple[Regiao | None, Unidade | None]:
    """Identifica região por polígono e unidade configurada em RotaRegional (RF-GEO-04)."""
    regiao = identificar_regiao_por_coordenada(orgao, lat, lng)
    if regiao is None:
        return None, None
    rota = None
    if assunto is not None:
        rota = (
            RotaRegional.todos_orgaos.select_related("unidade")
            .filter(orgao=orgao, regiao=regiao, assunto=assunto, ativa=True)
            .first()
        )
    if rota is None:
        rota = (
            RotaRegional.todos_orgaos.select_related("unidade")
            .filter(orgao=orgao, regiao=regiao, assunto__isnull=True, ativa=True)
            .first()
        )
    return regiao, (rota.unidade if rota is not None else None)


def avaliar_crise_territorial(
    orgao: Orgao,
    manifestacao: Manifestacao,
    *,
    raio_metros: int = 300,
    janela_horas: int = 24,
    limiar: int = 3,
) -> AlertaCriseTerritorial | None:
    """Detecta concentração de ocorrências públicas no mesmo raio/janela (RF-GEO-03)."""
    if (
        manifestacao.tipo == TipoManifestacao.DENUNCIA
        or manifestacao.local_lat is None
        or manifestacao.local_lng is None
    ):
        return None

    inicio_janela = timezone.now() - timedelta(hours=max(1, int(janela_horas)))
    candidatas = (
        Manifestacao.todos_orgaos.filter(
            orgao=orgao,
            criado_em__gte=inicio_janela,
            local_lat__isnull=False,
            local_lng__isnull=False,
        )
        .exclude(tipo=TipoManifestacao.DENUNCIA)
        .order_by("-criado_em")[:200]
    )
    proximas = [
        m
        for m in candidatas
        if calcular_distancia_metros(manifestacao.local_lat, manifestacao.local_lng, m.local_lat, m.local_lng)
        <= raio_metros
    ]
    total = len(proximas)
    if total < limiar:
        return None

    criticidade = CriticidadeCrise.CRITICA if total >= limiar * 2 else CriticidadeCrise.ALTA
    alertas_abertos = AlertaCriseTerritorial.todos_orgaos.filter(
        orgao=orgao, situacao=SituacaoAlertaCrise.ABERTO
    )
    existente = None
    for a in alertas_abertos:
        if (
            calcular_distancia_metros(
                manifestacao.local_lat, manifestacao.local_lng, a.centro_lat, a.centro_lng
            )
            <= raio_metros
        ):
            existente = a
            break

    if existente is not None:
        existente.ocorrencias = max(existente.ocorrencias, total)
        existente.criticidade = criticidade
        existente.save(update_fields=["ocorrencias", "criticidade", "atualizado_em"])
        return existente

    assunto_nome = manifestacao.assunto.nome if manifestacao.assunto_id else "Demandas"
    regiao_nome = manifestacao.regiao.nome if manifestacao.regiao_id else "foco local"
    alerta = AlertaCriseTerritorial.todos_orgaos.create(
        orgao=orgao,
        regiao=manifestacao.regiao,
        assunto=manifestacao.assunto,
        titulo=f"Pico de {assunto_nome} em {regiao_nome}",
        centro_lat=manifestacao.local_lat,
        centro_lng=manifestacao.local_lng,
        raio_metros=raio_metros,
        ocorrencias=total,
        criticidade=criticidade,
        situacao=SituacaoAlertaCrise.ABERTO,
    )
    Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        evento=EventoTramite.NOTA_INTERNA,
        texto=(
            f"Alerta preventivo de crise territorial aberto: {alerta.titulo} "
            f"({total} ocorrências em {raio_metros} m / {janela_horas} h)."
        ),
        visivel_cidadao=False,
    )
    return alerta


def aplicar_geo_inteligencia_registro(orgao: Orgao, manifestacao: Manifestacao) -> dict:
    """Aplica roteamento por polígono regional e detecção de crise no registro (RF-GEO-03, RF-GEO-04)."""
    if manifestacao.local_lat is None or manifestacao.local_lng is None:
        return {"encaminhou_regional": False, "alerta_crise": None}

    _, unidade_reg = resolver_unidade_por_regiao(
        orgao, manifestacao.local_lat, manifestacao.local_lng, assunto=manifestacao.assunto
    )
    encaminhou = False
    if (
        unidade_reg is not None
        and not Encaminhamento.todos_orgaos.filter(
            orgao=orgao, manifestacao=manifestacao, para_unidade=unidade_reg
        ).exists()
    ):
        Encaminhamento.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            para_unidade=unidade_reg,
            despacho=(
                f"Roteamento automático por polígono regional ({manifestacao.regiao.nome}) "
                f"para {unidade_reg.nome}."
            ),
            prazo_final=manifestacao.prazo_final,
            situacao=SituacaoEncaminhamento.PENDENTE,
            automatico=True,
        )
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            evento=EventoTramite.NOTA_INTERNA,
            texto=(
                f"Roteamento geográfico automático para {unidade_reg.nome} "
                f"(região {manifestacao.regiao.nome})."
            ),
            visivel_cidadao=False,
        )
        encaminhou = True

    alerta = avaliar_crise_territorial(orgao, manifestacao)
    return {"encaminhou_regional": encaminhou, "alerta_crise": alerta}


def _agrupar_clusters(pontos: list[dict]) -> list[dict]:
    """Agrupa pontos em células de ~300 m (0.003°) para mapa de calor e lote por cluster."""
    grupos: dict[tuple[float, float], list[dict]] = defaultdict(list)
    for p in pontos:
        chave = (round(p["lat"] / 0.003) * 0.003, round(p["lng"] / 0.003) * 0.003)
        grupos[chave].append(p)

    clusters: list[dict] = []
    for (clat, clng), itens in grupos.items():
        total = len(itens)
        abertas = sum(
            1 for i in itens if i["status"] not in (EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA)
        )
        apoios = sum(i["total_apoios"] for i in itens)
        clusters.append(
            {
                "lat": round(clat, 4),
                "lng": round(clng, 4),
                "total": total,
                "abertas": abertas,
                "apoios": apoios,
                "manifestacao_ids": [i["id"] for i in itens],
                "regiao_nome": itens[0]["regiao_nome"] or "Sem região",
                "assunto_principal": itens[0]["assunto_nome"],
                "intensidade": "alta" if total >= 5 else ("media" if total >= 2 else "baixa"),
            }
        )
    clusters.sort(key=lambda c: (-c["total"], -c["apoios"]))
    return clusters


def gerar_mapa_territorial_painel(orgao: Orgao) -> dict:
    """Mapa de calor e clusters do painel interno para despacho em lote (RF-GEO-02)."""
    qs = (
        Manifestacao.todos_orgaos.select_related("assunto", "regiao")
        .filter(orgao=orgao, local_lat__isnull=False, local_lng__isnull=False)
        .annotate(total_apoios=Count("apoios_geograficos"))
        .order_by("-criado_em")[:500]
    )
    pontos = [
        {
            "id": m.id,
            "protocolo": m.protocolo,
            "tipo": m.tipo,
            "status": m.status,
            "assunto_nome": m.assunto.nome if m.assunto_id else "",
            "regiao_nome": m.regiao.nome if m.regiao_id else "Sem região",
            "lat": float(m.local_lat),
            "lng": float(m.local_lng),
            "total_apoios": m.total_apoios,
        }
        for m in qs
    ]
    return {"total_pontos": len(pontos), "pontos": pontos, "clusters": _agrupar_clusters(pontos)}


def gerar_mapa_transparencia_publica(orgao: Orgao) -> dict:
    """Mapa público anonimizado sem denúncias nem dados pessoais (RF-GEO-02)."""
    qs = (
        Manifestacao.todos_orgaos.select_related("assunto", "regiao")
        .filter(orgao=orgao, local_lat__isnull=False, local_lng__isnull=False)
        .exclude(tipo=TipoManifestacao.DENUNCIA)
        .annotate(total_apoios=Count("apoios_geograficos"))
        .order_by("-criado_em")[:500]
    )
    pontos = [
        {
            "id": m.id,
            "tipo": m.tipo,
            "status": m.status,
            "assunto_nome": m.assunto.nome if m.assunto_id else "",
            "regiao_nome": m.regiao.nome if m.regiao_id else "Bairro não informado",
            "lat": round(float(m.local_lat), 3),
            "lng": round(float(m.local_lng), 3),
            "total_apoios": m.total_apoios,
        }
        for m in qs
    ]
    resolvidas = sum(1 for p in pontos if p["status"] in (EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA))
    return {
        "total_pontos": len(pontos),
        "resolvidas": resolvidas,
        "pontos": pontos,
        "clusters": _agrupar_clusters(pontos),
    }


def triar_relato_multimodal(
    orgao: Orgao,
    *,
    texto: str = "",
    nome_audio: str = "",
    conteudo_audio: bytes = b"",
    texto_transcricao_mock: str = "",
    local_lat=None,
    local_lng=None,
) -> dict:
    """Triagem assistida texto/áudio/GPS com mascaramento obrigatório (RF-GEO-05, RNF-IA-03)."""
    partes: list[str] = []
    if str(texto or "").strip():
        partes.append(str(texto).strip())
    if texto_transcricao_mock.strip():
        partes.append(texto_transcricao_mock.strip())
    elif nome_audio and conteudo_audio:
        nome_seguro = Path(nome_audio).name
        partes.append(f"Transcrição preliminar do áudio '{nome_seguro}'.")

    texto_combinado = " ".join(partes).strip() or "Relato recebido via triagem assistida."
    texto_mascarado = mascarar_dados_pessoais(texto_combinado)
    pred = classificar_texto_ia(orgao, texto_mascarado)

    regiao, unidade_reg = (
        resolver_unidade_por_regiao(orgao, local_lat, local_lng)
        if (local_lat is not None and local_lng is not None)
        else (None, None)
    )
    return {
        **pred,
        "texto_mascarado": texto_mascarado,
        "regiao_id": regiao.id if regiao is not None else None,
        "regiao_nome": regiao.nome if regiao is not None else "",
        "unidade_regional_id": unidade_reg.id if unidade_reg is not None else pred.get("unidade_id"),
        "unidade_regional_nome": unidade_reg.nome if unidade_reg is not None else pred.get("unidade_nome"),
        "requer_revisao_humana": True,
    }


def calcular_termometro_roi(orgao: Orgao, *, custo_medio_judicializacao: float = 1500.0) -> dict:
    """Calcula tempo médio por secretaria, taxa de reiteração e economia estimada (RF-GEO-06)."""
    qs = Manifestacao.todos_orgaos.select_related("assunto__unidade_padrao").filter(orgao=orgao)
    total = qs.count()
    resolvidas_qs = qs.filter(status__in=[EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA])
    total_resolvidas = resolvidas_qs.count()
    resolvidas_no_prazo = sum(
        1
        for m in resolvidas_qs
        if m.respondida_em is not None and timezone.localtime(m.respondida_em).date() <= m.prazo_final
    )
    total_reiteracoes = ReiteracaoManifestacao.todos_orgaos.filter(orgao=orgao).count()
    total_apoios = ApoioGeografico.todos_orgaos.filter(orgao=orgao).count()

    por_unidade_dados: dict[str, list[float]] = defaultdict(list)
    for m in resolvidas_qs:
        unidade_nome = (
            m.assunto.unidade_padrao.nome
            if (m.assunto_id and m.assunto.unidade_padrao_id)
            else "Ouvidoria Geral"
        )
        if m.respondida_em is not None and m.criado_em is not None:
            horas = max(0.0, (m.respondida_em - m.criado_em).total_seconds() / 3600.0)
            por_unidade_dados[unidade_nome].append(horas)

    por_secretaria = [
        {
            "unidade": nome,
            "resolvidas": len(tempos),
            "tempo_medio_horas": round(sum(tempos) / len(tempos), 2) if tempos else 0.0,
        }
        for nome, tempos in sorted(por_unidade_dados.items())
    ]

    taxa_reiteracao = round((total_reiteracoes / total) * 100.0, 2) if total else 0.0
    economia_estimada = round((resolvidas_no_prazo + total_apoios) * float(custo_medio_judicializacao), 2)
    return {
        "total_manifestacoes": total,
        "total_resolvidas": total_resolvidas,
        "resolvidas_no_prazo": resolvidas_no_prazo,
        "total_reiteracoes": total_reiteracoes,
        "total_apoios": total_apoios,
        "taxa_reiteracao_pct": taxa_reiteracao,
        "economia_estimada": economia_estimada,
        "por_secretaria": por_secretaria,
    }


def gerar_boletim_executivo_semanal(orgao: Orgao, *, dias: int = 7) -> BoletimExecutivo:
    """Gera e persiste resumo executivo semanal para prefeito e secretários (RF-GEO-07)."""
    hoje = timezone.localdate()
    inicio_data = hoje - timedelta(days=max(1, int(dias)))
    inicio_dt = timezone.now() - timedelta(days=max(1, int(dias)))

    qs_periodo = Manifestacao.todos_orgaos.select_related("regiao").filter(
        orgao=orgao, criado_em__gte=inicio_dt
    )
    total_abertas = qs_periodo.count()
    resolvidas = qs_periodo.filter(status__in=[EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA]).count()
    gargalos = (
        Manifestacao.todos_orgaos.filter(
            orgao=orgao,
            prazo_final__lte=hoje + timedelta(days=3),
        )
        .exclude(status__in=[EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA])
        .count()
    )

    top_regioes = list(
        qs_periodo.exclude(regiao__isnull=True)
        .values("regiao__nome")
        .annotate(qtd=Count("id"))
        .order_by("-qtd")[:3]
    )
    if top_regioes:
        regioes_txt = ", ".join(f"{r['regiao__nome']} ({r['qtd']})" for r in top_regioes)
    else:
        regioes_txt = "Sem regiões identificadas no período"

    destaque = (
        f"{resolvidas} demanda(s) concluída(s) no período."
        if resolvidas
        else "Equipe atuando na triagem e no cumprimento de prazos."
    )
    titulo = f"Boletim Executivo {orgao.nome} ({inicio_data:%d/%m} a {hoje:%d/%m/%Y})"
    resumo_texto = (
        f"{titulo}\n"
        f"- Novas manifestações: {total_abertas} | Resolvidas: {resolvidas}\n"
        f"- Top 3 regiões: {regioes_txt}\n"
        f"- Gargalos (vencidos ou vencendo em 3 dias): {gargalos}\n"
        f"- Destaque positivo: {destaque}"
    )

    return BoletimExecutivo.todos_orgaos.create(
        orgao=orgao,
        periodo_inicio=inicio_data,
        periodo_fim=hoje,
        titulo=titulo,
        resumo_texto=resumo_texto,
        total_abertas_periodo=total_abertas,
        resolvidas_periodo=resolvidas,
        gargalos_vencendo=gargalos,
    )


def registrar_evidencia_resolucao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    *,
    tipo_etapa: str,
    nome_original: str,
    storage_path: str,
    descricao: str = "",
    publica: bool = False,
) -> EvidenciaResolucao:
    """Registra evidência antes/depois bloqueando publicação em denúncias (RF-GEO-08)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")
    if tipo_etapa not in EtapaEvidencia.values:
        raise ValidationError("Etapa de evidência inválida (use 'antes' ou 'depois').")
    if publica and manifestacao.tipo == TipoManifestacao.DENUNCIA:
        raise ValidationError("Denúncias sigilosas não podem ter evidências publicadas no mapa público.")

    return EvidenciaResolucao.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        tipo_etapa=tipo_etapa,
        nome_original=Path(nome_original or "evidencia.jpg").name,
        storage_path=storage_path,
        descricao=str(descricao or "").strip()[:240],
        publica=bool(publica),
    )


def obter_carteira_impacto_manifestacao(orgao: Orgao, manifestacao: Manifestacao) -> dict:
    """Retorna fotos antes/depois e total de cidadãos impactados pela demanda (RF-GEO-08)."""
    evidencias = list(
        EvidenciaResolucao.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).order_by(
            "criado_em", "id"
        )
    )
    apoios = ApoioGeografico.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).count()
    return {
        "antes": [e for e in evidencias if e.tipo_etapa == EtapaEvidencia.ANTES],
        "depois": [e for e in evidencias if e.tipo_etapa == EtapaEvidencia.DEPOIS],
        "total_apoios": apoios,
        "total_cidadaos_impactados": 1 + apoios,
    }


def listar_evidencias_publicas_antes_depois(orgao: Orgao, limite: int = 12) -> list[dict]:
    """Lista pares públicos antes/depois para vitrine de transparência (RF-GEO-02, RF-GEO-08)."""
    qs = (
        EvidenciaResolucao.todos_orgaos.select_related("manifestacao__assunto", "manifestacao__regiao")
        .filter(orgao=orgao, publica=True)
        .exclude(manifestacao__tipo=TipoManifestacao.DENUNCIA)
        .order_by("-criado_em")[:60]
    )
    por_manif: dict[int, dict] = {}
    for ev in qs:
        m = ev.manifestacao
        entry = por_manif.setdefault(
            m.id,
            {
                "assunto": m.assunto.nome if m.assunto_id else "Serviço público",
                "regiao": m.regiao.nome if m.regiao_id else "Bairro não informado",
                "antes": [],
                "depois": [],
            },
        )
        entry[ev.tipo_etapa].append(ev)
    return list(por_manif.values())[:limite]
