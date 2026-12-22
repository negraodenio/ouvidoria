from django.core.management.base import BaseCommand, CommandError

from notificacoes.servicos import processar_fila_notificacoes
from nucleo.models import Orgao


class Command(BaseCommand):
    """Worker síncrono/agendável para processar a fila transacional de notificações (RNF-NOT-02)."""

    help = "Processa notificações pendentes e retentativas agendadas na fila transacional."

    def add_arguments(self, parser):
        parser.add_argument("--limite", type=int, default=100, help="Máximo de notificações no lote.")
        parser.add_argument("--orgao", type=str, default="", help="Slug do órgão para filtrar (opcional).")

    def handle(self, *args, **options):
        limite = max(1, int(options.get("limite") or 100))
        slug = str(options.get("orgao") or "").strip()
        orgao = None
        if slug:
            orgao = Orgao.todos_orgaos.filter(slug=slug, ativo=True).first()
            if orgao is None:
                raise CommandError(f"Órgão ativo com slug '{slug}' não encontrado.")

        resumo = processar_fila_notificacoes(orgao=orgao, limite=limite)
        self.stdout.write(
            f"Notificações processadas: {resumo['processadas']} "
            f"(enviadas={resumo['enviadas']}, falhas={resumo['falhas']}, "
            f"esgotadas={resumo['esgotadas']})."
        )
