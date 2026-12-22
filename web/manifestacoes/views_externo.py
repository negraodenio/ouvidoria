from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from manifestacoes.forms_painel import FormularioParecerExterno
from manifestacoes.portal_comum import construir_contexto_portal
from manifestacoes.servicos_tramitacao import (
    consumir_acesso_externo,
    validar_token_acesso_externo,
)
from nucleo.contexto import contexto_requisicao
from nucleo.middleware import extrair_ip_cliente


@require_http_methods(["GET", "POST"])
def externo_encaminhamento(request, token: str):
    """Tela sem login para ente externo visualizar versão pseudonimizada e enviar parecer único."""
    try:
        dados = validar_token_acesso_externo(token)
    except ValidationError as exc:
        return render(
            request,
            "manifestacoes/externo_encaminhamento.html",
            {"token_invalido": True, "erro": "; ".join(exc.messages)},
            status=410,
        )

    orgao = dados["orgao"]
    enc = dados["encaminhamento"]
    manif = dados["manifestacao"]
    with contexto_requisicao(orgao_id=orgao.id, ip=extrair_ip_cliente(request)):
        contexto_portal = construir_contexto_portal(orgao, pagina_ativa="")

        if request.method == "GET":
            return render(
                request,
                "manifestacoes/externo_encaminhamento.html",
                {
                    **contexto_portal,
                    "token_invalido": False,
                    "enc": enc,
                    "manif": manif,
                    "texto_pseudonimizado": dados["texto_pseudonimizado"],
                    "form": FormularioParecerExterno(),
                },
            )

        form = FormularioParecerExterno(request.POST)
        if not form.is_valid():
            return render(
                request,
                "manifestacoes/externo_encaminhamento.html",
                {
                    **contexto_portal,
                    "token_invalido": False,
                    "enc": enc,
                    "manif": manif,
                    "texto_pseudonimizado": dados["texto_pseudonimizado"],
                    "form": form,
                    "erro": "Selecione o resultado e preencha o parecer técnico.",
                },
                status=400,
            )

        try:
            consumir_acesso_externo(
                token,
                resultado=form.cleaned_data["resultado"],
                texto=form.cleaned_data["texto"],
                devolver=(request.POST.get("modo") == "devolver"),
            )
        except ValidationError as exc:
            return render(
                request,
                "manifestacoes/externo_encaminhamento.html",
                {
                    **contexto_portal,
                    "token_invalido": True,
                    "erro": "; ".join(exc.messages),
                },
                status=410,
            )

        return render(
            request,
            "manifestacoes/externo_encaminhamento.html",
            {
                **contexto_portal,
                "token_invalido": False,
                "concluido": True,
                "enc": enc,
                "manif": manif,
            },
        )
