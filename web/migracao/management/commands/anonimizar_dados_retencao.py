from django.core.management.base import BaseCommand, CommandError

from migracao.servicos_lgpd import anonimizar_dados_retencao
from nucleo.models import Orgao


class Command(BaseCommand):
    """Anonimiza dados pessoais além do prazo de retenção mantendo estatísticas (RNF-CON-02)."""

    help = "Anonimiza dados pessoais de solicitantes fora do prazo de retenção LGPD."

    def add_arguments(self, parser):
        parser.add_argument("--orgao", type=str, default="", help="Slug do órgão (opcional).")

    def handle(self, *args, **options):
        slug = str(options.get("orgao") or "").strip()
        orgao = None
        if slug:
            orgao = Orgao.todos_orgaos.filter(slug=slug).first()
            if orgao is None:
                raise CommandError(f"Órgão '{slug}' não encontrado.")

        resultado = anonimizar_dados_retencao(orgao=orgao)
        self.stdout.write(
            self.style.SUCCESS(
                f"Retenção executada ({resultado['data_referencia']}): "
                f"{resultado['solicitantes_anonimizados']} titular(es) anonimizado(s)."
            )
        )
