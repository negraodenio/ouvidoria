from django.contrib import admin

from denuncias.models import AnexoApuracao, ApuracaoDenuncia, ComissaoApuracao, MembroComissao


@admin.register(ComissaoApuracao)
class ComissaoApuracaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "nome", "ativa", "criado_em")
    list_filter = ("orgao", "ativa")


@admin.register(MembroComissao)
class MembroComissaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "comissao", "pessoa", "papel_comissao", "ativo")
    list_filter = ("orgao", "papel_comissao", "ativo")


@admin.register(ApuracaoDenuncia)
class ApuracaoDenunciaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "orgao",
        "manifestacao",
        "comissao",
        "categoria",
        "criticidade",
        "situacao",
        "decisao_final",
    )
    list_filter = ("orgao", "categoria", "criticidade", "situacao", "decisao_final")


@admin.register(AnexoApuracao)
class AnexoApuracaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "apuracao", "nome_original", "criado_em")
