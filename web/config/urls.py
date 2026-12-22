from django.contrib import admin
from django.urls import path

from automacao import views as views_automacao
from denuncias import views as views_denuncias
from geointeligencia import views as views_geo
from ia import views as views_ia
from manifestacoes import views_api, views_api_interna, views_externo, views_painel, views_portal
from migracao import views as views_migracao
from notificacoes import views as views_notificacoes
from nucleo import prototipos, views, views_acesso
from relatorios import views as views_relatorios
from whatsapp import views as views_whatsapp

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("health", views.health, name="health"),
    path("componentes", views.componentes, name="componentes"),
    path("login", views_acesso.entrar, name="login"),
    path("logout", views_acesso.sair, name="logout"),
    path("totp/configurar", views_acesso.totp_configurar, name="totp_configurar"),
    path("totp/verificar", views_acesso.totp_verificar, name="totp_verificar"),
    path("redefinir-senha", views_acesso.redefinir_senha_solicitar, name="redefinir_senha_solicitar"),
    path(
        "redefinir-senha/<str:token>",
        views_acesso.redefinir_senha_confirmar,
        name="redefinir_senha_confirmar",
    ),
    path("painel/", views_acesso.painel_inicio, name="painel_inicio"),
    path("painel/fila", views_painel.painel_fila, name="painel_fila"),
    path("painel/manifestacoes/<int:manifestacao_id>", views_painel.painel_detalhe, name="painel_detalhe"),
    path("painel/registrar", views_painel.painel_registrar, name="painel_registrar"),
    path("painel/modelos", views_painel.painel_modelos, name="painel_modelos"),
    path("painel/recursos", views_painel.painel_recursos, name="painel_recursos"),
    path("painel/notificacoes", views_notificacoes.painel_notificacoes, name="painel_notificacoes"),
    path("painel/relatorios", views_relatorios.painel_relatorios, name="painel_relatorios"),
    path("painel/whatsapp", views_whatsapp.painel_whatsapp, name="painel_whatsapp"),
    path("painel/ia", views_ia.painel_ia, name="painel_ia"),
    path("painel/denuncias", views_denuncias.painel_denuncias, name="painel_denuncias"),
    path("painel/fluxo", views_denuncias.painel_fluxo, name="painel_fluxo"),
    path("painel/automacao", views_automacao.painel_automacao, name="painel_automacao"),
    path("painel/geo-inteligencia", views_geo.painel_geo_inteligencia, name="painel_geo_inteligencia"),
    path("painel/migracao", views_migracao.painel_migracao, name="painel_migracao"),
    path(
        "painel/migracao/lotes/<int:lote_id>/recusadas",
        views_migracao.baixar_recusadas_lote,
        name="migracao_baixar_recusadas",
    ),
    path(
        "externo/encaminhamento/<str:token>",
        views_externo.externo_encaminhamento,
        name="externo_encaminhamento",
    ),
    path(
        "api/manifestacoes",
        views_api_interna.api_manifestacoes_lista_ou_cria,
        name="api_manifestacoes",
    ),
    path(
        "api/manifestacoes/<int:manifestacao_id>",
        views_api_interna.api_manifestacao_detalhe,
        name="api_manifestacao_detalhe",
    ),
    path(
        "api/manifestacoes/<int:manifestacao_id>/acoes",
        views_api_interna.api_manifestacao_acoes,
        name="api_manifestacao_acoes",
    ),
    path(
        "api/manifestacoes/<int:manifestacao_id>/revelar-solicitante",
        views_api_interna.api_revelar_solicitante,
        name="api_revelar_solicitante",
    ),
    path(
        "api/manifestacoes/<int:manifestacao_id>/mensagens",
        views_api_interna.api_mensagens_internas,
        name="api_mensagens_internas",
    ),
    path(
        "api/mensagens/<int:mensagem_id>/ler",
        views_api_interna.api_marcar_mensagem_lida,
        name="api_marcar_mensagem_lida",
    ),
    path(
        "api/manifestacoes/<int:manifestacao_id>/vinculos",
        views_api_interna.api_vinculos_manifestacao,
        name="api_vinculos_manifestacao",
    ),
    path(
        "api/recursos/<int:recurso_id>/decidir",
        views_api_interna.api_decidir_recurso,
        name="api_decidir_recurso",
    ),
    path(
        "api/relatorios/<str:tipo>",
        views_relatorios.api_relatorios,
        name="api_relatorios",
    ),
    path(
        "api/webhooks/whatsapp",
        views_whatsapp.webhook_whatsapp,
        name="webhook_whatsapp",
    ),
    path(
        "api/webhooks/whatsapp/<slug:slug>",
        views_whatsapp.webhook_whatsapp,
        name="webhook_whatsapp_orgao",
    ),
    path("api/solicitantes/buscar", views_api.api_buscar_solicitantes, name="api_buscar_solicitantes"),
    path(
        "api/public/<slug:slug>/manifestacoes",
        views_api.api_public_registrar,
        name="api_public_registrar",
    ),
    path(
        "api/public/<slug:slug>/consulta",
        views_api.api_public_consulta,
        name="api_public_consulta",
    ),
    path(
        "api/public/<slug:slug>/manifestacoes/<str:protocolo>/complemento",
        views_api.api_public_complemento,
        name="api_public_complemento",
    ),
    path(
        "api/public/<slug:slug>/manifestacoes/<str:protocolo>/recurso",
        views_api.api_public_recurso,
        name="api_public_recurso",
    ),
    path(
        "api/public/<slug:slug>/anexos/upload-url",
        views_api.api_public_upload_url,
        name="api_public_upload_url",
    ),
    path(
        "api/public/<slug:slug>/geo/reverso",
        views_api.api_public_geo_reverso,
        name="api_public_geo_reverso",
    ),
    path(
        "api/public/<slug:slug>/chamados-proximos",
        views_geo.api_public_chamados_proximos,
        name="api_public_chamados_proximos",
    ),
    path(
        "api/public/<slug:slug>/triagem-multimodal",
        views_geo.api_public_triagem_multimodal,
        name="api_public_triagem_multimodal",
    ),
    path(
        "api/public/<slug:slug>/pesquisa/<str:token>",
        views_notificacoes.api_public_pesquisa,
        name="api_public_pesquisa",
    ),
    path("prototipos/portal", prototipos.portal),
    path("prototipos/nova", prototipos.nova),
    path("prototipos/confirmacao", prototipos.confirmacao),
    path("prototipos/fila", prototipos.fila),
    path("prototipos/detalhe", prototipos.detalhe),
    path("admin/", admin.site.urls),
    path("<slug:slug>/", views_portal.portal_orgao, name="portal_orgao"),
    path("<slug:slug>/nova", views_portal.nova_manifestacao, name="portal_nova_manifestacao"),
    path("<slug:slug>/confirmacao", views_portal.confirmacao_manifestacao, name="portal_confirmacao"),
    path("<slug:slug>/consultar", views_portal.consultar_manifestacao, name="portal_consultar"),
    path("<slug:slug>/complementar", views_portal.complementar_manifestacao, name="portal_complementar"),
    path("<slug:slug>/recorrer", views_portal.recorrer_manifestacao, name="portal_recorrer"),
    path(
        "<slug:slug>/pesquisa/<str:token>",
        views_notificacoes.pesquisa_satisfacao,
        name="portal_pesquisa_satisfacao",
    ),
    path("<slug:slug>/carta", views_portal.carta_servicos, name="portal_carta_servicos"),
    path("<slug:slug>/mapa", views_geo.portal_mapa_transparencia, name="portal_mapa_transparencia"),
]
