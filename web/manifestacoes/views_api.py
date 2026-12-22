import json
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from manifestacoes.portal_comum import carregar_orgao_ativo, resolver_endereco_opcional
from manifestacoes.protecao import (
    LimiteRequisicoesExcedido,
    validar_captcha,
    verificar_e_registrar_limite_ip,
)
from manifestacoes.servicos import (
    consultar_manifestacao_publica,
    enviar_complementacao,
    registrar_manifestacao,
)
from manifestacoes.servicos_anexos import gerar_url_upload_assinada
from manifestacoes.servicos_geo import geocodificar_reverso_local
from manifestacoes.servicos_solicitante import buscar_solicitantes_existentes
from nucleo.contexto import contexto_requisicao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import Assunto, Lotacao, Orgao


def _ler_json(request) -> dict:
    try:
        dados = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Corpo da requisição deve ser JSON válido.") from exc
    if not isinstance(dados, dict):
        raise ValidationError("Corpo JSON deve ser um objeto.")
    return dados


def _erro_json(exc: ValidationError, status: int = 400) -> JsonResponse:
    return JsonResponse({"erro": "; ".join(exc.messages)}, status=status)


def _resolver_orgao_usuario_autenticado(request) -> Orgao | None:
    if not request.user.is_authenticated:
        return None
    orgao_id = request.session.get("orgao_id") if hasattr(request, "session") else None
    if not orgao_id:
        orgao_param = request.GET.get("orgao_id", "").strip()
        orgao_id = int(orgao_param) if orgao_param.isdigit() else None
    lotacoes = Lotacao.todos_orgaos.select_related("orgao").filter(
        pessoa__user=request.user, fim__isnull=True
    )
    if orgao_id is not None:
        lotacao = lotacoes.filter(orgao_id=orgao_id).first()
    else:
        lotacao = lotacoes.first()
    return lotacao.orgao if lotacao is not None else None


@csrf_exempt
@require_POST
def api_public_registrar(request, slug: str):
    """Endpoint público JSON de registro de manifestação com proteção anti-abuso (RNF-POR-08)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            verificar_e_registrar_limite_ip(ip, escopo="registro_publico")
        except LimiteRequisicoesExcedido as exc:
            return _erro_json(exc, status=429)

        try:
            dados = _ler_json(request)
            validar_captcha(str(dados.get("captcha_token") or ""), ip=ip)

            assunto_id = dados.get("assunto")
            assunto = Assunto.objects.filter(orgao=orgao, id=assunto_id, ativo=True).first()
            if assunto is None:
                raise ValidationError("Assunto inválido ou não pertence ao órgão.")

            local_ocorrencia = resolver_endereco_opcional(
                dados.get("local_cep", ""), dados.get("local_logradouro", "")
            )
            lat = Decimal(str(dados["local_lat"])) if dados.get("local_lat") is not None else None
            lng = Decimal(str(dados["local_lng"])) if dados.get("local_lng") is not None else None
            precisao = dados.get("local_precisao_metros")
            regiao = None
            if local_ocorrencia is None and lat is not None and lng is not None:
                geo = geocodificar_reverso_local(orgao, lat, lng, precisao)
                if not geo["precisao_valida"]:
                    raise ValidationError(geo["mensagem"])
                local_ocorrencia = geo["endereco"]
                regiao = geo["regiao"]

            dados_sol = dados.get("solicitante")
            if isinstance(dados_sol, dict) and dados_sol.get("cep"):
                dados_sol = {
                    **dados_sol,
                    "endereco": resolver_endereco_opcional(
                        dados_sol.get("cep", ""), dados_sol.get("logradouro", "")
                    ),
                }

            resultado = registrar_manifestacao(
                orgao=orgao,
                fluxo=dados.get("fluxo"),
                tipo=dados.get("tipo", ""),
                assunto=assunto,
                identificacao=dados.get("identificacao", ""),
                descricao=dados.get("descricao", ""),
                canal=dados.get("canal", "web"),
                perfil_manifestante=dados.get("perfil_manifestante", "municipe"),
                dados_solicitante=dados_sol,
                local_ocorrencia=local_ocorrencia,
                local_complemento=dados.get("local_complemento", ""),
                local_referencia=dados.get("local_referencia", ""),
                local_lat=lat,
                local_lng=lng,
                local_precisao_metros=precisao,
                regiao=regiao,
                valores_campos=dados.get("valores_campos"),
            )
        except (InvalidOperation, ValueError, TypeError):
            return JsonResponse({"erro": "Parâmetros inválidos na requisição."}, status=400)
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        return JsonResponse(
            {
                "protocolo": resultado.protocolo,
                "codigo_acesso": resultado.codigo_acesso,
                "fluxo": resultado.manifestacao.fluxo,
                "status": resultado.manifestacao.status,
                "prazo_final": resultado.manifestacao.prazo_final.isoformat(),
            },
            status=201,
        )


@csrf_exempt
@require_POST
def api_public_consulta(request, slug: str):
    """Endpoint público JSON para consultar protocolo e trâmites visíveis ao cidadão (RF-POR-04)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            verificar_e_registrar_limite_ip(ip, escopo="consulta_publica", limite=60, janela_minutos=10)
        except LimiteRequisicoesExcedido as exc:
            return _erro_json(exc, status=429)

        try:
            dados = _ler_json(request)
            consulta = consultar_manifestacao_publica(
                orgao,
                dados.get("protocolo", ""),
                dados.get("codigo_acesso", ""),
            )
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        manif = consulta["manifestacao"]
        return JsonResponse(
            {
                "protocolo": manif.protocolo,
                "status": manif.status,
                "status_exibido": consulta["status_exibido"],
                "prazo_final": consulta["prazo_final"].isoformat(),
                "tramites": [
                    {
                        "evento": t.evento,
                        "texto": t.texto,
                        "criado_em": t.criado_em.isoformat(),
                    }
                    for t in consulta["tramites"]
                ],
            }
        )


@csrf_exempt
@require_POST
def api_public_complemento(request, slug: str, protocolo: str):
    """Endpoint público JSON para envio de complementação pelo cidadão (RF-POR-05)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            dados = _ler_json(request)
            manif = enviar_complementacao(
                orgao,
                protocolo,
                dados.get("codigo_acesso", ""),
                dados.get("texto", ""),
            )
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        return JsonResponse(
            {
                "protocolo": manif.protocolo,
                "status": manif.status,
                "prazo_final": manif.prazo_final.isoformat(),
            }
        )


@csrf_exempt
@require_POST
def api_public_recurso(request, slug: str, protocolo: str):
    """Endpoint público JSON para interposição de recurso LAI (1ª ou 2ª instância, RN-REC-01, 02)."""
    from manifestacoes.servicos_recursos import interpor_recurso_lai

    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            dados = _ler_json(request)
            recurso = interpor_recurso_lai(
                orgao,
                protocolo,
                dados.get("codigo_acesso", ""),
                dados.get("justificativa", ""),
            )
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        return JsonResponse(
            {
                "id": recurso.id,
                "protocolo": recurso.manifestacao.protocolo,
                "instancia": recurso.instancia,
                "situacao": recurso.situacao,
                "prazo_decisao": recurso.prazo_decisao.isoformat(),
            },
            status=201,
        )


@csrf_exempt
@require_POST
def api_public_upload_url(request, slug: str):
    """Emite URL assinada temporária para upload privado direto do cidadão (RF-POR-06)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            dados = _ler_json(request)
            assinado = gerar_url_upload_assinada(
                orgao=orgao,
                nome_arquivo=str(dados.get("nome_arquivo") or ""),
                mime_esperado=str(dados.get("mime_esperado") or ""),
                tamanho_bytes=int(dados.get("tamanho_bytes") or 0),
            )
        except (ValueError, TypeError):
            return JsonResponse({"erro": "Dados de arquivo inválidos."}, status=400)
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        return JsonResponse(assinado, status=201)


@csrf_exempt
@require_POST
def api_public_geo_reverso(request, slug: str):
    """Sugere endereço próximo a partir das coordenadas e valida precisão (RF-POR-16)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        try:
            dados = _ler_json(request)
            lat = Decimal(str(dados.get("lat")))
            lng = Decimal(str(dados.get("lng")))
            precisao = int(dados["precisao_metros"]) if dados.get("precisao_metros") is not None else None
            geo = geocodificar_reverso_local(orgao, lat, lng, precisao)
        except (InvalidOperation, ValueError, TypeError):
            return JsonResponse({"erro": "Coordenadas inválidas."}, status=400)
        except ValidationError as exc:
            return _erro_json(exc, status=400)

        endereco = geo["endereco"]
        return JsonResponse(
            {
                "precisao_valida": geo["precisao_valida"],
                "exige_ajuste_mapa": geo["exige_ajuste_mapa"],
                "mensagem": geo["mensagem"],
                "confirmacao": geo["confirmacao"],
                "cep": endereco.cep if endereco is not None else "",
                "logradouro": endereco.logradouro if endereco is not None else "",
                "distancia_metros": geo["distancia_metros"],
            }
        )


@require_GET
def api_buscar_solicitantes(request):
    """Autocompleta solicitantes recorrentes para registro interno autenticado (RF-POR-12)."""
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "Autenticação obrigatória."}, status=401)

    orgao = _resolver_orgao_usuario_autenticado(request)
    if orgao is None:
        return JsonResponse({"erro": "Usuário sem lotação ativa em órgão."}, status=403)

    termo = request.GET.get("q", "").strip()
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        resultados = buscar_solicitantes_existentes(orgao, termo)
    return JsonResponse({"resultados": resultados})
