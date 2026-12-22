from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from manifestacoes.forms_painel import (
    FormularioAtendimentoInterno,
    FormularioDecidirRecurso,
    FormularioEncaminhar,
    FormularioFiltrosFila,
    FormularioMensagemInterna,
    FormularioModeloResposta,
    FormularioParecerExterno,
    FormularioProrrogarPrazo,
    FormularioRespostaPainel,
    FormularioRevelarDados,
    FormularioVinculoManual,
)
from manifestacoes.models import (
    AlertaPrazo,
    Encaminhamento,
    Manifestacao,
    MensagemInterna,
    ModeloResposta,
    RecursoLai,
    SituacaoEncaminhamento,
    TipoManifestacao,
    Tramite,
)
from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from manifestacoes.servicos_atendimento import (
    criar_modelo_resposta,
    enviar_mensagem_interna,
    filtrar_fila_manifestacoes,
    marcar_mensagem_lida,
    obter_dados_solicitante_painel,
    registrar_atendimento_interno,
    registrar_ciencia,
    renderizar_modelo_resposta,
    revelar_dados_solicitante,
)
from manifestacoes.servicos_fluxo import (
    calcular_semaforo_prazo,
    executar_acao,
    obter_situacao_manifestacao,
)
from manifestacoes.servicos_tramitacao import (
    listar_vinculos,
    obter_sugestao_encaminhamento,
    vincular_manifestacoes,
)
from nucleo.contexto import contexto_requisicao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import Assunto
from nucleo.permissoes import Papel, pode_executar

_PAPEIS_AMPLOS = frozenset({Papel.ADMIN_ORGAO, Papel.OUVIDOR, Papel.GESTOR})


def _usuario_pode_ver_manifestacao(orgao, manif: Manifestacao, pessoa, papeis) -> bool:
    if papeis & _PAPEIS_AMPLOS:
        return True
    unidades = list(
        pessoa.lotacoes.filter(orgao=orgao, fim__isnull=True).values_list("unidade_id", flat=True)
    )
    return (
        Encaminhamento.todos_orgaos.filter(orgao=orgao, manifestacao=manif)
        .filter(Q(para_pessoa=pessoa) | Q(para_unidade_id__in=unidades))
        .exists()
    )


@require_http_methods(["GET"])
def painel_fila(request):
    """Fila de atendimento e filtros combinados do painel interno (RF-ATE-02, RN-ATE-10)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        form_filtros = FormularioFiltrosFila(request.GET or None, orgao=orgao)
        situacao = request.GET.get("situacao", "").strip()
        tipo = request.GET.get("tipo", "").strip()
        prazo = request.GET.get("prazo", "").strip()
        canal = request.GET.get("canal", "").strip()
        texto = request.GET.get("texto", "").strip()
        assunto_raw = request.GET.get("assunto", "").strip()
        unidade_raw = request.GET.get("unidade", "").strip()
        pagina_raw = request.GET.get("pagina", "1").strip()

        fila = filtrar_fila_manifestacoes(
            orgao,
            request.user,
            situacao=situacao,
            assunto_id=int(assunto_raw) if assunto_raw.isdigit() else None,
            unidade_id=int(unidade_raw) if unidade_raw.isdigit() else None,
            tipo=tipo,
            prazo=prazo,
            canal=canal,
            texto=texto,
            pagina=int(pagina_raw) if pagina_raw.isdigit() else 1,
        )
        ctx = {
            **construir_contexto_painel(ctx_ator, pagina_ativa="fila"),
            "form_filtros": form_filtros,
            "fila": fila,
        }
        return render(request, "manifestacoes/painel_fila.html", ctx)


@require_http_methods(["GET", "POST"])
def painel_detalhe(request, manifestacao_id: int):
    """Detalhe da manifestação com linha do tempo, tramitação, parecer, mensagens e revelação."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    pessoa = ctx_ator["pessoa"]
    papeis = ctx_ator["papeis"]
    papel_principal = ctx_ator["papel"]
    ip = extrair_ip_cliente(request)

    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=ip):
        manif = (
            Manifestacao.todos_orgaos.select_related("assunto", "solicitante", "local_ocorrencia")
            .filter(orgao=orgao, id=manifestacao_id)
            .first()
        )
        if manif is None:
            raise Http404("Manifestação não encontrada.")
        if not _usuario_pode_ver_manifestacao(orgao, manif, pessoa, papeis):
            raise PermissionDenied("Você não possui acesso a esta manifestação.")

        if request.method == "GET":
            registrar_ciencia(orgao, manif, pessoa)

        sucesso = ""
        erro = ""
        dados_revelados = None

        if request.method == "POST":
            operacao = request.POST.get("operacao", "").strip()
            try:
                if operacao == "encaminhar":
                    form_enc = FormularioEncaminhar(request.POST, orgao=orgao)
                    if not form_enc.is_valid():
                        raise ValidationError("Preencha unidade(s) de destino e despacho obrigatório.")
                    destinos = [
                        {"unidade": u, "pessoa": form_enc.cleaned_data.get("para_pessoa")}
                        for u in form_enc.cleaned_data["unidades"]
                    ]
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        "encaminhar",
                        {
                            "destinos": destinos,
                            "despacho": form_enc.cleaned_data["despacho"],
                            "prazo_dias": form_enc.cleaned_data.get("prazo_dias"),
                        },
                    )
                    sucesso = "Manifestação encaminhada com sucesso."
                elif operacao == "confirmar_sugestao":
                    sugestao = obter_sugestao_encaminhamento(orgao, manif)
                    if sugestao is None:
                        raise ValidationError("Nenhuma unidade padrão configurada para este assunto.")
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        "encaminhar",
                        {
                            "destinos": [{"unidade": sugestao["unidade"]}],
                            "despacho": f"Encaminhamento sugerido pelo assunto {manif.assunto.nome}.",
                            "prazo_dias": sugestao["prazo_dias"],
                            "automatico": True,
                        },
                    )
                    sucesso = "Encaminhamento automático confirmado."
                elif operacao == "parecer":
                    form_par = FormularioParecerExterno(request.POST)
                    if not form_par.is_valid():
                        raise ValidationError("Selecione o resultado e informe o texto do parecer.")
                    enc_id = request.POST.get("encaminhamento_id")
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        "registrar_parecer",
                        {
                            "encaminhamento_id": int(enc_id) if str(enc_id).isdigit() else None,
                            "resultado": form_par.cleaned_data["resultado"],
                            "texto": form_par.cleaned_data["texto"],
                        },
                    )
                    sucesso = "Parecer técnico registrado."
                elif operacao == "responder":
                    form_resp = FormularioRespostaPainel(request.POST)
                    if not form_resp.is_valid():
                        raise ValidationError("Informe o texto da resposta.")
                    acao_resp = (
                        "responder_intermediaria"
                        if form_resp.cleaned_data["tipo"] == "intermediaria"
                        else "responder_conclusiva"
                    )
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        acao_resp,
                        {
                            "texto": form_resp.cleaned_data["texto"],
                            "justificativa_pendencia": form_resp.cleaned_data.get(
                                "justificativa_pendencia", ""
                            ),
                        },
                    )
                    sucesso = "Resposta registrada e publicada ao cidadão."
                elif operacao == "reclassificar":
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        "reclassificar",
                        {
                            "tipo": request.POST.get("tipo", ""),
                            "assunto_id": request.POST.get("assunto_id"),
                            "justificativa": request.POST.get("justificativa", ""),
                        },
                    )
                    sucesso = "Classificação atualizada com preservação da original."
                elif operacao == "prorrogar":
                    form_pror = FormularioProrrogarPrazo(request.POST)
                    if not form_pror.is_valid():
                        raise ValidationError("Informe a justificativa legal da prorrogação.")
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        "prorrogar",
                        {"justificativa": form_pror.cleaned_data["justificativa"]},
                    )
                    sucesso = "Prazo prorrogado com justificativa visível ao cidadão."
                elif operacao in ("arquivar", "reabrir", "nota_interna"):
                    executar_acao(
                        orgao,
                        manif,
                        request.user,
                        operacao,
                        {
                            "justificativa": request.POST.get("justificativa", ""),
                            "texto": request.POST.get("texto", ""),
                        },
                    )
                    sucesso = "Ação registrada na linha do tempo."
                elif operacao == "revelar_dados":
                    form_rev = FormularioRevelarDados(request.POST)
                    if not form_rev.is_valid():
                        raise ValidationError("Informe o motivo para revelar os dados pessoais.")
                    dados_revelados = revelar_dados_solicitante(
                        orgao, manif, request.user, form_rev.cleaned_data["motivo"], ip=ip
                    )
                    sucesso = "Dados pessoais revelados e acesso registrado em auditoria."
                elif operacao == "mensagem_interna":
                    form_msg = FormularioMensagemInterna(request.POST, orgao=orgao)
                    if not form_msg.is_valid():
                        raise ValidationError("Escreva o texto da mensagem interna.")
                    enviar_mensagem_interna(
                        orgao,
                        manif,
                        pessoa,
                        form_msg.cleaned_data["texto"],
                        para_unidade=form_msg.cleaned_data.get("para_unidade"),
                    )
                    sucesso = "Mensagem interna enviada."
                elif operacao == "marcar_lida":
                    msg = MensagemInterna.todos_orgaos.filter(
                        orgao=orgao, manifestacao=manif, id=request.POST.get("mensagem_id")
                    ).first()
                    if msg is not None:
                        marcar_mensagem_lida(orgao, msg, pessoa)
                        sucesso = "Mensagem marcada como lida."
                elif operacao == "vincular":
                    form_vinc = FormularioVinculoManual(request.POST)
                    if not form_vinc.is_valid():
                        raise ValidationError("Informe o protocolo relacionado e o tipo de vínculo.")
                    destino = Manifestacao.todos_orgaos.filter(
                        orgao=orgao, protocolo=form_vinc.cleaned_data["destino_protocolo"].strip()
                    ).first()
                    if destino is None:
                        raise ValidationError("Protocolo de destino não encontrado neste órgão.")
                    vincular_manifestacoes(
                        orgao,
                        manif,
                        destino,
                        form_vinc.cleaned_data["tipo"],
                        criado_por=pessoa,
                        justificativa=form_vinc.cleaned_data.get("justificativa", ""),
                    )
                    sucesso = "Vínculo entre manifestações registrado."
                elif operacao == "confirmar_sugestao_vinculo":
                    from manifestacoes.servicos_vinculos import confirmar_vinculo_sugerido

                    destino = Manifestacao.todos_orgaos.filter(
                        orgao=orgao, id=int(request.POST.get("destino_id") or 0)
                    ).first()
                    if destino is None:
                        raise ValidationError("Manifestação sugerida não encontrada.")
                    confirmar_vinculo_sugerido(
                        orgao,
                        manif,
                        destino,
                        tipo=request.POST.get("tipo") or "mesmo_fato",
                        criado_por=pessoa,
                    )
                    sucesso = f"Vínculo sugerido confirmado com {destino.protocolo}."
            except (ValidationError, PermissionDenied) as exc:
                erro = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)

            manif.refresh_from_db()

        situacao_info = obter_situacao_manifestacao(orgao, manif)
        semaforo_info = calcular_semaforo_prazo(manif.prazo_final)
        solicitante_visao = obter_dados_solicitante_painel(manif, papel_principal)
        tramites = list(
            Tramite.todos_orgaos.select_related("autor_pessoa")
            .filter(orgao=orgao, manifestacao=manif)
            .order_by("-criado_em", "-id")
        )
        eventos = [
            {
                "data": timezone.localtime(t.criado_em).strftime("%d/%m/%Y %H:%M"),
                "titulo": t.get_evento_display(),
                "texto": t.texto,
                "autor": t.autor_pessoa.nome if t.autor_pessoa_id else "Cidadão / Sistema",
                "interno": not t.visivel_cidadao,
            }
            for t in tramites
        ]
        encaminhamentos = list(
            Encaminhamento.todos_orgaos.select_related("para_unidade", "para_pessoa", "de_unidade")
            .filter(orgao=orgao, manifestacao=manif)
            .order_by("criado_em", "id")
        )
        unidades_user = list(
            pessoa.lotacoes.filter(orgao=orgao, fim__isnull=True).values_list("unidade_id", flat=True)
        )
        enc_abertos_usuario = [
            e
            for e in encaminhamentos
            if e.situacao
            in (
                SituacaoEncaminhamento.PENDENTE,
                SituacaoEncaminhamento.EM_TRATAMENTO,
                SituacaoEncaminhamento.VENCIDO,
            )
            and (e.para_unidade_id in unidades_user or e.para_pessoa_id == pessoa.id)
        ]
        mensagens = [
            {
                "id": m.id,
                "autor": m.de_pessoa.nome,
                "para": (
                    m.para_pessoa.nome
                    if m.para_pessoa_id
                    else (m.para_unidade.nome if m.para_unidade_id else "Equipe")
                ),
                "data": timezone.localtime(m.criado_em).strftime("%d/%m %H:%M"),
                "lida": m.lida_em is not None,
                "minha": m.de_pessoa_id == pessoa.id,
                "texto": m.texto,
            }
            for m in MensagemInterna.todos_orgaos.select_related("de_pessoa", "para_unidade", "para_pessoa")
            .filter(orgao=orgao, manifestacao=manif)
            .order_by("criado_em", "id")
        ]
        modelos_disponiveis = [
            {
                "id": mod.id,
                "titulo": mod.titulo,
                "texto": renderizar_modelo_resposta(mod, manif),
            }
            for mod in ModeloResposta.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("titulo")
        ]

        from manifestacoes.servicos_vinculos import (
            construir_grafo_vinculos,
            sugerir_vinculos_manifestacao,
        )

        ctx = {
            **construir_contexto_painel(ctx_ator, pagina_ativa="fila"),
            "manif": manif,
            "situacao_info": situacao_info,
            "semaforo_info": semaforo_info,
            "solicitante_visao": solicitante_visao,
            "dados_revelados": dados_revelados,
            "eventos": eventos,
            "encaminhamentos": encaminhamentos,
            "enc_abertos_usuario": enc_abertos_usuario,
            "sugestao_assunto": obter_sugestao_encaminhamento(orgao, manif),
            "vinculos": listar_vinculos(orgao, manif),
            "grafo_vinculos": construir_grafo_vinculos(orgao, manif, profundidade=2),
            "sugestoes_vinculos": sugerir_vinculos_manifestacao(orgao, manif),
            "mensagens": mensagens,
            "modelos_disponiveis": modelos_disponiveis,
            "assuntos_orgao": Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("nome"),
            "tipos_manifestacao": TipoManifestacao.choices,
            "form_encaminhar": FormularioEncaminhar(orgao=orgao),
            "form_resposta": FormularioRespostaPainel(),
            "form_parecer": FormularioParecerExterno(),
            "form_prorrogar": FormularioProrrogarPrazo(),
            "form_revelar": FormularioRevelarDados(),
            "form_mensagem": FormularioMensagemInterna(orgao=orgao),
            "form_vinculo": FormularioVinculoManual(),
            "alertas_recentes": list(
                AlertaPrazo.todos_orgaos.filter(orgao=orgao, manifestacao=manif).order_by(
                    "-data_referencia", "-id"
                )[:5]
            ),
            "pode_registrar_parecer": any(pode_executar(p, "registrar_parecer") for p in papeis),
            "sucesso": sucesso,
            "erro": erro,
        }
        return render(request, "manifestacoes/painel_detalhe.html", ctx)


@require_http_methods(["GET", "POST"])
def painel_registrar(request):
    """Registro de atendimento presencial (balcão) ou telefônico pelo servidor (RF-ATE-07)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        if not any(pode_executar(p, "registrar_atendimento_interno") for p in ctx_ator["papeis"]):
            raise PermissionDenied("Seu perfil não pode registrar atendimento interno.")

        erro = ""
        form = FormularioAtendimentoInterno(request.POST or None, orgao=orgao)
        if request.method == "POST" and form.is_valid():
            dados = form.cleaned_data
            try:
                dados_sol = None
                if dados["identificacao"] != "anonima":
                    contatos = []
                    if dados.get("telefone"):
                        contatos.append({"tipo": "telefone", "valor": dados["telefone"]})
                    dados_sol = {
                        "tipo_pessoa": "fisica",
                        "nome": dados.get("nome", ""),
                        "cpf": dados.get("cpf", ""),
                        "email": dados.get("email", ""),
                        "contatos": contatos,
                        "aceite_lgpd": bool(dados.get("aceite_lgpd")),
                    }
                res = registrar_atendimento_interno(
                    orgao,
                    request.user,
                    canal=dados["canal"],
                    tipo=dados["tipo"],
                    assunto=dados["assunto"],
                    identificacao=dados["identificacao"],
                    descricao=dados["descricao"],
                    dados_solicitante=dados_sol,
                )
                return redirect("painel_detalhe", manifestacao_id=res.manifestacao.id)
            except (ValidationError, PermissionDenied) as exc:
                erro = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)

        ctx = {
            **construir_contexto_painel(ctx_ator, pagina_ativa="registrar"),
            "form": form,
            "erro": erro,
        }
        return render(request, "manifestacoes/painel_registrar.html", ctx)


@require_http_methods(["GET", "POST"])
def painel_modelos(request):
    """Gerenciamento de modelos de resposta com variáveis do órgão (RF-ATE-08)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        if not any(pode_executar(p, "gerenciar_modelos_resposta") for p in ctx_ator["papeis"]):
            raise PermissionDenied("Seu perfil não pode gerenciar modelos de resposta.")

        sucesso = ""
        erro = ""
        form = FormularioModeloResposta(request.POST or None, orgao=orgao)
        if request.method == "POST" and form.is_valid():
            try:
                criar_modelo_resposta(
                    orgao,
                    titulo=form.cleaned_data["titulo"],
                    corpo=form.cleaned_data["corpo"],
                    assunto=form.cleaned_data.get("assunto"),
                )
                sucesso = "Modelo de resposta cadastrado com sucesso."
                form = FormularioModeloResposta(orgao=orgao)
            except ValidationError as exc:
                erro = "; ".join(exc.messages)

        modelos = ModeloResposta.todos_orgaos.select_related("assunto").filter(orgao=orgao).order_by("titulo")
        ctx = {
            **construir_contexto_painel(ctx_ator, pagina_ativa="modelos"),
            "form": form,
            "modelos": modelos,
            "sucesso": sucesso,
            "erro": erro,
        }
        return render(request, "manifestacoes/painel_modelos.html", ctx)


@require_http_methods(["GET", "POST"])
def painel_recursos(request):
    """Fila e decisão de recursos LAI em 1ª e 2ª instâncias (RN-REC-01, RN-REC-02)."""
    from manifestacoes.servicos_recursos import (
        decidir_recurso_lai,
        eh_autoridade_recurso,
        listar_recursos_lai,
    )

    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    with contexto_requisicao(orgao_id=orgao.id, user_id=request.user.id, ip=extrair_ip_cliente(request)):
        sucesso = ""
        erro = ""
        if request.method == "POST":
            rec_id = request.POST.get("recurso_id", "")
            form = FormularioDecidirRecurso(request.POST)
            try:
                if not form.is_valid():
                    raise ValidationError("Selecione a decisão e informe a fundamentação.")
                recurso = RecursoLai.todos_orgaos.filter(orgao=orgao, id=rec_id).first()
                if recurso is None:
                    raise ValidationError("Recurso LAI não encontrado.")
                decidir_recurso_lai(
                    orgao,
                    recurso,
                    request.user,
                    form.cleaned_data["decisao"],
                    form.cleaned_data["texto"],
                )
                sucesso = f"Recurso de {recurso.instancia}ª instância decidido com sucesso."
            except (ValidationError, PermissionDenied) as exc:
                erro = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)

        recursos = listar_recursos_lai(orgao, request.user)
        ctx = {
            **construir_contexto_painel(ctx_ator, pagina_ativa="recursos"),
            "recursos": recursos,
            "form_decidir": FormularioDecidirRecurso(),
            "pode_decidir_recurso": eh_autoridade_recurso(ctx_ator["papeis"]),
            "sucesso": sucesso,
            "erro": erro,
        }
        return render(request, "manifestacoes/painel_recursos.html", ctx)
