from django.core.management.base import BaseCommand

from geointeligencia.servicos import gerar_boletim_executivo_semanal
from nucleo.models import Orgao


class Command(BaseCommand):
    help = "Gera o boletim executivo semanal de todos os órgãos ativos (RF-GEO-07)."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=7, help="Janela em dias (padrão: 7).")

    def handle(self, *args, **options):
        dias = max(1, int(options["dias"]))
        orgaos = Orgao.todos_orgaos.filter(ativo=True).order_by("id")
        gerados = 0
        for orgao in orgaos:
            gerar_boletim_executivo_semanal(orgao, dias=dias)
            gerados += 1
        self.stdout.write(self.style.SUCCESS(f"Boletins executivos gerados: {gerados}."))
