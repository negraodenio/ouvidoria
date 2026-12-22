from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from denuncias.models import (
    ApuracaoDenuncia,
    CategoriaDenuncia,
    ComissaoApuracao,
    CriticidadeDenuncia,
    DecisaoApuracao,
)
from denuncias.servicos import (
    abrir_apuracao_para_ator,
    ativar_canal_assedio,
    atribuir_denuncia_comissao,
    calcular_indicadores_integridade,
    concluir_apuracao,
    devolver_apuracao_esclarecimentos,
    pseudonimizar_denuncia,
)
from denuncias.servicos_bpmn import gerar_bpmn_xml_orgao
from manifestacoes.models import Manifestacao
from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from nucleo.contexto import contexto_orgao
from nucleo.permissoes import Papel, pode_executar


@require_http_methods(["GET", "POST"])
def painel_denuncias(request):
    """Painel de apuração de denúncias, assédio e integridade (RN-DEN-01..RF-REL-05)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    pessoa = ctx_ator["pessoa"]
    eh_ouvidoria = bool(papeis & {Papel.OUVIDOR, Papel.ADMIN_ORGAO})
    eh_gestor = Papel.GESTOR in papeis
    eh_membro = (
        ApuracaoDenuncia.todos_orgaos.filter(
            orgao=orgao, comissao__membros__pessoa=pessoa, comissao__membros__ativo=True
        ).exists()
        if pessoa is not None
        else False
    )

    if not (eh_ouvidoria or eh_gestor or eh_membro):
        raise PermissionDenied("Seu perfil não possui acesso ao painel de denúncias e integridade.")

    sucesso = ""
    erro = ""
    if request.method == "POST":
        acao = str(request.POST.get("acao") or "").strip()
        try:
            if acao == "ativar_canal_assedio":
                if not any(
                    pode_executar(p, "configurar_orgao") or pode_executar(p, "responder_cidadao")
                    for p in papeis
                ):
                    raise PermissionDenied("Sem permissão para ativar canal de assédio.")
                res = ativar_canal_assedio(orgao, responsavel=pessoa)
                sucesso = (
                    "Canal de assédio e discriminação ativado "
                    f"({res['categorias_criadas']} novas categorias)."
                )
            elif acao == "atribuir_comissao":
                if not eh_ouvidoria:
                    raise PermissionDenied("Apenas a ouvidoria pode atribuir denúncias à comissão.")
                manif = Manifestacao.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("manifestacao_id") or 0)
                ).first()
                comissao = ComissaoApuracao.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("comissao_id") or 0)
                ).first()
                if manif is None or comissao is None:
                    raise ValidationError("Manifestação ou comissão não encontrada.")
                atribuir_denuncia_comissao(
                    orgao,
                    manif,
                    comissao,
                    categoria=request.POST.get("categoria") or CategoriaDenuncia.OUTROS,
                    criticidade=request.POST.get("criticidade") or CriticidadeDenuncia.MEDIA,
                    responsavel=pessoa,
                )
                sucesso = f"Denúncia {manif.protocolo} atribuída à comissão {comissao.nome}."
            elif acao == "pseudonimizar":
                if not eh_ouvidoria:
                    raise PermissionDenied("Apenas a ouvidoria pode pseudonimizar denúncias.")
                manif = Manifestacao.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("manifestacao_id") or 0)
                ).first()
                if manif is None:
                    raise ValidationError("Manifestação não encontrada.")
                pseudonimizar_denuncia(
                    orgao,
                    manif,
                    texto_editado=request.POST.get("texto_editado", ""),
                    autor_pessoa=pessoa,
                    ocultar_anexos=request.POST.get("ocultar_anexos") == "1",
                )
                sucesso = f"Versão pseudonimizada registrada para {manif.protocolo}."
            elif acao in ("devolver", "concluir"):
                apuracao = ApuracaoDenuncia.todos_orgaos.filter(
                    orgao=orgao, id=int(request.POST.get("apuracao_id") or 0)
                ).first()
                if apuracao is None:
                    raise ValidationError("Apuração não encontrada.")
                abrir_apuracao_para_ator(orgao, apuracao, request.user, pessoa)
                if acao == "devolver":
                    devolver_apuracao_esclarecimentos(
                        orgao, apuracao, pessoa, motivo=request.POST.get("motivo", "")
                    )
                    sucesso = "Apuração devolvida para esclarecimentos."
                else:
                    concluir_apuracao(
                        orgao,
                        apuracao,
                        pessoa,
                        parecer_final=request.POST.get("parecer_final", ""),
                        decisao_final=request.POST.get("decisao_final", DecisaoApuracao.PROCEDENTE),
                    )
                    sucesso = "Apuração concluída com registro de decisão."
            else:
                raise ValidationError("Ação inválida.")
        except (ValueError, ValidationError) as exc:
            erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    with contexto_orgao(orgao.id):
        indicadores = calcular_indicadores_integridade(orgao)
        comissoes = list(ComissaoApuracao.objects.filter(ativa=True).order_by("nome"))
        denuncias = list(Manifestacao.objects.filter(tipo="denuncia").order_by("-criado_em")[:30])
        if eh_ouvidoria:
            apuracoes = list(
                ApuracaoDenuncia.objects.select_related("manifestacao", "comissao").order_by("-iniciada_em")[
                    :30
                ]
            )
        elif eh_membro and pessoa is not None:
            apuracoes = list(
                ApuracaoDenuncia.objects.select_related("manifestacao", "comissao")
                .filter(comissao__membros__pessoa=pessoa, comissao__membros__ativo=True)
                .order_by("-iniciada_em")[:30]
            )
        else:
            apuracoes = []

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="denuncias")
    return render(
        request,
        "denuncias/painel_denuncias.html",
        {
            **ctx_painel,
            "indicadores": indicadores,
            "comissoes": comissoes,
            "denuncias": denuncias,
            "apuracoes": apuracoes,
            "eh_ouvidoria": eh_ouvidoria,
            "categorias": CategoriaDenuncia.choices,
            "criticidades": CriticidadeDenuncia.choices,
            "decisoes": DecisaoApuracao.choices,
            "sucesso": sucesso,
            "erro": erro,
        },
    )


@require_http_methods(["GET"])
def painel_fluxo(request):
    """Exibe fluxo configurado do órgão em diagrama BPMN 2.0 somente leitura (RF-BPM-01)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    xml_bpmn = gerar_bpmn_xml_orgao(orgao)
    if request.GET.get("formato") == "xml":
        return HttpResponse(xml_bpmn, content_type="application/xml; charset=utf-8")

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="fluxo")
    return render(
        request,
        "denuncias/painel_fluxo.html",
        {
            **ctx_painel,
            "xml_bpmn": xml_bpmn,
        },
    )
