from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from migracao.servicos_importacao import importar_manifestacoes_csv
from nucleo.models import Orgao, Pessoa


class Command(BaseCommand):
    """Importa lote CSV de sistema anterior para o órgão especificado (RF-MIG-01)."""

    help = "Importa manifestações de sistema legado via CSV."

    def add_arguments(self, parser):
        parser.add_argument("slug", type=str, help="Slug do órgão de destino.")
        parser.add_argument("arquivo", type=str, help="Caminho do arquivo CSV.")

    def handle(self, *args, **options):
        orgao = Orgao.todos_orgaos.filter(slug=options["slug"], ativo=True).first()
        if orgao is None:
            raise CommandError(f"Órgão '{options['slug']}' não encontrado ou inativo.")
        caminho = Path(options["arquivo"])
        if not caminho.exists():
            raise CommandError(f"Arquivo '{caminho}' não encontrado.")
        pessoa = Pessoa.objects.order_by("id").first()
        if pessoa is None:
            raise CommandError("Nenhuma pessoa cadastrada para registrar o lote de importação.")

        lote = importar_manifestacoes_csv(orgao, pessoa, caminho.read_bytes(), caminho.name)
        self.stdout.write(
            self.style.SUCCESS(
                f"Lote #{lote.id}: total={lote.total_linhas}, "
                f"importadas={lote.importadas}, recusadas={lote.recusadas}."
            )
        )
