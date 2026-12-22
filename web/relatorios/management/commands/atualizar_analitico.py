from django.core.management.base import BaseCommand

from relatorios.servicos_analiticos import atualizar_camada_analitica


class Command(BaseCommand):
    """Atualiza concorrentemente as views materializadas do schema analitico (RNF-REL-06)."""

    help = "Atualiza as views materializadas da camada analítica (schema analitico)."

    def handle(self, *args, **options):
        atualizar_camada_analitica()
        self.stdout.write(self.style.SUCCESS("Camada analítica atualizada com sucesso."))
