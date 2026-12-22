from django.contrib import admin

from notificacoes.models import (
    Notificacao,
    PesquisaSatisfacao,
    TemplateNotificacao,
    TentativaNotificacao,
)


class _AdminTodosOrgaosMixin:
    """Garante que o Django Admin utilize todos_orgaos sem depender do ContextVar web."""

    def get_queryset(self, request):
        return self.model.todos_orgaos.get_queryset()


@admin.register(TemplateNotificacao)
class TemplateNotificacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "evento", "canal", "ativo", "atualizado_em")
    list_filter = ("orgao", "evento", "canal", "ativo")
    search_fields = ("assunto", "corpo")


@admin.register(Notificacao)
class NotificacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = (
        "manifestacao",
        "orgao",
        "evento",
        "canal",
        "destino",
        "status",
        "tentativas",
        "custo_centavos",
        "criado_em",
    )
    list_filter = ("orgao", "evento", "canal", "status")
    search_fields = ("manifestacao__protocolo", "destino", "ultimo_erro")
    readonly_fields = ("criado_em", "enviado_em", "tentativas", "ultimo_erro")


@admin.register(TentativaNotificacao)
class TentativaNotificacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("notificacao", "orgao", "numero_tentativa", "sucesso", "ocorrido_em")
    list_filter = ("orgao", "sucesso")
    search_fields = ("notificacao__manifestacao__protocolo", "erro")
    readonly_fields = ("orgao", "notificacao", "numero_tentativa", "sucesso", "erro", "ocorrido_em")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PesquisaSatisfacao)
class PesquisaSatisfacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("manifestacao", "orgao", "nota", "resolvido", "respondido_em", "criado_em")
    list_filter = ("orgao", "resolvido", "nota")
    search_fields = ("manifestacao__protocolo", "comentario")
    readonly_fields = ("token_hash", "respondido_em", "criado_em")
