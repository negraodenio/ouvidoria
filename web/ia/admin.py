from django.contrib import admin

from ia.models import IaSugestao


@admin.register(IaSugestao)
class IaSugestaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "tipo_sugestao", "decisao", "revisado_por", "criado_em")
    list_filter = ("orgao", "tipo_sugestao", "decisao")
    search_fields = ("manifestacao__protocolo", "conteudo_sugerido")
    readonly_fields = ("criado_em", "revisado_em")
