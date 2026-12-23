import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from automacao.servicos import executar_acao_em_lote
from geointeligencia.models import (
    AlertaCriseTerritorial,
    BoletimExecutivo,
    RotaRegional,
    SituacaoAlertaCrise,
)
from geointeligencia.servicos import (
    apoiar_manifestacao_proxima,
    buscar_chamados_proximos,
    calcular_termometro_roi,
    gerar_boletim_executivo_semanal,
    gerar_mapa_territorial_painel,
    gerar_mapa_transparencia_publica,
    listar_evidencias_publicas_antes_depois,
    triar_relato_multimodal,
)
from manifestacoes.models import Manifestacao
from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from manifestacoes.portal_comum import carregar_orgao_ativo, construir_contexto_portal
from manifestacoes.protecao import (
    LimiteRequisicoesExcedido,
    validar_captcha,
    verificar_e_registrar_limite_ip,
)
from nucleo.contexto import contexto_orgao, contexto_requisicao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import Assunto, Regiao, Unidade
from nucleo.permissoes import pode_executar

LIMITE_BODY_APOIO_BYTES = 16 * 1024
LIMITE_AUDIO_TRIAGEM_BYTES = 10 * 1024 * 1024


def _parse_decimal(valor):
    txt = str(valor or "").strip()
    if not txt:
        return None
    try:
        return Decimal(txt)
    except InvalidOperation:
        return None


@require_http_methods(["GET", "POST"])
def painel_geo_inteligencia(request):
    """Painel de geo-inteligência, clusters, crises, rotas regionais, ROI e boletim semanal."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    pessoa = ctx_ator["pessoa"]
    if not any(
        pode_executar(p, "visualizar_relatorios") or pode_executar(p, "responder_cidadao") for p in papeis
    ):
        raise PermissionDenied("Seu perfil não possui acesso ao painel de geo-inteligência.")

    sucesso = ""
    erro = ""
    if request.method == "POST":
        acao = str(request.POST.get("acao") or "").strip()
        try:
            if acao == "gerar_boletim":
                boletim = gerar_boletim_executivo_semanal(orgao)
                sucesso = f"Boletim gerado: {boletim.titulo}."
            elif acao == "reconhecer_crise":
                alerta_id = int(request.POST.get("alerta_id") or 0)
                alerta = AlertaCriseTerritorial.todos_orgaos.filter(orgao=orgao, id=alerta_id).first()
                if alerta is None:
                    raise ValidationError("Alerta de crise não encontrado.")
                alerta.situacao = SituacaoAlertaCrise.RECONHECIDO
                alerta.reconhecido_por = pessoa
                alerta.reconhecido_em = timezone.now()
                alerta.save(update_fields=["situacao", "reconhecido_por", "reconhecido_em", "atualizado_em"])
                sucesso = f"Alerta '{alerta.titulo}' reconhecido pela equipe."
            elif acao == "despachar_cluster":
                ids_raw = str(request.POST.get("manifestacao_ids") or "").strip()
                ids = [int(x) for x in ids_raw.split(",") if x.strip().isdigit()]
                unidade_id = int(request.POST.get("unidade_id") or 0)
                unidade = Unidade.todos_orgaos.filter(orgao=orgao, id=unidade_id, ativo=True).first()
                if unidade is None:
                    raise ValidationError("Selecione uma unidade válida para despacho do cluster.")
                res = executar_acao_em_lote(
                    orgao=orgao,
                    manifestacoes_ids=ids,
                    acao="encaminhar",
                    usuario=request.user,
                    pessoa=pessoa,
                    unidade_destino=unidade,
                    despacho="Despacho territorial em lote a partir do cluster de geo-inteligência.",
                )
                sucesso = f"{res['processadas']} demanda(s) do cluster encaminhada(s) para {unidade.nome}."
            elif acao == "criar_rota":
                regiao = Regiao.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("regiao_id") or 0)
                ).first()
                unidade = Unidade.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("unidade_id") or 0), ativo=True
                ).first()
                assunto_raw = str(request.POST.get("assunto_id") or "").strip()
                assunto = (
                    Assunto.todos_orgaos.filter(orgao=orgao, id=int(assunto_raw)).first()
                    if assunto_raw
                    else None
                )
                if regiao is None or unidade is None:
                    raise ValidationError("Selecione região e unidade válidas.")
                RotaRegional.todos_orgaos.update_or_create(
                    orgao=orgao,
                    regiao=regiao,
                    assunto=assunto,
                    defaults={"unidade": unidade, "ativa": True},
                )
                sucesso = f"Rota regional salva para {regiao.nome} → {unidade.nome}."
            else:
                raise ValidationError("Ação inválida.")
        except (ValueError, ValidationError) as exc:
            erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    with contexto_orgao(orgao.id):
        mapa = gerar_mapa_territorial_painel(orgao)
        roi = calcular_termometro_roi(orgao)
        alertas = list(
            AlertaCriseTerritorial.objects.select_related("regiao", "assunto").order_by("-criado_em")[:20]
        )
        boletins = list(BoletimExecutivo.objects.order_by("-criado_em")[:5])
        rotas = list(RotaRegional.objects.select_related("regiao", "assunto", "unidade").order_by("id"))
        regioes = list(Regiao.objects.order_by("nome"))
        assuntos = list(Assunto.objects.filter(ativo=True).order_by("nome"))
        unidades = list(Unidade.objects.filter(ativo=True).order_by("nome"))

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="geo")
    return render(
        request,
        "geointeligencia/painel_geo.html",
        {
            **ctx_painel,
            "mapa": mapa,
            "mapa_json": mapa,
            "roi": roi,
            "alertas": alertas,
            "boletins": boletins,
            "rotas": rotas,
            "regioes": regioes,
            "assuntos": assuntos,
            "unidades": unidades,
            "sucesso": sucesso,
            "erro": erro,
        },
    )


@require_GET
def portal_mapa_transparencia(request, slug: str):
    """Mapa público anonimizado e vitrine antes/depois sem denúncias (RF-GEO-02, RF-GEO-08)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="mapa")
        mapa = gerar_mapa_transparencia_publica(orgao)
        evidencias = listar_evidencias_publicas_antes_depois(orgao)
        return render(
            request,
            "geointeligencia/portal_mapa.html",
            {
                **contexto_portal,
                "mapa": mapa,
                "evidencias": evidencias,
            },
        )


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_public_chamados_proximos(request, slug: str):
    """Consulta chamados próximos (GET) ou registra apoio em 1 clique (POST) (RF-GEO-01)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        if request.method == "GET":
            lat = _parse_decimal(request.GET.get("lat"))
            lng = _parse_decimal(request.GET.get("lng"))
            assunto_raw = str(request.GET.get("assunto_id") or "").strip()
            assunto_id = int(assunto_raw) if assunto_raw.isdigit() else None
            chamados = buscar_chamados_proximos(orgao, lat, lng, assunto_id=assunto_id)
            return JsonResponse({"chamados": chamados})

        try:
            verificar_e_registrar_limite_ip(ip, escopo="apoio_geografico")
        except LimiteRequisicoesExcedido as exc:
            return JsonResponse({"erro": str(exc)}, status=429)

        corpo = request.body or b""
        if len(corpo) > LIMITE_BODY_APOIO_BYTES:
            return JsonResponse({"erro": "Payload excede o limite permitido."}, status=400)

        try:
            dados = json.loads((corpo or b"{}").decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            dados = {}
        try:
            validar_captcha(str(dados.get("captcha_token") or ""), ip=ip)
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        manif_id = int(dados.get("manifestacao_id") or 0)
        manif = Manifestacao.todos_orgaos.filter(orgao=orgao, id=manif_id).first()
        if manif is None:
            return JsonResponse({"erro": "Manifestação não encontrada."}, status=404)
        try:
            res = apoiar_manifestacao_proxima(
                orgao,
                manif,
                email_contato=dados.get("email_contato", ""),
                telefone_contato=dados.get("telefone_contato", ""),
                local_lat=_parse_decimal(dados.get("lat")),
                local_lng=_parse_decimal(dados.get("lng")),
                observacao=dados.get("observacao", ""),
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        return JsonResponse(res, status=201)


@csrf_exempt
@require_POST
def api_public_triagem_multimodal(request, slug: str):
    """Triagem assistida texto/áudio/GPS com mascaramento prévio (RF-GEO-05)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            verificar_e_registrar_limite_ip(ip, escopo="triagem_multimodal")
        except LimiteRequisicoesExcedido as exc:
            return JsonResponse({"erro": str(exc)}, status=429)
        texto = request.POST.get("texto", "")
        lat = _parse_decimal(request.POST.get("lat"))
        lng = _parse_decimal(request.POST.get("lng"))
        captcha_token = request.POST.get("captcha_token", "")
        audio = request.FILES.get("audio")
        if audio is not None and audio.size > LIMITE_AUDIO_TRIAGEM_BYTES:
            return JsonResponse({"erro": "Arquivo de áudio excede o limite de 10 MB."}, status=400)
        if not texto and request.body and request.content_type == "application/json":
            try:
                dados = json.loads(request.body.decode("utf-8"))
                texto = dados.get("texto", "")
                lat = _parse_decimal(dados.get("lat"))
                lng = _parse_decimal(dados.get("lng"))
                captcha_token = dados.get("captcha_token", captcha_token)
            except (UnicodeDecodeError, json.JSONDecodeError):
                pass
        try:
            validar_captcha(str(captcha_token or ""), ip=ip)
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        res = triar_relato_multimodal(
            orgao,
            texto=texto,
            nome_audio=audio.name if audio else "",
            conteudo_audio=audio.read() if audio else b"",
            local_lat=lat,
            local_lng=lng,
        )
        return JsonResponse(res)
