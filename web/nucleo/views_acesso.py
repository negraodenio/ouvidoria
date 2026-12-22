from django.contrib.auth import get_user_model, login, logout
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from nucleo.forms import (
    FormularioLogin,
    FormularioRedefinirSenha,
    FormularioSolicitarRedefinicaoSenha,
    FormularioTotp,
)
from nucleo.models import Orgao
from nucleo.permissoes import papeis_ativos_usuario_no_orgao, usuario_exige_totp
from nucleo.servicos_acesso import (
    autenticar_servidor,
    confirmar_dispositivo_totp,
    consumir_token_redefinicao_senha,
    criar_token_redefinicao_senha,
    gerar_ou_obter_dispositivo_totp_pendente,
    usuario_possui_totp_confirmado,
    validar_token_redefinicao_senha,
    verificar_segundo_fator,
)


def _obter_usuario_sessao(request, chave_sessao: str):
    user_id = request.session.get(chave_sessao)
    if user_id:
        User = get_user_model()
        return User.objects.filter(id=user_id, is_active=True).first()
    if request.user.is_authenticated:
        return request.user
    return None


@require_http_methods(["GET", "POST"])
def entrar(request):
    """Tela de login da equipe com bloqueio e encaminhamento para segundo fator."""
    form = FormularioLogin(request.POST or None)
    erro = ""
    status_http = 200

    if request.method == "POST" and form.is_valid():
        try:
            user, orgao = autenticar_servidor(
                identificador=form.cleaned_data["identificador"],
                senha=form.cleaned_data["senha"],
                orgao_slug=form.cleaned_data["orgao"],
            )
        except ValidationError as exc:
            erro = "; ".join(exc.messages)
            status_http = 403
        else:
            request.session.pop("totp_pendente_user_id", None)
            request.session.pop("totp_configurar_user_id", None)
            request.session["orgao_id"] = orgao.id

            if usuario_possui_totp_confirmado(user):
                request.session["totp_pendente_user_id"] = user.id
                return redirect("totp_verificar")

            if usuario_exige_totp(user, orgao.id):
                request.session["totp_configurar_user_id"] = user.id
                return redirect("totp_configurar")

            login(request, user)
            request.session["orgao_id"] = orgao.id
            request.session["ultimo_acesso_ts"] = timezone.now().timestamp()
            return redirect("painel_inicio")
    elif request.method == "POST":
        status_http = 400

    return render(
        request,
        "nucleo/acesso/login.html",
        {"form": form, "erro": erro},
        status=status_http,
    )


@require_POST
def sair(request):
    """Encerra a sessão autenticada do servidor."""
    logout(request)
    return redirect("login")


@require_http_methods(["GET", "POST"])
def totp_configurar(request):
    """Configuração do aplicativo autenticador (TOTP) e emissão de códigos de recuperação."""
    user = _obter_usuario_sessao(request, "totp_configurar_user_id")
    if user is None:
        return redirect("login")

    form = FormularioTotp(request.POST or None)
    erro = ""
    codigos_recuperacao: list[str] = []
    status_http = 200
    dispositivo, uri_totp, qr_svg = gerar_ou_obter_dispositivo_totp_pendente(user)

    if request.method == "POST" and form.is_valid():
        try:
            codigos_recuperacao = confirmar_dispositivo_totp(user, form.cleaned_data["codigo"])
        except ValidationError as exc:
            erro = "; ".join(exc.messages)
            status_http = 400
        else:
            orgao_id = request.session.get("orgao_id")
            request.session.pop("totp_configurar_user_id", None)
            login(request, user)
            if orgao_id is not None:
                request.session["orgao_id"] = orgao_id
            request.session["totp_verificado"] = True
            request.session["ultimo_acesso_ts"] = timezone.now().timestamp()

    return render(
        request,
        "nucleo/acesso/totp_configurar.html",
        {
            "form": form,
            "erro": erro,
            "segredo": dispositivo.segredo,
            "uri_totp": uri_totp,
            "qr_svg": qr_svg,
            "codigos_recuperacao": codigos_recuperacao,
        },
        status=status_http,
    )


@require_http_methods(["GET", "POST"])
def totp_verificar(request):
    """Verificação do código TOTP ou de código de recuperação único."""
    user_id = request.session.get("totp_pendente_user_id")
    if not user_id:
        return redirect("login")

    User = get_user_model()
    user = User.objects.filter(id=user_id, is_active=True).first()
    if user is None:
        return redirect("login")

    form = FormularioTotp(request.POST or None)
    erro = ""
    status_http = 200

    if request.method == "POST" and form.is_valid():
        if verificar_segundo_fator(user, form.cleaned_data["codigo"]):
            orgao_id = request.session.get("orgao_id")
            request.session.pop("totp_pendente_user_id", None)
            login(request, user)
            if orgao_id is not None:
                request.session["orgao_id"] = orgao_id
            request.session["totp_verificado"] = True
            request.session["ultimo_acesso_ts"] = timezone.now().timestamp()
            return redirect("painel_inicio")
        erro = "Código de verificação ou código de recuperação inválido ou já utilizado."
        status_http = 400

    return render(
        request,
        "nucleo/acesso/totp_verificar.html",
        {"form": form, "erro": erro},
        status=status_http,
    )


@require_http_methods(["GET", "POST"])
def redefinir_senha_solicitar(request):
    """Solicita geração de link temporário de redefinição de senha (sem vazar existência da conta)."""
    form = FormularioSolicitarRedefinicaoSenha(request.POST or None)
    enviado = False

    if request.method == "POST" and form.is_valid():
        User = get_user_model()
        email = form.cleaned_data["email"].strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None:
            criar_token_redefinicao_senha(user)
        enviado = True

    return render(
        request,
        "nucleo/acesso/redefinir_senha_solicitar.html",
        {"form": form, "enviado": enviado},
    )


@require_http_methods(["GET", "POST"])
def redefinir_senha_confirmar(request, token: str):
    """Conclui a redefinição de senha se o link de uso único não estiver expirado ou usado."""
    erro = ""
    token_invalido = False

    try:
        validar_token_redefinicao_senha(token)
    except ValidationError as exc:
        erro = "; ".join(exc.messages)
        token_invalido = True
        return render(
            request,
            "nucleo/acesso/redefinir_senha_confirmar.html",
            {"form": None, "erro": erro, "token_invalido": token_invalido},
            status=410,
        )

    form = FormularioRedefinirSenha(request.POST or None)
    status_http = 200

    if request.method == "POST" and form.is_valid():
        try:
            consumir_token_redefinicao_senha(token, form.cleaned_data["nova_senha"])
            return redirect("login")
        except ValidationError as exc:
            erro = "; ".join(exc.messages)
            status_http = 400
    elif request.method == "POST":
        status_http = 400

    return render(
        request,
        "nucleo/acesso/redefinir_senha_confirmar.html",
        {"form": form, "erro": erro, "token_invalido": False},
        status=status_http,
    )


@require_http_methods(["GET"])
def painel_inicio(request):
    """Entrada autenticada do painel do órgão após concluir autenticação e TOTP."""
    if request.session.get("totp_configurar_user_id"):
        return redirect("totp_configurar")
    if request.session.get("totp_pendente_user_id"):
        return redirect("totp_verificar")
    if not request.user.is_authenticated:
        return redirect("login")

    orgao_id = request.session.get("orgao_id")
    if usuario_exige_totp(request.user, orgao_id) and not usuario_possui_totp_confirmado(request.user):
        request.session["totp_configurar_user_id"] = request.user.id
        return redirect("totp_configurar")

    orgao_obj = Orgao.todos_orgaos.filter(id=orgao_id).first() if orgao_id else None
    papeis = papeis_ativos_usuario_no_orgao(request.user, orgao_id) if orgao_id else set()
    papel_label = ", ".join(sorted(p.value for p in papeis)) or "Equipe"

    contexto = {
        "orgao": {
            "nome": orgao_obj.nome if orgao_obj else "VOX.ia",
            "nome_curto": orgao_obj.slug.upper() if orgao_obj else "VOX.ia",
            "sigla": (orgao_obj.slug[:3].upper() if orgao_obj else "VX"),
        },
        "usuario": {
            "nome": request.user.get_full_name() or request.user.username,
            "papel": papel_label,
        },
        "menu_painel": [
            {"href": "/painel/", "texto": "Início do painel", "ativo": True, "contagem": 0},
            {"href": "/painel/fila", "texto": "Fila de manifestações", "ativo": False, "contagem": 0},
            {"href": "/painel/registrar", "texto": "Atendimento presencial", "ativo": False, "contagem": 0},
            {"href": "/painel/modelos", "texto": "Modelos de resposta", "ativo": False, "contagem": 0},
            {"href": "/painel/recursos", "texto": "Recursos LAI", "ativo": False, "contagem": 0},
            {"href": "/painel/notificacoes", "texto": "Notificações", "ativo": False, "contagem": 0},
            {"href": "/painel/relatorios", "texto": "Relatórios", "ativo": False, "contagem": 0},
            {"href": "/painel/whatsapp", "texto": "WhatsApp", "ativo": False, "contagem": 0},
            {"href": "/painel/ia", "texto": "IA de apoio", "ativo": False, "contagem": 0},
            {"href": "/painel/denuncias", "texto": "Denúncias e integridade", "ativo": False, "contagem": 0},
            {"href": "/painel/fluxo", "texto": "Fluxo BPMN", "ativo": False, "contagem": 0},
            {"href": "/painel/automacao", "texto": "Automação", "ativo": False, "contagem": 0},
            {
                "href": "/painel/geo-inteligencia",
                "texto": "Geo-inteligência e ROI",
                "ativo": False,
                "contagem": 0,
            },
            {"href": "/painel/migracao", "texto": "Migração e LGPD", "ativo": False, "contagem": 0},
        ],
    }
    return render(request, "nucleo/acesso/painel_inicio.html", contexto)
