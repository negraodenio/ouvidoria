from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone

from manifestacoes.models import Manifestacao
from manifestacoes.servicos_fluxo import resolver_contexto_ator
from nucleo.models import EstadoInterno, Lotacao, Orgao
from nucleo.permissoes import Papel, pode_executar, usuario_exige_totp
from nucleo.servicos_acesso import usuario_possui_totp_confirmado
from nucleo.servicos_configuracao import obter_configuracao_orgao


def exigir_contexto_painel(request):
    """Garante usuário autenticado, TOTP validado e lotação ativa em um órgão do painel."""
    if request.session.get("totp_configurar_user_id"):
        return None, redirect("totp_configurar")
    if request.session.get("totp_pendente_user_id"):
        return None, redirect("totp_verificar")
    if not request.user.is_authenticated:
        return None, redirect("login")

    orgao_id = request.session.get("orgao_id")
    if usuario_exige_totp(request.user, orgao_id) and not usuario_possui_totp_confirmado(request.user):
        request.session["totp_configurar_user_id"] = request.user.id
        return None, redirect("totp_configurar")

    if orgao_id is None:
        hoje = timezone.localdate()
        lotacao = (
            Lotacao.todos_orgaos.filter(pessoa__user=request.user, inicio__lte=hoje)
            .filter(Q(fim__isnull=True) | Q(fim__gt=hoje))
            .order_by("id")
            .first()
        )
        if lotacao is not None:
            orgao_id = lotacao.orgao_id
            request.session["orgao_id"] = orgao_id

    orgao = Orgao.todos_orgaos.filter(id=orgao_id, ativo=True).first() if orgao_id else None
    if orgao is None:
        raise PermissionDenied("Nenhum órgão ativo vinculado à sessão atual.")

    pessoa, papeis, papel_principal = resolver_contexto_ator(orgao, request.user)
    return {"orgao": orgao, "pessoa": pessoa, "papeis": papeis, "papel": papel_principal}, None


def construir_contexto_painel(ctx_ator: dict, pagina_ativa: str = "fila") -> dict:
    """Monta contexto padrão para templates base_painel.html com tokens do órgão."""
    orgao: Orgao = ctx_ator["orgao"]
    papeis: set[Papel] = ctx_ator["papeis"]
    papel: Papel = ctx_ator["papel"]
    cfg = obter_configuracao_orgao(orgao)
    nome_exibicao = cfg.nome_exibicao or orgao.nome
    estilo_orgao = (
        f"--marca: {cfg.cor_primaria or '#1351b4'}; --marca-escura: {cfg.cor_secundaria or '#0c326f'};"
    )

    abertas = Manifestacao.todos_orgaos.filter(orgao=orgao, status=EstadoInterno.ABERTA).count()
    pendentes = Manifestacao.todos_orgaos.filter(orgao=orgao, status=EstadoInterno.PENDENTE).count()

    menu_painel = [
        {
            "href": reverse("painel_fila"),
            "texto": "Fila de atendimento",
            "ativo": pagina_ativa == "fila",
            "contagem": abertas + pendentes,
        },
    ]
    if any(pode_executar(p, "registrar_atendimento_interno") for p in papeis):
        menu_painel.append(
            {
                "href": reverse("painel_registrar"),
                "texto": "Atendimento presencial / tel.",
                "ativo": pagina_ativa == "registrar",
                "contagem": 0,
            }
        )
    if any(pode_executar(p, "gerenciar_modelos_resposta") for p in papeis):
        menu_painel.append(
            {
                "href": reverse("painel_modelos"),
                "texto": "Modelos de resposta",
                "ativo": pagina_ativa == "modelos",
                "contagem": 0,
            }
        )
    if any(
        pode_executar(p, "visualizar_recursos_lai") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    ):
        from manifestacoes.models import RecursoLai, SituacaoRecursoLai

        abertos_rec = RecursoLai.todos_orgaos.filter(orgao=orgao, situacao=SituacaoRecursoLai.ABERTO).count()
        menu_painel.append(
            {
                "href": reverse("painel_recursos"),
                "texto": "Recursos LAI",
                "ativo": pagina_ativa == "recursos",
                "contagem": abertos_rec,
            }
        )
    if any(
        pode_executar(p, "gerenciar_modelos_resposta") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    ):
        from notificacoes.models import Notificacao, StatusNotificacao

        pendentes_notif = Notificacao.todos_orgaos.filter(
            orgao=orgao,
            status__in=[StatusNotificacao.PENDENTE, StatusNotificacao.FALHA, StatusNotificacao.ESGOTADA],
        ).count()
        menu_painel.append(
            {
                "href": reverse("painel_notificacoes"),
                "texto": "Notificações",
                "ativo": pagina_ativa == "notificacoes",
                "contagem": pendentes_notif,
            }
        )
    if any(pode_executar(p, "visualizar_relatorios") for p in papeis):
        menu_painel.append(
            {
                "href": reverse("painel_relatorios"),
                "texto": "Relatórios",
                "ativo": pagina_ativa == "relatorios",
                "contagem": 0,
            }
        )
    if any(
        pode_executar(p, "responder_cidadao") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    ):
        menu_painel.append(
            {
                "href": reverse("painel_whatsapp"),
                "texto": "WhatsApp",
                "ativo": pagina_ativa == "whatsapp",
                "contagem": 0,
            }
        )
        menu_painel.append(
            {
                "href": reverse("painel_ia"),
                "texto": "IA de apoio",
                "ativo": pagina_ativa == "ia",
                "contagem": 0,
            }
        )
    if any(
        pode_executar(p, "visualizar_relatorios") or pode_executar(p, "responder_cidadao") for p in papeis
    ):
        menu_painel.append(
            {
                "href": reverse("painel_denuncias"),
                "texto": "Denúncias e integridade",
                "ativo": pagina_ativa == "denuncias",
                "contagem": 0,
            }
        )
    menu_painel.append(
        {
            "href": reverse("painel_fluxo"),
            "texto": "Fluxo BPMN",
            "ativo": pagina_ativa == "fluxo",
            "contagem": 0,
        }
    )
    if any(pode_executar(p, "configurar_orgao") or pode_executar(p, "responder_cidadao") for p in papeis):
        menu_painel.append(
            {
                "href": reverse("painel_automacao"),
                "texto": "Automação",
                "ativo": pagina_ativa == "automacao",
                "contagem": 0,
            }
        )
    if any(
        pode_executar(p, "visualizar_relatorios") or pode_executar(p, "responder_cidadao") for p in papeis
    ):
        menu_painel.append(
            {
                "href": reverse("painel_geo_inteligencia"),
                "texto": "Geo-inteligência e ROI",
                "ativo": pagina_ativa == "geo",
                "contagem": 0,
            }
        )
    if any(pode_executar(p, "visualizar_auditoria") for p in papeis):
        menu_painel.append(
            {
                "href": reverse("painel_migracao"),
                "texto": "Migração e LGPD",
                "ativo": pagina_ativa == "migracao",
                "contagem": 0,
            }
        )

    return {
        "orgao_objeto": orgao,
        "orgao": {
            "nome": nome_exibicao,
            "nome_curto": orgao.slug.upper(),
            "sigla": orgao.slug[:2].upper(),
        },
        "usuario": {
            "nome": ctx_ator["pessoa"].nome,
            "papel": ", ".join(sorted(p.value for p in papeis)),
        },
        "papel_principal": papel,
        "papeis": papeis,
        "estilo_orgao": estilo_orgao,
        "menu_painel": menu_painel,
        "pode_ouvidoria": any(pode_executar(p, "responder_cidadao") for p in papeis),
        "pode_revelar": any(pode_executar(p, "revelar_dado_pessoal") for p in papeis),
    }
