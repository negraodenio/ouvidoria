import re
from datetime import date, timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from nucleo.models import EstadoInterno, Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao

_NOMES_TIPO = {
    "reclamacao": "Reclamação",
    "denuncia": "Denúncia",
    "sugestao": "Sugestão",
    "elogio": "Elogio",
    "solicitacao": "Solicitação",
    "pedido_informacao": "Pedido de informação (LAI)",
}

_NOMES_CANAL = {
    "web": "Portal web",
    "whatsapp": "WhatsApp",
    "email": "E-mail",
    "presencial": "Presencial",
    "telefone": "Telefone",
    "app": "Aplicativo",
}

_NOMES_FLUXO = {
    "ouvidoria": "Ouvidoria (Lei 13.460/2017)",
    "lai": "Acesso à Informação (LAI)",
}


def atualizar_camada_analitica() -> None:
    """Atualiza concorrentemente as materialized views da camada analítica (RNF-REL-06)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT analitico.atualizar_camada_analitica()")


def executar_consulta_analitica(
    orgao_id: int,
    sql: str,
    params: list | tuple | None = None,
    *,
    timeout_ms: int | None = None,
) -> list[dict]:
    """Executa SELECT somente leitura sob papel ouvidoria_analitico com app.orgao_id e timeout."""
    timeout_cfg = getattr(settings, "ANALITICO_STATEMENT_TIMEOUT_MS", 5000)
    ms = max(1, int(timeout_ms if timeout_ms is not None else timeout_cfg))
    orgao_int = int(orgao_id)

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL TRANSACTION READ ONLY")
        cursor.execute("SET LOCAL ROLE ouvidoria_analitico")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_int)])
        cursor.execute(f"SET LOCAL statement_timeout = {ms}")
        cursor.execute(sql, list(params or ()))
        if cursor.description is None:
            linhas = []
        else:
            colunas = [col.name for col in cursor.description]
            linhas = [dict(zip(colunas, linha, strict=True)) for linha in cursor.fetchall()]
        cursor.execute("RESET ROLE")
        cursor.execute("SET LOCAL statement_timeout = 0")
        return linhas


def _parse_data(valor) -> date | None:
    if isinstance(valor, date):
        return valor
    txt = str(valor or "").strip()
    if not txt:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", txt):
        try:
            return date.fromisoformat(txt)
        except ValueError:
            return None
    return None


def _parse_int(valor) -> int | None:
    txt = str(valor or "").strip()
    if not txt or not txt.isdigit():
        return None
    return int(txt)


def normalizar_filtros_relatorio(dados: dict | None) -> dict:
    """Normaliza parâmetros de filtragem gerencial de períodos e dimensões."""
    bruto = dados or {}
    ano = _parse_int(bruto.get("ano"))
    data_inicio = _parse_data(bruto.get("data_inicio"))
    data_fim = _parse_data(bruto.get("data_fim"))

    if ano and data_inicio is None and data_fim is None:
        data_inicio = date(ano, 1, 1)
        data_fim = date(ano, 12, 31)
    elif data_inicio is None and data_fim is None:
        periodo = _parse_int(bruto.get("periodo_dias")) or 180
        hoje = timezone.localdate()
        data_fim = hoje
        data_inicio = hoje - timedelta(days=periodo)

    return {
        "ano": ano,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "fluxo": str(bruto.get("fluxo") or "").strip(),
        "tipo": str(bruto.get("tipo") or "").strip(),
        "canal": str(bruto.get("canal") or "").strip(),
        "assunto_id": _parse_int(bruto.get("assunto_id")),
        "unidade_id": _parse_int(bruto.get("unidade_id")),
        "bairro": str(bruto.get("bairro") or bruto.get("bairro_filtro") or "").strip(),
    }


def _clausulas_where_manifestacoes(filtros: dict) -> tuple[str, list]:
    condicoes = ["1 = 1"]
    params: list = []

    if filtros.get("data_inicio"):
        condicoes.append("fm.data_criacao >= %s")
        params.append(filtros["data_inicio"])
    if filtros.get("data_fim"):
        condicoes.append("fm.data_criacao <= %s")
        params.append(filtros["data_fim"])
    if filtros.get("fluxo"):
        condicoes.append("fm.fluxo = %s")
        params.append(filtros["fluxo"])
    if filtros.get("tipo"):
        condicoes.append("fm.tipo = %s")
        params.append(filtros["tipo"])
    if filtros.get("canal"):
        condicoes.append("fm.canal = %s")
        params.append(filtros["canal"])
    if filtros.get("assunto_id"):
        condicoes.append("fm.assunto_id = %s")
        params.append(filtros["assunto_id"])
    if filtros.get("unidade_id"):
        condicoes.append("fm.unidade_atual_id = %s")
        params.append(filtros["unidade_id"])
    if filtros.get("bairro"):
        condicoes.append("fm.rotulo_bairro = %s")
        params.append(filtros["bairro"])

    return " AND ".join(condicoes), params


def _rotular_chave(mapa: dict[str, str], chave: str) -> str:
    return mapa.get(chave, chave or "Não informado")


def calcular_indicadores_painel(orgao: Orgao, filtros: dict | None = None) -> dict:
    """Calcula KPIs, dimensões, série mensal e integridade exclusivamente pelo schema analitico."""
    filtros_norm = normalizar_filtros_relatorio(filtros)
    where_sql, params = _clausulas_where_manifestacoes(filtros_norm)

    sql_resumo = f"""
        SELECT
            COUNT(*)::integer AS total,
            COUNT(*) FILTER (WHERE fm.data_resposta IS NOT NULL)::integer AS respondidas,
            COUNT(*) FILTER (WHERE fm.data_encerramento IS NOT NULL)::integer AS encerradas,
            COUNT(*) FILTER (
                WHERE fm.status NOT IN ('{EstadoInterno.RESPONDIDA}', '{EstadoInterno.ENCERRADA}')
            )::integer AS abertas,
            COUNT(*) FILTER (WHERE fm.no_prazo IS TRUE)::integer AS no_prazo_total,
            COALESCE(ROUND(AVG(fm.dias_ate_resposta)::numeric, 1), 0) AS tempo_medio_dias,
            COUNT(fa.pesquisa_id)::integer AS avaliacoes_total,
            COALESCE(ROUND(AVG(fa.nota)::numeric, 2), 0) AS satisfacao_media,
            COUNT(fa.pesquisa_id) FILTER (WHERE fa.resolvido IS TRUE)::integer AS avaliacoes_resolvidas
        FROM analitico.fato_manifestacoes fm
        LEFT JOIN analitico.fato_avaliacoes fa ON fa.manifestacao_id = fm.manifestacao_id
        WHERE {where_sql}
    """
    linha_res = executar_consulta_analitica(orgao.id, sql_resumo, params)[0]
    total = int(linha_res["total"] or 0)
    respondidas = int(linha_res["respondidas"] or 0)
    encerradas = int(linha_res["encerradas"] or 0)
    no_prazo_total = int(linha_res["no_prazo_total"] or 0)
    avaliacoes_total = int(linha_res["avaliacoes_total"] or 0)
    avaliacoes_resolvidas = int(linha_res["avaliacoes_resolvidas"] or 0)

    percentual_no_prazo = round((no_prazo_total / total) * 100, 1) if total else 0.0
    resolutividade_pesquisa_pct = (
        round((avaliacoes_resolvidas / avaliacoes_total) * 100, 1) if avaliacoes_total else 0.0
    )
    resolutividade_operacional_pct = round(((respondidas + encerradas) / total) * 100, 1) if total else 0.0

    resumo = {
        "total": total,
        "respondidas": respondidas,
        "encerradas": encerradas,
        "abertas": int(linha_res["abertas"] or 0),
        "no_prazo_total": no_prazo_total,
        "percentual_no_prazo": percentual_no_prazo,
        "tempo_medio_dias": float(linha_res["tempo_medio_dias"] or 0),
        "avaliacoes_total": avaliacoes_total,
        "satisfacao_media": float(linha_res["satisfacao_media"] or 0),
        "resolutividade_pesquisa_pct": resolutividade_pesquisa_pct,
        "resolutividade_operacional_pct": resolutividade_operacional_pct,
    }

    def _agrupar(campo_chave: str, mapa: dict[str, str] | None = None, campo_rotulo: str = "") -> list[dict]:
        col_rot = campo_rotulo or campo_chave
        sql_dim = f"""
            SELECT
                COALESCE({campo_chave}::text, '') AS chave,
                COALESCE({col_rot}::text, 'Não informado') AS rotulo,
                COUNT(*)::integer AS total,
                COUNT(*) FILTER (WHERE fm.no_prazo IS TRUE)::integer AS no_prazo
            FROM analitico.fato_manifestacoes fm
            WHERE {where_sql}
            GROUP BY 1, 2
            ORDER BY total DESC, rotulo ASC
        """
        linhas = executar_consulta_analitica(orgao.id, sql_dim, params)
        itens = []
        for row in linhas:
            qtd = int(row["total"])
            rotulo = _rotular_chave(mapa, row["chave"]) if mapa else row["rotulo"]
            itens.append(
                {
                    "chave": row["chave"],
                    "rotulo": rotulo,
                    "total": qtd,
                    "no_prazo": int(row["no_prazo"]),
                    "percentual": round((qtd / total) * 100, 1) if total else 0.0,
                }
            )
        return itens

    por_tipo = _agrupar("fm.tipo", _NOMES_TIPO)
    por_canal = _agrupar("fm.canal", _NOMES_CANAL)
    por_assunto = _agrupar("fm.assunto_id", None, "fm.rotulo_assunto")
    por_setor = _agrupar("COALESCE(fm.unidade_atual_id, 0)", None, "fm.rotulo_unidade_atual")
    por_bairro = _agrupar("fm.rotulo_bairro")

    sql_mes = f"""
        SELECT fm.ano_mes AS competencia, COUNT(*)::integer AS total
        FROM analitico.fato_manifestacoes fm
        WHERE {where_sql}
        GROUP BY fm.ano_mes
        ORDER BY fm.ano_mes ASC
    """
    serie_mensal = [
        {
            "competencia": r["competencia"],
            "total": int(r["total"]),
            "percentual": round((int(r["total"]) / total) * 100, 1) if total else 0.0,
        }
        for r in executar_consulta_analitica(orgao.id, sql_mes, params)
    ]

    sql_integ = f"""
        SELECT
            COUNT(*)::integer AS total_denuncias,
            COUNT(*) FILTER (
                WHERE fm.status NOT IN ('{EstadoInterno.RESPONDIDA}', '{EstadoInterno.ENCERRADA}')
            )::integer AS em_apuracao,
            COUNT(*) FILTER (
                WHERE fm.status IN ('{EstadoInterno.RESPONDIDA}', '{EstadoInterno.ENCERRADA}')
            )::integer AS concluidas,
            COUNT(*) FILTER (WHERE fm.no_prazo IS TRUE)::integer AS no_prazo,
            COALESCE(ROUND(AVG(fm.dias_ate_resposta)::numeric, 1), 0) AS tempo_medio_dias
        FROM analitico.fato_manifestacoes fm
        WHERE ({where_sql}) AND fm.eh_denuncia IS TRUE
    """
    row_integ = executar_consulta_analitica(orgao.id, sql_integ, params)[0]
    tot_den = int(row_integ["total_denuncias"] or 0)
    sql_integ_assunto = f"""
        SELECT fm.rotulo_assunto AS rotulo, COUNT(*)::integer AS total
        FROM analitico.fato_manifestacoes fm
        WHERE ({where_sql}) AND fm.eh_denuncia IS TRUE
        GROUP BY fm.rotulo_assunto
        ORDER BY total DESC, fm.rotulo_assunto ASC
    """
    integridade = {
        "total_denuncias": tot_den,
        "em_apuracao": int(row_integ["em_apuracao"] or 0),
        "concluidas": int(row_integ["concluidas"] or 0),
        "no_prazo_pct": round((int(row_integ["no_prazo"] or 0) / tot_den) * 100, 1) if tot_den else 0.0,
        "tempo_medio_dias": float(row_integ["tempo_medio_dias"] or 0),
        "por_assunto": executar_consulta_analitica(orgao.id, sql_integ_assunto, params),
    }

    return {
        "filtros": filtros_norm,
        "resumo": resumo,
        "por_tipo": por_tipo,
        "por_assunto": por_assunto,
        "por_setor": por_setor,
        "por_canal": por_canal,
        "por_bairro": por_bairro,
        "serie_mensal": serie_mensal,
        "integridade": integridade,
    }


def listar_dados_abertos(orgao: Orgao, filtros: dict | None = None) -> list[dict]:
    """Retorna registros anonimizados da camada analítica para transparência ativa (RN-REL-03)."""
    filtros_norm = normalizar_filtros_relatorio(filtros)
    where_sql, params = _clausulas_where_manifestacoes(filtros_norm)
    sql = f"""
        SELECT
            fm.manifestacao_id AS registro_anonimo,
            fm.data_criacao,
            fm.ano_mes,
            fm.fluxo,
            fm.tipo,
            fm.rotulo_assunto AS assunto,
            fm.canal,
            fm.rotulo_unidade_atual AS unidade,
            fm.rotulo_bairro AS bairro,
            fm.status,
            fm.no_prazo,
            fm.dias_ate_resposta,
            fa.nota AS avaliacao_nota,
            fa.resolvido AS avaliacao_resolvido
        FROM analitico.fato_manifestacoes fm
        LEFT JOIN analitico.fato_avaliacoes fa ON fa.manifestacao_id = fm.manifestacao_id
        WHERE {where_sql}
        ORDER BY fm.data_criacao DESC, fm.manifestacao_id DESC
    """
    return executar_consulta_analitica(orgao.id, sql, params)


def gerar_dados_relatorio_anual(orgao: Orgao, ano: int) -> dict:
    """Consolida seções exigidas pelo art. 14 e art. 15 da Lei 13.460/2017 (RF-REL-04)."""
    ano_int = int(ano)
    dados = calcular_indicadores_painel(orgao, {"ano": ano_int})
    cfg = obter_configuracao_orgao(orgao)
    nome_orgao = cfg.nome_exibicao or orgao.nome

    resumo = dados["resumo"]
    integ = dados["integridade"]
    principais_assuntos = dados["por_assunto"][:5]
    principais_bairros = [b for b in dados["por_bairro"] if b["rotulo"] != "Não informado"][:5]

    recomendacoes = []
    if resumo["percentual_no_prazo"] < 90.0 and resumo["total"] > 0:
        recomendacoes.append(
            f"Reforçar acompanhamento de SLA junto às unidades: índice de cumprimento no prazo em "
            f"{resumo['percentual_no_prazo']}%."
        )
    if principais_assuntos:
        topo = principais_assuntos[0]
        recomendacoes.append(
            f"Priorizar plano de ação preventivo para o tema '{topo['rotulo']}', "
            f"responsável por {topo['total']} registros ({topo['percentual']}% do exercício)."
        )
    if integ["total_denuncias"] > 0:
        recomendacoes.append(
            f"Acompanhar as {integ['em_apuracao']} denúncia(s) em apuração e monitorar a "
            f"tempestividade das respostas de integridade."
        )
    if not recomendacoes:
        recomendacoes.append(
            "Manter a regularidade dos fluxos de atendimento e revisão contínua da Carta de Serviços."
        )

    secoes = [
        {
            "titulo": "1. Identificação institucional e síntese do exercício (Lei 13.460/2017, art. 15)",
            "paragrafos": [
                f"Órgão público: {nome_orgao} (CNPJ {orgao.cnpj})",
                f"Exercício analisado: 01/01/{ano_int} a 31/12/{ano_int}",
                (
                    f"Total recebido no período: {resumo['total']} manifestação(ões) "
                    f"({resumo['respondidas']} respondida(s), {resumo['encerradas']} encerrada(s) "
                    f"e {resumo['abertas']} em tramitação)."
                ),
            ],
            "cabecalhos": ["Indicador legal", "Valor apurado"],
            "linhas": [
                ["Total de manifestações recebidas", str(resumo["total"])],
                ["Respondidas conclusivamente", str(resumo["respondidas"])],
                ["Percentual dentro do prazo legal", f"{resumo['percentual_no_prazo']}%"],
                ["Tempo médio de resposta conclusiva", f"{resumo['tempo_medio_dias']} dia(s)"],
                ["Satisfação média do cidadão (1 a 5)", f"{resumo['satisfacao_media']}"],
                ["Resolutividade declarada na pesquisa", f"{resumo['resolutividade_pesquisa_pct']}%"],
            ],
        },
        {
            "titulo": "2. Motivos, tipos legais, canais de acesso e distribuição por unidades",
            "paragrafos": [
                "Distribuição das demandas recebidas segundo tipo legal, canal e unidade de tramitação."
            ],
            "cabecalhos": ["Classificação / Dimensão", "Quantidade", "Participação (%)"],
            "linhas": [
                *[
                    [f"Tipo · {i['rotulo']}", str(i["total"]), f"{i['percentual']}%"]
                    for i in dados["por_tipo"]
                ],
                *[
                    [f"Canal · {i['rotulo']}", str(i["total"]), f"{i['percentual']}%"]
                    for i in dados["por_canal"]
                ],
                *[
                    [f"Unidade · {i['rotulo']}", str(i["total"]), f"{i['percentual']}%"]
                    for i in dados["por_setor"]
                ],
            ],
        },
        {
            "titulo": "3. Pontos recorrentes e indicadores de integridade (art. 15, II)",
            "paragrafos": [
                (
                    "Assuntos e localidades com maior incidência no exercício, "
                    "além do acompanhamento de denúncias."
                ),
                (
                    f"Integridade: {integ['total_denuncias']} denúncia(s) registrada(s), sendo "
                    f"{integ['em_apuracao']} em apuração e {integ['concluidas']} concluída(s)."
                ),
            ],
            "cabecalhos": ["Tema / Localidade recorrente", "Volume", "Participação (%)"],
            "linhas": [
                *[
                    [f"Assunto · {i['rotulo']}", str(i["total"]), f"{i['percentual']}%"]
                    for i in principais_assuntos
                ],
                *[
                    [f"Bairro · {i['rotulo']}", str(i["total"]), f"{i['percentual']}%"]
                    for i in principais_bairros
                ],
            ],
        },
        {
            "titulo": "4. Providências adotadas e recomendações de melhoria (art. 14 e art. 15, III)",
            "paragrafos": recomendacoes,
            "cabecalhos": ["Recomendação / Medida", "Status"],
            "linhas": [[rec, "Encaminhada à gestão do órgão"] for rec in recomendacoes],
        },
    ]

    return {
        "orgao_nome": nome_orgao,
        "ano": ano_int,
        "dados": dados,
        "secoes": secoes,
        "recomendacoes": recomendacoes,
    }
