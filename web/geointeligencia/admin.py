from django.contrib import admin

from geointeligencia.models import (
    AlertaCriseTerritorial,
    ApoioGeografico,
    BoletimExecutivo,
    EvidenciaResolucao,
    RotaRegional,
)


@admin.register(ApoioGeografico)
class ApoioGeograficoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "email_contato", "criado_em")
    list_filter = ("orgao",)


@admin.register(AlertaCriseTerritorial)
class AlertaCriseTerritorialAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "titulo", "ocorrencias", "criticidade", "situacao", "criado_em")
    list_filter = ("orgao", "criticidade", "situacao")


@admin.register(RotaRegional)
class RotaRegionalAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "regiao", "assunto", "unidade", "ativa")
    list_filter = ("orgao", "ativa")


@admin.register(BoletimExecutivo)
class BoletimExecutivoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "titulo", "periodo_inicio", "periodo_fim", "resolvidas_periodo")
    list_filter = ("orgao",)


@admin.register(EvidenciaResolucao)
class EvidenciaResolucaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "tipo_etapa", "publica", "criado_em")
    list_filter = ("orgao", "tipo_etapa", "publica")
