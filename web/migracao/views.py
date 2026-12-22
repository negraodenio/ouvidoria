import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_http_methods

from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from migracao.forms import FormularioExportarTitular, FormularioImportarCsv
from migracao.models import LinhaImportacaoRecusada, LoteImportacao, ProtocoloDevolucaoExclusao
from migracao.servicos_encerramento import (
    confirmar_exportacao_orgao,
    executar_exclusao_comprovada_orgao,
)
from migracao.servicos_importacao import (
    exportar_relatorio_recusadas_csv,
    importar_manifestacoes_csv,
)
from migracao.servicos_lgpd import anonimizar_dados_retencao, exportar_dados_titular
from nucleo.contexto import contexto_orgao
from nucleo.permissoes import pode_executar


def _exigir_admin_orgao(ctx_ator: dict) -> None:
    if not any(pode_executar(p, "visualizar_auditoria") for p in ctx_ator["papeis"]):
        raise PermissionDenied("Somente o administrador do órgão acessa migração, LGPD e encerramento.")


@require_http_methods(["GET", "POST"])
def painel_migracao(request):
    """Painel de importação CSV, LGPD (titular/retenção) e encerramento contratual (E9)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir
    _exigir_admin_orgao(ctx_ator)

    orgao = ctx_ator["orgao"]
    pessoa = ctx_ator["pessoa"]
    form_csv = FormularioImportarCsv()
    form_titular = FormularioExportarTitular()
    sucesso = ""
    erro = ""
    lote_recente = None

    if request.method == "POST":
        acao = str(request.POST.get("acao") or "importar_csv").strip()
        if acao == "importar_csv":
            form_csv = FormularioImportarCsv(request.POST, request.FILES)
            if form_csv.is_valid():
                arquivo = form_csv.cleaned_data["arquivo_csv"]
                lote_recente = importar_manifestacoes_csv(orgao, pessoa, arquivo.read(), arquivo.name)
                sucesso = (
                    f"Lote '{lote_recente.arquivo_nome}' processado: "
                    f"{lote_recente.importadas} importada(s), {lote_recente.recusadas} recusada(s)."
                )
                form_csv = FormularioImportarCsv()
            else:
                erro = "Selecione um arquivo CSV válido para importação."
        elif acao == "exportar_titular":
            form_titular = FormularioExportarTitular(request.POST)
            if form_titular.is_valid():
                try:
                    pacote = exportar_dados_titular(orgao, form_titular.cleaned_data["identificador"])
                    resp = HttpResponse(
                        json.dumps(pacote, ensure_ascii=False, indent=2).encode("utf-8"),
                        content_type="application/json; charset=utf-8",
                    )
                    resp["Content-Disposition"] = f'attachment; filename="dados-titular-{orgao.slug}.json"'
                    return resp
                except ValidationError as exc:
                    erro = "; ".join(exc.messages)
            else:
                erro = "Informe um CPF ou e-mail válido."
        elif acao == "anonimizar_retencao":
            res = anonimizar_dados_retencao(orgao=orgao)
            sucesso = (
                f"Rotina de retenção concluída: {res['solicitantes_anonimizados']} "
                "titular(es) anonimizado(s) preservando indicadores."
            )
        elif acao == "confirmar_exportacao":
            protocolo, zip_bytes = confirmar_exportacao_orgao(orgao, pessoa)
            resp = HttpResponse(zip_bytes, content_type="application/zip")
            resp["Content-Disposition"] = f'attachment; filename="devolucao-{orgao.slug}-p{protocolo.id}.zip"'
            return resp
        elif acao == "executar_exclusao":
            try:
                protocolo_id = int(request.POST.get("protocolo_id") or 0)
                protocolo, pdf_bytes = executar_exclusao_comprovada_orgao(orgao, pessoa, protocolo_id)
                resp = HttpResponse(pdf_bytes, content_type="application/pdf")
                resp["Content-Disposition"] = (
                    f'attachment; filename="termo-exclusao-{orgao.slug}-p{protocolo.id}.pdf"'
                )
                return resp
            except (ValueError, ValidationError) as exc:
                erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    with contexto_orgao(orgao.id):
        lotes = list(LoteImportacao.objects.order_by("-criado_em", "-id")[:10])
        if lote_recente is None and lotes:
            lote_recente = lotes[0]
        recusadas = (
            list(LinhaImportacaoRecusada.objects.filter(lote=lote_recente).order_by("numero_linha"))
            if lote_recente is not None
            else []
        )
        protocolos = list(
            ProtocoloDevolucaoExclusao.objects.order_by("-exportacao_confirmada_em", "-id")[:10]
        )

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="migracao")
    return render(
        request,
        "migracao/painel_migracao.html",
        {
            **ctx_painel,
            "form_csv": form_csv,
            "form_titular": form_titular,
            "sucesso": sucesso,
            "erro": erro,
            "lotes": lotes,
            "lote_recente": lote_recente,
            "recusadas": recusadas,
            "protocolos": protocolos,
        },
    )


@require_GET
def baixar_recusadas_lote(request, lote_id: int):
    """Baixa o relatório CSV com as linhas recusadas e os motivos do lote (RF-MIG-01)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir
    _exigir_admin_orgao(ctx_ator)

    lote = get_object_or_404(LoteImportacao.todos_orgaos, id=lote_id, orgao=ctx_ator["orgao"])
    csv_bytes = exportar_relatorio_recusadas_csv(lote)
    resp = HttpResponse(csv_bytes, content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="recusadas-lote-{lote.id}.csv"'
    return resp
