from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from manifestacoes.forms import (
    FormularioComplementacao,
    FormularioConsultaProtocolo,
    FormularioNovaManifestacao,
    FormularioRecursoLai,
)
from manifestacoes.models import ModoIdentificacao, TipoManifestacao
from manifestacoes.portal_comum import (
    carregar_orgao_ativo,
    construir_contexto_portal,
    extrair_arquivos_upload,
    resolver_endereco_opcional,
)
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
from manifestacoes.servicos_geo import geocodificar_reverso_local
from manifestacoes.servicos_recursos import interpor_recurso_lai
from manifestacoes.servicos_solicitante import obter_termo_lgpd_ativo
from manifestacoes.validadores import DEFINICOES_LEGAIS_TIPOS
from nucleo.contexto import contexto_requisicao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import Assunto, EstadoInterno


def _formatar_erro(exc: ValidationError) -> str:
    return "; ".join(exc.messages)


def _resolver_coordenadas(post_data) -> tuple[Decimal | None, Decimal | None, int | None]:
    lat_raw = str(post_data.get("local_lat") or "").strip()
    lng_raw = str(post_data.get("local_lng") or "").strip()
    prec_raw = str(post_data.get("local_precisao_metros") or "").strip()
    if not lat_raw or not lng_raw:
        return None, None, None
    try:
        lat = Decimal(lat_raw)
        lng = Decimal(lng_raw)
    except InvalidOperation as exc:
        raise ValidationError("Coordenadas geográficas inválidas.") from exc
    precisao = int(prec_raw) if prec_raw.isdigit() else None
    return lat, lng, precisao


def _contexto_formulario_nova(orgao, contexto_portal: dict, form, *, erro: str = "", tipo_lai: bool = False):
    termo_lgpd = obter_termo_lgpd_ativo(orgao)
    definicoes = [
        {"valor": valor, "rotulo": rotulo, "definicao": DEFINICOES_LEGAIS_TIPOS[valor]}
        for valor, rotulo in TipoManifestacao.choices
    ]
    campos_dinamicos = [
        {
            "campo": form[meta["nome"]],
            "condicao_assunto_id": meta["condicao_assunto_id"],
            "condicao_tipo": meta["condicao_tipo"],
        }
        for meta in form.campos_dinamicos_meta
    ]
    return {
        **contexto_portal,
        "form": form,
        "erro": erro,
        "termo_lgpd": termo_lgpd,
        "definicoes_tipos": definicoes,
        "campos_dinamicos": campos_dinamicos,
        "tipo_lai": tipo_lai,
        "tipo_inicial": form.initial.get("tipo") or "",
        "assunto_inicial": str(form.data.get("assunto", "")) if form.is_bound else "",
        "identificacao_inicial": form.data.get("identificacao", "") if form.is_bound else "",
    }


@require_GET
def portal_orgao(request, slug: str):
    """Página inicial pública do portal de ouvidoria do órgão."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto = construir_contexto_portal(orgao, pagina_ativa="inicio")
        assuntos = Assunto.objects.filter(orgao=orgao, ativo=True).order_by("nome")[:8]
        return render(
            request,
            "manifestacoes/portal_inicio.html",
            {**contexto, "assuntos_destaque": assuntos},
        )


@require_http_methods(["GET", "POST"])
def nova_manifestacao(request, slug: str):
    """Formulário público guiado de registro de manifestação e pedido LAI."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="nova")

        if request.method == "GET":
            tipo_query = request.GET.get("tipo", "").strip()
            tipo_valido = tipo_query if tipo_query in TipoManifestacao.values else None
            form = FormularioNovaManifestacao(orgao=orgao, tipo_inicial=tipo_valido)
            return render(
                request,
                "manifestacoes/nova_manifestacao.html",
                _contexto_formulario_nova(
                    orgao,
                    contexto_portal,
                    form,
                    tipo_lai=(tipo_valido == TipoManifestacao.PEDIDO_INFORMACAO),
                ),
            )

        form = FormularioNovaManifestacao(request.POST, orgao=orgao)
        try:
            verificar_e_registrar_limite_ip(ip, escopo="registro_publico")
        except LimiteRequisicoesExcedido as exc:
            return render(
                request,
                "manifestacoes/nova_manifestacao.html",
                _contexto_formulario_nova(orgao, contexto_portal, form, erro=_formatar_erro(exc)),
                status=429,
            )

        try:
            validar_captcha(request.POST.get("captcha_token", ""), ip=ip)
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/nova_manifestacao.html",
                _contexto_formulario_nova(orgao, contexto_portal, form, erro=_formatar_erro(exc)),
                status=400,
            )

        if not form.is_valid():
            tipo_sel = request.POST.get("tipo", "")
            return render(
                request,
                "manifestacoes/nova_manifestacao.html",
                _contexto_formulario_nova(
                    orgao,
                    contexto_portal,
                    form,
                    erro="Revise os campos destacados antes de enviar.",
                    tipo_lai=(tipo_sel == TipoManifestacao.PEDIDO_INFORMACAO),
                ),
                status=400,
            )

        dados = form.cleaned_data
        try:
            arquivos = extrair_arquivos_upload(request)
            lat, lng, precisao = _resolver_coordenadas(request.POST)
            local_ocorrencia = resolver_endereco_opcional(
                dados.get("local_cep", ""), dados.get("local_logradouro", "")
            )
            regiao = None
            if local_ocorrencia is None and lat is not None and lng is not None:
                geo = geocodificar_reverso_local(orgao, lat, lng, precisao)
                if not geo["precisao_valida"]:
                    raise ValidationError(geo["mensagem"])
                local_ocorrencia = geo["endereco"]
                regiao = geo["regiao"]

            dados_solicitante = None
            if dados["identificacao"] in (ModoIdentificacao.IDENTIFICADA, ModoIdentificacao.SIGILOSA):
                end_solicitante = resolver_endereco_opcional(
                    dados.get("solicitante_cep", ""), dados.get("solicitante_logradouro", "")
                )
                contatos = []
                if dados.get("telefone"):
                    contatos.append({"tipo": "telefone", "valor": dados["telefone"]})
                dados_solicitante = {
                    "tipo_pessoa": dados.get("tipo_pessoa") or "fisica",
                    "nome": dados.get("nome", ""),
                    "cpf": dados.get("cpf", ""),
                    "cnpj": dados.get("cnpj", ""),
                    "email": dados.get("email", ""),
                    "endereco": end_solicitante,
                    "contatos": contatos,
                    "aceite_lgpd": bool(dados.get("aceite_lgpd")),
                }

            resultado = registrar_manifestacao(
                orgao=orgao,
                tipo=dados["tipo"],
                assunto=dados["assunto"],
                identificacao=dados["identificacao"],
                descricao=dados["descricao"],
                perfil_manifestante=dados.get("perfil_manifestante") or "municipe",
                dados_solicitante=dados_solicitante,
                local_ocorrencia=local_ocorrencia,
                local_complemento=dados.get("local_complemento", ""),
                local_referencia=dados.get("local_referencia", ""),
                local_lat=lat,
                local_lng=lng,
                local_precisao_metros=precisao,
                regiao=regiao,
                valores_campos=form.extrair_valores_dinamicos(),
                anexos=arquivos,
            )
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/nova_manifestacao.html",
                _contexto_formulario_nova(
                    orgao,
                    contexto_portal,
                    form,
                    erro=_formatar_erro(exc),
                    tipo_lai=(dados.get("tipo") == TipoManifestacao.PEDIDO_INFORMACAO),
                ),
                status=400,
            )

        request.session[f"confirmacao_{orgao.slug}"] = {
            "protocolo": resultado.protocolo,
            "codigo_acesso": resultado.codigo_acesso,
            "prazo_final": resultado.manifestacao.prazo_final.strftime("%d/%m/%Y"),
            "fluxo": resultado.manifestacao.get_fluxo_display(),
        }
        return redirect("portal_confirmacao", slug=orgao.slug)


@require_GET
def confirmacao_manifestacao(request, slug: str):
    """Tela de comprovante exibindo número de protocolo e código de acesso único."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="nova")
        comprovante = request.session.get(f"confirmacao_{orgao.slug}")
        return render(
            request,
            "manifestacoes/confirmacao.html",
            {**contexto_portal, "comprovante": comprovante},
        )


def _montar_eventos_timeline(tramites) -> list[dict]:
    return [
        {
            "data": timezone.localtime(tramite.criado_em).strftime("%d/%m/%Y %H:%M"),
            "titulo": tramite.get_evento_display(),
            "texto": tramite.texto,
            "autor": "Cidadão" if "complementacao" in tramite.evento else "Ouvidoria",
            "interno": False,
        }
        for tramite in tramites
    ]


@require_http_methods(["GET", "POST"])
def consultar_manifestacao(request, slug: str):
    """Consulta pública da linha do tempo por protocolo e código de acesso (RF-POR-04)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="consultar")
        inicial = {}
        if request.GET.get("protocolo"):
            inicial["protocolo"] = request.GET.get("protocolo", "").strip()

        if request.method == "GET":
            form = FormularioConsultaProtocolo(initial=inicial)
            return render(request, "manifestacoes/consultar.html", {**contexto_portal, "form": form})

        form = FormularioConsultaProtocolo(request.POST)
        if not form.is_valid():
            return render(
                request,
                "manifestacoes/consultar.html",
                {**contexto_portal, "form": form, "erro": "Informe protocolo e código de acesso."},
                status=400,
            )

        protocolo = form.cleaned_data["protocolo"].strip()
        codigo_acesso = form.cleaned_data["codigo_acesso"].strip().upper()
        try:
            consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/consultar.html",
                {**contexto_portal, "form": form, "erro": _formatar_erro(exc)},
                status=400,
            )

        manif = consulta["manifestacao"]
        reiteracao_msg = ""
        if request.POST.get("acao_portal") == "reiterar":
            from automacao.servicos import reiterar_manifestacao

            res_reit = reiterar_manifestacao(
                orgao,
                manif,
                canal="web",
                observacao=request.POST.get("observacao_reiteracao", ""),
            )
            consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
            reiteracao_msg = f"Reiteração nº {res_reit['total_reiteracoes']} registrada. " + (
                "Demanda escalada para a chefia da ouvidoria."
                if res_reit["escalada_chefia"]
                else "A ouvidoria foi notificada."
            )
        form_complemento = None
        if manif.status == EstadoInterno.PENDENTE:
            form_complemento = FormularioComplementacao(
                initial={"protocolo": protocolo, "codigo_acesso": codigo_acesso}
            )
        form_recurso = None
        if consulta["recurso_elegibilidade"]["elegivel"]:
            form_recurso = FormularioRecursoLai(
                initial={"protocolo": protocolo, "codigo_acesso": codigo_acesso}
            )

        from geointeligencia.servicos import obter_carteira_impacto_manifestacao

        carteira_impacto = obter_carteira_impacto_manifestacao(orgao, manif)
        return render(
            request,
            "manifestacoes/consultar.html",
            {
                **contexto_portal,
                "form": form,
                "resultado": consulta,
                "carteira_impacto": carteira_impacto,
                "protocolo_consulta": protocolo,
                "codigo_consulta": codigo_acesso,
                "reiteracao_msg": reiteracao_msg,
                "eventos": _montar_eventos_timeline(consulta["tramites"]),
                "form_complemento": form_complemento,
                "form_recurso": form_recurso,
            },
        )


@require_POST
def complementar_manifestacao(request, slug: str):
    """Recebe complementação do cidadão pelo portal quando a manifestação está pendente (RF-POR-05)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="consultar")
        form_comp = FormularioComplementacao(request.POST)
        protocolo = request.POST.get("protocolo", "").strip()
        codigo_acesso = request.POST.get("codigo_acesso", "").strip().upper()
        form_consulta = FormularioConsultaProtocolo(
            initial={"protocolo": protocolo, "codigo_acesso": codigo_acesso}
        )

        if not form_comp.is_valid():
            return render(
                request,
                "manifestacoes/consultar.html",
                {
                    **contexto_portal,
                    "form": form_consulta,
                    "form_complemento": form_comp,
                    "erro": "Preencha o texto da complementação.",
                },
                status=400,
            )

        try:
            arquivos = extrair_arquivos_upload(request)
            enviar_complementacao(
                orgao,
                form_comp.cleaned_data["protocolo"],
                form_comp.cleaned_data["codigo_acesso"],
                form_comp.cleaned_data["texto"],
                anexos=arquivos,
            )
            consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/consultar.html",
                {
                    **contexto_portal,
                    "form": form_consulta,
                    "form_complemento": form_comp,
                    "erro": _formatar_erro(exc),
                },
                status=400,
            )

        return render(
            request,
            "manifestacoes/consultar.html",
            {
                **contexto_portal,
                "form": form_consulta,
                "resultado": consulta,
                "protocolo_consulta": protocolo,
                "codigo_consulta": codigo_acesso,
                "eventos": _montar_eventos_timeline(consulta["tramites"]),
                "sucesso": "Complementação enviada com sucesso. O prazo de atendimento foi retomado.",
            },
        )


@require_POST
def recorrer_manifestacao(request, slug: str):
    """Recebe interposição de recurso LAI de 1ª ou 2ª instância pelo portal (RN-REC-01, RN-REC-02)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="consultar")
        form_rec = FormularioRecursoLai(request.POST)
        protocolo = request.POST.get("protocolo", "").strip()
        codigo_acesso = request.POST.get("codigo_acesso", "").strip().upper()
        form_consulta = FormularioConsultaProtocolo(
            initial={"protocolo": protocolo, "codigo_acesso": codigo_acesso}
        )

        if not form_rec.is_valid():
            return render(
                request,
                "manifestacoes/consultar.html",
                {
                    **contexto_portal,
                    "form": form_consulta,
                    "form_recurso": form_rec,
                    "erro": "Informe a justificativa do recurso LAI.",
                },
                status=400,
            )

        try:
            recurso = interpor_recurso_lai(
                orgao,
                form_rec.cleaned_data["protocolo"],
                form_rec.cleaned_data["codigo_acesso"],
                form_rec.cleaned_data["justificativa"],
            )
            consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/consultar.html",
                {
                    **contexto_portal,
                    "form": form_consulta,
                    "form_recurso": form_rec,
                    "erro": _formatar_erro(exc),
                },
                status=400,
            )

        return render(
            request,
            "manifestacoes/consultar.html",
            {
                **contexto_portal,
                "form": form_consulta,
                "resultado": consulta,
                "protocolo_consulta": protocolo,
                "codigo_consulta": codigo_acesso,
                "eventos": _montar_eventos_timeline(consulta["tramites"]),
                "sucesso": f"Recurso LAI de {recurso.instancia}ª instância registrado com sucesso.",
            },
        )


@require_GET
def carta_servicos(request, slug: str):
    """Exibe informações e link oficial para a Carta de Serviços ao Usuário (RF-POR-10)."""
    orgao = carregar_orgao_ativo(slug)
    ip = extrair_ip_cliente(request)
    with contexto_requisicao(orgao_id=orgao.id, ip=ip):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="carta")
        assuntos = Assunto.objects.filter(orgao=orgao, ativo=True).order_by("nome")
        return render(
            request,
            "manifestacoes/carta_servicos.html",
            {**contexto_portal, "assuntos": assuntos},
        )
