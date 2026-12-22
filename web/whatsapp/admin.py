from django.contrib import admin

from whatsapp.models import ConversaWhatsapp, MensagemWhatsapp


class _AdminTodosOrgaosMixin:
    def get_queryset(self, request):
        return self.model.todos_orgaos.get_queryset()


@admin.register(ConversaWhatsapp)
class ConversaWhatsappAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("telefone", "orgao", "estado", "tipo_conversa", "ano_mes", "atualizada_em")
    list_filter = ("orgao", "estado", "tipo_conversa", "ano_mes")
    search_fields = ("telefone",)


@admin.register(MensagemWhatsapp)
class MensagemWhatsappAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("conversa", "orgao", "direcao", "provedor_id", "enviada_em")
    list_filter = ("orgao", "direcao")
    search_fields = ("conteudo", "provedor_id")
