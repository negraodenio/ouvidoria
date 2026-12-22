import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from manifestacoes.models import Encaminhamento, Manifestacao, MensagemInterna, Tramite
from manifestacoes.painel_comum import exigir_contexto_painel
from manifestacoes.servicos_atendimento import (
    enviar_mensagem_interna,
    filtrar_fila_manifestacoes,
    marcar_mensagem_lida,
    obter_dados_solicitante_painel,
    registrar_atendimento_interno,
    registrar_ciencia,
    revelar_dados_solicitante,
)
from manifestacoes.servicos_fluxo import (
    calcular_semaforo_prazo,
    executar_acao,
    obter_situacao_manifestacao,
)
from manifestacoes.servicos_tramitacao import listar_vinculos, vincular_manifestacoes
from nucleo.contexto import contexto_requisicao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import Assunto, Pessoa, Unidade


def _ler_json(request) -> dict:
    try:
        dados = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("Corpo da requisição deve ser JSON válido.") from exc
    if not isinstance(dados, dict):
        raise ValidationError("Corpo JSON deve ser um objeto.")
    return dados


def _exigir_api_ator(request):
    if not request.user.is_authenticated:
        return None, JsonResponse({"erro": "Autenticação obrigatória."}, status=401)
    try:
        ctx_ator, redir = exigir_contexto_painel(request)
    except PermissionDenied as exc:
        return None, JsonResponse({"erro": str(exc)}, status=403)
    if redir is not None:
        return None, JsonResponse({"erro": "Autenticação ou TOTP pendente."}, status=401)
    return ctx_ator, None


@require_http_methods(["GET", "POST"])
def api_manifestacoes_lista_ou_cria(request):
    """Lista a fila paginada ou registra atendimento presencial/telefônico em JSON (RF-ATE-02, RF-ATE-07)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=ip):
        if request.method == "GET":
            assunto_raw = request.GET.get("assunto", "")
            unidade_raw = request.GET.get("unidade", "")
            pagina_raw = request.GET.get("pagina", "1")
            fila = filtrar_fila_manifestacoes(
                orgao,
                request.user,
                situacao=request.GET.get("situacao", ""),
                status=request.GET.get("status", ""),
                unidade_id=int(unidade_raw) if unidade_raw.isdigit() else None,
                tipo=request.GET.get("tipo", ""),
                assunto_id=int(assunto_raw) if assunto_raw.isdigit() else None,
                prazo=request.GET.get("prazo", ""),
                canal=request.GET.get("canal", ""),
                texto=request.GET.get("texto", ""),
                situacao_encaminhamento=request.GET.get("situacao_encaminhamento", ""),
                pagina=int(pagina_raw) if pagina_raw.isdigit() else 1,
            )
            return JsonResponse(
                {
                    "total": fila["total"],
                    "pagina": fila["pagina"],
                    "total_paginas": fila["total_paginas"],
                    "itens": [
                        {
                            "id": it["manifestacao"].id,
                            "protocolo": it["manifestacao"].protocolo,
                            "tipo": it["manifestacao"].tipo,
                            "assunto": it["manifestacao"].assunto.nome,
                            "situacao": it["situacao"],
                            "situacao_exibida": it["situacao_exibida"],
                            "semaforo": it["semaforo"],
                            "nao_vista": it["nao_vista"],
                            "prazo_final": it["manifestacao"].prazo_final.isoformat(),
                        }
                        for it in fila["itens"]
                    ],
                }
            )

        try:
            dados = _ler_json(request)
            assunto = Assunto.todos_orgaos.filter(orgao=orgao, id=dados.get("assunto"), ativo=True).first()
            if assunto is None:
                raise ValidationError("Assunto inválido ou não pertence ao órgão.")
            res = registrar_atendimento_interno(
                orgao,
                request.user,
                canal=dados.get("canal", ""),
                tipo=dados.get("tipo", ""),
                assunto=assunto,
                identificacao=dados.get("identificacao", ""),
                descricao=dados.get("descricao", ""),
                dados_solicitante=dados.get("solicitante"),
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        except PermissionDenied as exc:
            return JsonResponse({"erro": str(exc)}, status=403)

        return JsonResponse(
            {
                "id": res.manifestacao.id,
                "protocolo": res.protocolo,
                "codigo_acesso": res.codigo_acesso,
                "canal": res.manifestacao.canal,
                "status": res.manifestacao.status,
            },
            status=201,
        )


@require_GET
def api_manifestacao_detalhe(request, manifestacao_id: int):
    """Retorna detalhe, trâmites, encaminhamentos e situação da manifestação (com máscara por papel)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    pessoa = ctx_ator["pessoa"]
    papel = ctx_ator["papel"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        manif = (
            Manifestacao.todos_orgaos.select_related("assunto", "solicitante")
            .filter(orgao=orgao, id=manifestacao_id)
            .first()
        )
        if manif is None:
            return JsonResponse({"erro": "Manifestação não encontrada."}, status=404)

        from manifestacoes.views_painel import _usuario_pode_ver_manifestacao

        if not _usuario_pode_ver_manifestacao(orgao, manif, pessoa, ctx_ator["papeis"]):
            return JsonResponse({"erro": "Sem permissão para visualizar esta manifestação."}, status=403)

        registrar_ciencia(orgao, manif, pessoa)
        situacao = obter_situacao_manifestacao(orgao, manif)
        semaforo = calcular_semaforo_prazo(manif.prazo_final)
        sol_visao = obter_dados_solicitante_painel(manif, papel)
        return JsonResponse(
            {
                "id": manif.id,
                "protocolo": manif.protocolo,
                "tipo": manif.tipo,
                "assunto": manif.assunto.nome,
                "descricao": manif.descricao,
                "situacao": situacao,
                "semaforo": semaforo,
                "solicitante": sol_visao,
                "tramites": [
                    {
                        "id": t.id,
                        "evento": t.evento,
                        "texto": t.texto,
                        "visivel_cidadao": t.visivel_cidadao,
                        "criado_em": t.criado_em.isoformat(),
                    }
                    for t in Tramite.todos_orgaos.filter(orgao=orgao, manifestacao=manif).order_by(
                        "criado_em", "id"
                    )
                ],
                "encaminhamentos": [
                    {
                        "id": e.id,
                        "para_unidade": e.para_unidade.nome,
                        "situacao": e.situacao,
                        "prazo_final": e.prazo_final.isoformat(),
                        "automatico": e.automatico,
                    }
                    for e in Encaminhamento.todos_orgaos.select_related("para_unidade").filter(
                        orgao=orgao, manifestacao=manif
                    )
                ],
                "vinculos": [
                    {
                        "protocolo": v["relacionada"].protocolo,
                        "tipo": v["tipo"],
                        "justificativa": v["justificativa"],
                    }
                    for v in listar_vinculos(orgao, manif)
                ],
            }
        )


@require_POST
def api_manifestacao_acoes(request, manifestacao_id: int):
    """Rota única para executar ações controladas via executar_acao() (RN-ATE-01)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        manif = Manifestacao.todos_orgaos.filter(orgao=orgao, id=manifestacao_id).first()
        if manif is None:
            return JsonResponse({"erro": "Manifestação não encontrada."}, status=404)
        try:
            body = _ler_json(request)
            acao = str(body.get("acao") or "").strip()
            dados = body.get("dados") if isinstance(body.get("dados"), dict) else {}
            res = executar_acao(orgao, manif, request.user, acao, dados)
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        except PermissionDenied as exc:
            return JsonResponse({"erro": str(exc)}, status=403)

        manif_atual = res.get("manifestacao", manif)
        manif_atual.refresh_from_db()
        return JsonResponse(
            {
                "id": manif_atual.id,
                "protocolo": manif_atual.protocolo,
                "status": manif_atual.status,
                "situacao": obter_situacao_manifestacao(orgao, manif_atual),
            }
        )


@require_POST
def api_revelar_solicitante(request, manifestacao_id: int):
    """Revela dados pessoais mediante justificativa obrigatória auditada (RN-ATE-12)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=ip):
        manif = (
            Manifestacao.todos_orgaos.select_related("solicitante")
            .filter(orgao=orgao, id=manifestacao_id)
            .first()
        )
        if manif is None:
            return JsonResponse({"erro": "Manifestação não encontrada."}, status=404)
        try:
            dados = _ler_json(request)
            revelado = revelar_dados_solicitante(
                orgao, manif, request.user, motivo=dados.get("motivo", ""), ip=ip
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        except PermissionDenied as exc:
            return JsonResponse({"erro": str(exc)}, status=403)
        return JsonResponse({"solicitante": revelado})


@require_POST
def api_mensagens_internas(request, manifestacao_id: int):
    """Registra mensagem interna entre áreas/pessoas (RF-TRA-04)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        manif = Manifestacao.todos_orgaos.filter(orgao=orgao, id=manifestacao_id).first()
        if manif is None:
            return JsonResponse({"erro": "Manifestação não encontrada."}, status=404)
        try:
            dados = _ler_json(request)
            unid = (
                Unidade.todos_orgaos.filter(orgao=orgao, id=dados.get("para_unidade_id")).first()
                if dados.get("para_unidade_id")
                else None
            )
            para_pessoa = (
                Pessoa.objects.filter(id=dados.get("para_pessoa_id")).first()
                if dados.get("para_pessoa_id")
                else None
            )
            msg = enviar_mensagem_interna(
                orgao,
                manif,
                ctx_ator["pessoa"],
                dados.get("texto", ""),
                para_unidade=unid,
                para_pessoa=para_pessoa,
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        return JsonResponse({"id": msg.id, "criado_em": msg.criado_em.isoformat()}, status=201)


@require_POST
def api_marcar_mensagem_lida(request, mensagem_id: int):
    """Marca mensagem interna como lida (RF-TRA-04)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        msg = MensagemInterna.todos_orgaos.filter(orgao=orgao, id=mensagem_id).first()
        if msg is None:
            return JsonResponse({"erro": "Mensagem não encontrada."}, status=404)
        marcar_mensagem_lida(orgao, msg, ctx_ator["pessoa"])
        return JsonResponse({"id": msg.id, "lida_em": msg.lida_em.isoformat()})


@require_POST
def api_vinculos_manifestacao(request, manifestacao_id: int):
    """Cria vínculo manual bidirecional entre duas manifestações do órgão (RF-TRA-05)."""
    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        origem = Manifestacao.todos_orgaos.filter(orgao=orgao, id=manifestacao_id).first()
        if origem is None:
            return JsonResponse({"erro": "Manifestação de origem não encontrada."}, status=404)
        try:
            dados = _ler_json(request)
            destino = Manifestacao.todos_orgaos.filter(orgao=orgao, id=dados.get("destino_id")).first()
            if destino is None:
                raise ValidationError("Manifestação de destino não encontrada neste órgão.")
            vinc = vincular_manifestacoes(
                orgao,
                origem,
                destino,
                tipo=dados.get("tipo", ""),
                criado_por=ctx_ator["pessoa"],
                justificativa=dados.get("justificativa", ""),
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        return JsonResponse({"id": vinc.id, "tipo": vinc.tipo}, status=201)


@require_POST
def api_decidir_recurso(request, recurso_id: int):
    """Decide recurso LAI de 1ª ou 2ª instância via API interna (RN-REC-02)."""
    from manifestacoes.models import RecursoLai
    from manifestacoes.servicos_recursos import decidir_recurso_lai

    ctx_ator, erro_resp = _exigir_api_ator(request)
    if erro_resp is not None:
        return erro_resp

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        recurso = RecursoLai.todos_orgaos.filter(orgao=orgao, id=recurso_id).first()
        if recurso is None:
            return JsonResponse({"erro": "Recurso LAI não encontrado."}, status=404)
        try:
            dados = _ler_json(request)
            decidido = decidir_recurso_lai(
                orgao,
                recurso,
                request.user,
                dados.get("decisao", ""),
                dados.get("texto", ""),
            )
        except ValidationError as exc:
            return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)
        except PermissionDenied as exc:
            return JsonResponse({"erro": str(exc)}, status=403)
        return JsonResponse(
            {
                "id": decidido.id,
                "instancia": decidido.instancia,
                "situacao": decidido.situacao,
                "decidido_em": decidido.decidido_em.isoformat(),
            }
        )
