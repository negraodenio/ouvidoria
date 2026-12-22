from datetime import date

from django.core.management.base import BaseCommand

from manifestacoes.servicos_prazos import processar_prazos_diarios


class Command(BaseCommand):
    """Executa o processo diário de semáforo, alertas e arquivamento de prazos (RF-PRZ-06)."""

    help = "Processa prazos diários de ouvidoria/LAI, gera alertas e arquiva complementações expiradas."

    def add_arguments(self, parser):
        parser.add_argument(
            "--data",
            dest="data_iso",
            default="",
            help="Data de referência opcional no formato YYYY-MM-DD.",
        )

    def handle(self, *args, **options):
        data_raw = str(options.get("data_iso") or "").strip()
        data_ref = date.fromisoformat(data_raw) if data_raw else None
        resumo = processar_prazos_diarios(data_referencia=data_ref)
        self.stdout.write(
            self.style.SUCCESS(
                f"Prazos processados ({resumo['data_referencia']}): "
                f"{resumo['orgaos_processados']} órgão(s), "
                f"{resumo['arquivadas_complementacao']} arquivada(s), "
                f"{resumo['alertas_gerados']} alerta(s)."
            )
        )
