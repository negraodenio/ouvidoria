from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from manifestacoes.servicos_fluxo import resolver_contexto_ator
from nucleo.models import Orgao
from nucleo.permissoes import pode_executar
from nucleo.servicos_configuracao import obter_configuracao_orgao
from relatorios.exportadores import (
    exportar_auditoria_csv,
    exportar_base_completa_zip,
    exportar_csv,
    exportar_docx,
    exportar_pdf,
    exportar_xlsx,
)
from relatorios.forms import FormularioFiltroRelatorio, FormularioPainelSalvo
from relatorios.models import PainelSalvo
from relatorios.servicos_analiticos import (
    atualizar_camada_analitica,
    calcular_indicadores_painel,
    gerar_dados_relatorio_anual,
    listar_dados_abertos,
    normalizar_filtros_relatorio,
)
from relatorios.servicos_paineis import (
    excluir_painel_salvo,
    listar_paineis_salvos,
    salvar_painel_salvo,
)


def _montar_query_filtros(filtros: dict) -> str:
    pares = {}
    if filtros.get("ano"):
        pares["ano"] = str(filtros["ano"])
    elif filtros.get("data_inicio") and filtros.get("data_fim"):
        pares["data_inicio"] = filtros["data_inicio"].isoformat()
        pares["data_fim"] = filtros["data_fim"].isoformat()
    for chave in ("fluxo", "tipo", "canal", "bairro"):
        if filtros.get(chave):
            pares[chave] = str(filtros[chave])
    for chave in ("assunto_id", "unidade_id"):
        if filtros.get(chave):
            pares[chave] = str(filtros[chave])
    return urlencode(pares)


def _secoes_indicadores(orgao: Orgao, dados: dict) -> tuple[str, str, list[dict]]:
    cfg = obter_configuracao_orgao(orgao)
    nome_orgao = cfg.nome_exibicao or orgao.nome
    resumo = dados["resumo"]
    integ = dados["integridade"]
    filtros = dados["filtros"]
    periodo_txt = ""
    if filtros.get("data_inicio") and filtros.get("data_fim"):
        periodo_txt = f"Período: {filtros['data_inicio']:%d/%m/%Y} a {filtros['data_fim']:%d/%m/%Y}"

    titulo = f"Relatório Gerencial de Ouvidoria — {nome_orgao}"
    subtitulo = periodo_txt or "Camada analítica oficial"
    secoes = [
        {
            "titulo": "Resumo Executivo de Indicadores",
            "paragrafos": [
                f"Total de manifestações no recorte: {resumo['total']}.",
                f"Cumprimento de prazo: {resumo['percentual_no_prazo']}% · Tempo médio: "
                f"{resumo['tempo_medio_dias']} dia(s).",
                f"Satisfação média: {resumo['satisfacao_media']} ({resumo['avaliacoes_total']} avaliações).",
            ],
            "cabecalhos": ["Indicador", "Valor"],
            "linhas": [
                ["Total de manifestações", resumo["total"]],
                ["Respondidas", resumo["respondidas"]],
                ["Encerradas", resumo["encerradas"]],
                ["Em aberto", resumo["abertas"]],
                ["Dentro do prazo", f"{resumo['no_prazo_total']} ({resumo['percentual_no_prazo']}%)"],
                ["Tempo médio de resposta (dias)", resumo["tempo_medio_dias"]],
                ["Satisfação média (1 a 5)", resumo["satisfacao_media"]],
                ["Resolutividade na pesquisa (%)", f"{resumo['resolutividade_pesquisa_pct']}%"],
            ],
        },
        {
            "titulo": "Volume por Tipo e Canal",
            "cabecalhos": ["Dimensão", "Categoria", "Total", "Participação (%)"],
            "linhas": [
                *[["Tipo", i["rotulo"], i["total"], f"{i['percentual']}%"] for i in dados["por_tipo"]],
                *[["Canal", i["rotulo"], i["total"], f"{i['percentual']}%"] for i in dados["por_canal"]],
            ],
        },
        {
            "titulo": "Assuntos, Unidades e Bairros",
            "cabecalhos": ["Dimensão", "Item", "Total", "Participação (%)"],
            "linhas": [
                *[["Assunto", i["rotulo"], i["total"], f"{i['percentual']}%"] for i in dados["por_assunto"]],
                *[["Unidade", i["rotulo"], i["total"], f"{i['percentual']}%"] for i in dados["por_setor"]],
                *[["Bairro", i["rotulo"], i["total"], f"{i['percentual']}%"] for i in dados["por_bairro"]],
            ],
        },
        {
            "titulo": "Indicadores de Integridade (Denúncias)",
            "cabecalhos": ["Métrica", "Valor"],
            "linhas": [
                ["Total de denúncias", integ["total_denuncias"]],
                ["Em apuração", integ["em_apuracao"]],
                ["Concluídas", integ["concluidas"]],
                ["Dentro do prazo (%)", f"{integ['no_prazo_pct']}%"],
                ["Tempo médio de apuração (dias)", integ["tempo_medio_dias"]],
            ],
        },
    ]
    return titulo, subtitulo, secoes


def _abas_indicadores_xlsx(dados: dict) -> list[tuple[str, list[str], list[list]]]:
    resumo = dados["resumo"]
    integ = dados["integridade"]
    return [
        (
            "Resumo",
            ["Indicador", "Valor"],
            [
                ["Total de manifestações", resumo["total"]],
                ["Respondidas", resumo["respondidas"]],
                ["Encerradas", resumo["encerradas"]],
                ["Em aberto", resumo["abertas"]],
                ["No prazo (qtd)", resumo["no_prazo_total"]],
                ["No prazo (%)", resumo["percentual_no_prazo"]],
                ["Tempo médio (dias)", resumo["tempo_medio_dias"]],
                ["Satisfação média", resumo["satisfacao_media"]],
                ["Resolutividade pesquisa (%)", resumo["resolutividade_pesquisa_pct"]],
            ],
        ),
        (
            "Por Tipo",
            ["Tipo", "Total", "No prazo", "Participação (%)"],
            [[i["rotulo"], i["total"], i["no_prazo"], i["percentual"]] for i in dados["por_tipo"]],
        ),
        (
            "Por Assunto",
            ["Assunto", "Total", "No prazo", "Participação (%)"],
            [[i["rotulo"], i["total"], i["no_prazo"], i["percentual"]] for i in dados["por_assunto"]],
        ),
        (
            "Por Setor",
            ["Unidade", "Total", "No prazo", "Participação (%)"],
            [[i["rotulo"], i["total"], i["no_prazo"], i["percentual"]] for i in dados["por_setor"]],
        ),
        (
            "Por Canal",
            ["Canal", "Total", "No prazo", "Participação (%)"],
            [[i["rotulo"], i["total"], i["no_prazo"], i["percentual"]] for i in dados["por_canal"]],
        ),
        (
            "Por Bairro",
            ["Bairro", "Total", "No prazo", "Participação (%)"],
            [[i["rotulo"], i["total"], i["no_prazo"], i["percentual"]] for i in dados["por_bairro"]],
        ),
        (
            "Integridade",
            ["Indicador", "Valor"],
            [
                ["Total denúncias", integ["total_denuncias"]],
                ["Em apuração", integ["em_apuracao"]],
                ["Concluídas", integ["concluidas"]],
                ["No prazo (%)", integ["no_prazo_pct"]],
                ["Tempo médio (dias)", integ["tempo_medio_dias"]],
            ],
        ),
    ]


def _resposta_arquivo(conteudo: bytes, nome: str, content_type: str) -> HttpResponse:
    resp = HttpResponse(conteudo, content_type=content_type)
    resp["Content-Disposition"] = f'attachment; filename="{nome}"'
    return resp


@require_http_methods(["GET", "POST"])
def painel_relatorios(request):
    """Painel gerencial de indicadores, filtros salvos e exportações (RF-REL-01..04, RNF-REL-06)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    if not any(pode_executar(p, "visualizar_relatorios") for p in papeis):
        raise PermissionDenied("Seu perfil não possui acesso aos relatórios gerenciais.")

    pode_exportar = any(pode_executar(p, "exportar_relatorios") for p in papeis)
    pode_auditoria = any(pode_executar(p, "visualizar_auditoria") for p in papeis)
    sucesso = ""
    erro = ""

    form_painel = FormularioPainelSalvo(orgao=orgao)
    if request.method == "POST":
        acao = str(request.POST.get("acao") or "salvar_painel").strip()
        if acao == "atualizar_analitico":
            atualizar_camada_analitica()
            sucesso = "Camada analítica atualizada com os registros mais recentes."
        elif acao == "excluir_painel":
            try:
                excluir_painel_salvo(orgao, int(request.POST.get("painel_id") or 0))
                sucesso = "Painel salvo removido."
            except (ValueError, ValidationError) as exc:
                erro = str(exc)
        else:
            form_painel = FormularioPainelSalvo(request.POST, orgao=orgao)
            if form_painel.is_valid():
                try:
                    salvar_painel_salvo(orgao, ctx_ator["pessoa"], form_painel.cleaned_data)
                    sucesso = f"Painel '{form_painel.cleaned_data['nome']}' salvo com sucesso."
                    form_painel = FormularioPainelSalvo(orgao=orgao)
                except ValidationError as exc:
                    erro = "; ".join(exc.messages)
            else:
                erro = "Revise os campos do painel salvo antes de gravar."

    dados_filtro = dict(request.GET.items())
    painel_id = request.GET.get("painel_id")
    if painel_id and str(painel_id).isdigit():
        salvo = PainelSalvo.todos_orgaos.filter(orgao=orgao, id=int(painel_id)).first()
        if salvo is not None:
            dados_filtro = {
                "fluxo": salvo.fluxo,
                "tipo": salvo.tipo,
                "canal": salvo.canal,
                "assunto_id": str(salvo.assunto_id or ""),
                "unidade_id": str(salvo.unidade_id or ""),
                "bairro": salvo.bairro_filtro,
                "periodo_dias": str(salvo.periodo_dias),
                "data_inicio": salvo.data_inicio.isoformat() if salvo.data_inicio else "",
                "data_fim": salvo.data_fim.isoformat() if salvo.data_fim else "",
            }

    filtros = normalizar_filtros_relatorio(dados_filtro)
    form_filtro = FormularioFiltroRelatorio(initial=dados_filtro, orgao=orgao)
    dados = calcular_indicadores_painel(orgao, filtros)
    paineis_salvos = listar_paineis_salvos(orgao)
    query_filtros = _montar_query_filtros(filtros)
    ano_atual = filtros.get("ano") or timezone.localdate().year

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="relatorios")
    return render(
        request,
        "relatorios/painel_relatorios.html",
        {
            **ctx_painel,
            "form_filtro": form_filtro,
            "form_painel": form_painel,
            "dados": dados,
            "resumo": dados["resumo"],
            "integridade": dados["integridade"],
            "paineis_salvos": paineis_salvos,
            "query_filtros": query_filtros,
            "ano_atual": ano_atual,
            "pode_exportar": pode_exportar,
            "pode_auditoria": pode_auditoria,
            "sucesso": sucesso,
            "erro": erro,
        },
    )


@require_GET
def api_relatorios(request, tipo: str):
    """API agregada e exportação multiformato sobre a camada analítica (RF-REL-02..04, RNF-REL-06)."""
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "Autenticação obrigatória."}, status=401)
    orgao_id = request.session.get("orgao_id")
    if not orgao_id:
        return JsonResponse({"erro": "Nenhum órgão vinculado à sessão."}, status=403)
    orgao = Orgao.todos_orgaos.filter(id=orgao_id, ativo=True).first()
    if orgao is None:
        return JsonResponse({"erro": "Órgão inválido."}, status=403)

    try:
        _pessoa, papeis, _papel = resolver_contexto_ator(orgao, request.user)
    except PermissionDenied as exc:
        return JsonResponse({"erro": str(exc)}, status=403)

    if not any(pode_executar(p, "visualizar_relatorios") for p in papeis):
        return JsonResponse({"erro": "Sem permissão para consultar relatórios."}, status=403)

    formato = str(request.GET.get("formato") or "json").strip().lower()
    if formato != "json" and not any(pode_executar(p, "exportar_relatorios") for p in papeis):
        return JsonResponse({"erro": "Sem permissão para exportar relatórios."}, status=403)

    filtros = normalizar_filtros_relatorio(dict(request.GET.items()))

    if tipo in ("auditoria", "base-completa"):
        if not any(pode_executar(p, "visualizar_auditoria") for p in papeis):
            return JsonResponse(
                {"erro": "Somente administrador do órgão pode exportar este recurso."}, status=403
            )
        if tipo == "auditoria":
            conteudo = exportar_auditoria_csv(orgao, filtros.get("data_inicio"), filtros.get("data_fim"))
            return _resposta_arquivo(conteudo, f"auditoria-{orgao.slug}.csv", "text/csv; charset=utf-8")
        conteudo_zip = exportar_base_completa_zip(orgao)
        return _resposta_arquivo(conteudo_zip, f"base-completa-{orgao.slug}.zip", "application/zip")

    if tipo == "dados-abertos":
        linhas_dict = listar_dados_abertos(orgao, filtros)
        if formato == "json":
            return JsonResponse({"orgao": orgao.slug, "registros": linhas_dict})
        cab = [
            "Registro",
            "Data criação",
            "Competência",
            "Fluxo",
            "Tipo",
            "Assunto",
            "Canal",
            "Unidade",
            "Bairro",
            "Status",
            "No prazo",
            "Dias resposta",
            "Nota avaliação",
            "Resolvido",
        ]
        linhas = [
            [
                r["registro_anonimo"],
                r["data_criacao"].isoformat() if r["data_criacao"] else "",
                r["ano_mes"],
                r["fluxo"],
                r["tipo"],
                r["assunto"],
                r["canal"],
                r["unidade"],
                r["bairro"],
                r["status"],
                "Sim" if r["no_prazo"] else "Não",
                r["dias_ate_resposta"] if r["dias_ate_resposta"] is not None else "",
                r["avaliacao_nota"] if r["avaliacao_nota"] is not None else "",
                ("Sim" if r["avaliacao_resolvido"] else "Não")
                if r["avaliacao_resolvido"] is not None
                else "",
            ]
            for r in linhas_dict
        ]
        if formato == "csv":
            return _resposta_arquivo(
                exportar_csv(cab, linhas), f"dados-abertos-{orgao.slug}.csv", "text/csv; charset=utf-8"
            )
        if formato == "xlsx":
            return _resposta_arquivo(
                exportar_xlsx([("Dados Abertos", cab, linhas)]),
                f"dados-abertos-{orgao.slug}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        secao = [
            {"titulo": "Dados abertos anonimizados (sem dados pessoais)", "cabecalhos": cab, "linhas": linhas}
        ]
        if formato == "docx":
            return _resposta_arquivo(
                exportar_docx(f"Dados Abertos — {orgao.nome}", "Registros sem dado pessoal", secao),
                f"dados-abertos-{orgao.slug}.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        if formato == "pdf":
            return _resposta_arquivo(
                exportar_pdf(f"Dados Abertos — {orgao.nome}", "Registros sem dado pessoal", secao),
                f"dados-abertos-{orgao.slug}.pdf",
                "application/pdf",
            )
        return JsonResponse({"erro": f"Formato não suportado: {formato!r}."}, status=400)

    if tipo == "anual":
        ano = filtros.get("ano") or timezone.localdate().year
        anual = gerar_dados_relatorio_anual(orgao, ano)
        if formato == "json":
            return JsonResponse(
                {
                    "orgao": orgao.slug,
                    "ano": ano,
                    "secoes": anual["secoes"],
                    "resumo": anual["dados"]["resumo"],
                }
            )
        titulo = f"Relatório Anual de Gestão da Ouvidoria — Exercício {ano}"
        subtitulo = f"{anual['orgao_nome']} · Lei Federal nº 13.460/2017 (arts. 14 e 15)"
        if formato == "pdf":
            return _resposta_arquivo(
                exportar_pdf(titulo, subtitulo, anual["secoes"]),
                f"relatorio-anual-{orgao.slug}-{ano}.pdf",
                "application/pdf",
            )
        if formato == "docx":
            return _resposta_arquivo(
                exportar_docx(titulo, subtitulo, anual["secoes"]),
                f"relatorio-anual-{orgao.slug}-{ano}.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        if formato == "xlsx":
            return _resposta_arquivo(
                exportar_xlsx(_abas_indicadores_xlsx(anual["dados"])),
                f"relatorio-anual-{orgao.slug}-{ano}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        if formato == "csv":
            linhas_csv = []
            for s in anual["secoes"]:
                linhas_csv.extend([[s["titulo"], *linha] for linha in s["linhas"]])
            return _resposta_arquivo(
                exportar_csv(["Seção", "Item", "Valor", "Detalhe"], linhas_csv),
                f"relatorio-anual-{orgao.slug}-{ano}.csv",
                "text/csv; charset=utf-8",
            )
        return JsonResponse({"erro": f"Formato não suportado: {formato!r}."}, status=400)

    if tipo in ("indicadores", "integridade"):
        dados = calcular_indicadores_painel(orgao, filtros)
        if formato == "json":
            payload = dados["integridade"] if tipo == "integridade" else dados
            return JsonResponse(payload)
        titulo, subtitulo, secoes = _secoes_indicadores(orgao, dados)
        if formato == "csv":
            linhas_csv = []
            for s in secoes:
                linhas_csv.extend([[s["titulo"], *linha] for linha in s["linhas"]])
            return _resposta_arquivo(
                exportar_csv(["Seção", "Indicador", "Valor", "Extra 1", "Extra 2"], linhas_csv),
                f"relatorio-{tipo}-{orgao.slug}.csv",
                "text/csv; charset=utf-8",
            )
        if formato == "xlsx":
            return _resposta_arquivo(
                exportar_xlsx(_abas_indicadores_xlsx(dados)),
                f"relatorio-{tipo}-{orgao.slug}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        if formato == "docx":
            return _resposta_arquivo(
                exportar_docx(titulo, subtitulo, secoes),
                f"relatorio-{tipo}-{orgao.slug}.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        if formato == "pdf":
            return _resposta_arquivo(
                exportar_pdf(titulo, subtitulo, secoes),
                f"relatorio-{tipo}-{orgao.slug}.pdf",
                "application/pdf",
            )
        return JsonResponse({"erro": f"Formato não suportado: {formato!r}."}, status=400)

    return JsonResponse({"erro": f"Tipo de relatório desconhecido: {tipo!r}."}, status=404)
