from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from nucleo.verificacoes_schema import coletar_metadados_glossario


def _escapar_celula(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ").strip()


def renderizar_glossario_markdown(metadados: dict) -> str:
    """Formata os comentários coletados do Postgres no documento Markdown de glossário."""
    linhas = [
        "# Glossário de Dados – VOX.ia",
        "",
        "> Gerado automaticamente a partir dos comentários do PostgreSQL (`pg_catalog`) pelo comando",
        "> `python manage.py gerar_glossario_dados` (`RNF-DAD-03`, Decisão `0006`). Não editar manualmente.",
        "",
        "## Tabelas",
        "",
    ]

    for tabela in metadados["tabelas"]:
        nome_completo = (
            tabela["nome"] if tabela["schema"] == "public" else f"{tabela['schema']}.{tabela['nome']}"
        )
        linhas.append(f"### `{nome_completo}`")
        linhas.append("")
        linhas.append(tabela["comentario"] or "_Sem definição._")
        linhas.append("")
        linhas.append("| Coluna | Tipo | Obrigatório | Definição |")
        linhas.append("| --- | --- | --- | --- |")
        for col in tabela["colunas"]:
            obrig = "Sim" if col["obrigatorio"] else "Não"
            definicao = _escapar_celula(col["comentario"] or "_Sem definição._")
            linhas.append(f"| `{col['nome']}` | `{col['tipo']}` | {obrig} | {definicao} |")
        linhas.append("")

    if metadados["views"]:
        linhas.extend(["## Views", ""])
        for view in metadados["views"]:
            nome_completo = view["nome"] if view["schema"] == "public" else f"{view['schema']}.{view['nome']}"
            linhas.append(f"### `{nome_completo}`")
            linhas.append("")
            linhas.append(view["comentario"] or "_Sem definição._")
            linhas.append("")
            linhas.append("| Coluna | Tipo | Definição |")
            linhas.append("| --- | --- | --- |")
            for col in view["colunas"]:
                definicao = _escapar_celula(col["comentario"] or "_Sem definição._")
                linhas.append(f"| `{col['nome']}` | `{col['tipo']}` | {definicao} |")
            linhas.append("")

    if metadados["funcoes"]:
        linhas.extend(["## Funções", ""])
        linhas.append("| Função | Argumentos | Definição |")
        linhas.append("| --- | --- | --- |")
        for func in metadados["funcoes"]:
            nome_completo = func["nome"] if func["schema"] == "public" else f"{func['schema']}.{func['nome']}"
            definicao = _escapar_celula(func["comentario"] or "_Sem definição._")
            linhas.append(f"| `{nome_completo}` | `{func['argumentos']}` | {definicao} |")
        linhas.append("")

    return "\n".join(linhas)


class Command(BaseCommand):
    """Gera o arquivo docs/glossario-dados.md diretamente dos comentários do banco."""

    help = "Gera o glossário de dados em Markdown a partir dos comentários do PostgreSQL."

    def add_arguments(self, parser):
        padrao = Path(settings.BASE_DIR).parent / "docs" / "glossario-dados.md"
        parser.add_argument(
            "--output",
            default=str(padrao),
            help="Caminho de saída do arquivo Markdown gerado.",
        )

    def handle(self, *args, **options):
        destino = Path(options["output"])
        destino.parent.mkdir(parents=True, exist_ok=True)
        metadados = coletar_metadados_glossario()
        conteudo = renderizar_glossario_markdown(metadados)
        destino.write_text(conteudo, encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Glossário gerado em {destino}"))
