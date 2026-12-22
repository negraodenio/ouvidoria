from django import forms
from django.utils import timezone

from manifestacoes.models import CanalManifestacao, FluxoManifestacao, TipoManifestacao
from nucleo.models import Assunto, Orgao, Unidade


def _opcoes_orgao(orgao: Orgao) -> dict:
    assuntos = [("", "Todos os assuntos")] + [
        (str(a.id), a.nome) for a in Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("nome")
    ]
    unidades = [("", "Todas as unidades")] + [
        (str(u.id), u.nome) for u in Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("nome")
    ]
    return {"assuntos": assuntos, "unidades": unidades}


class FormularioFiltroRelatorio(forms.Form):
    """Filtros gerenciais para indicadores e exportações sobre a camada analítica."""

    ano = forms.ChoiceField(label="Exercício (ano)", required=False)
    data_inicio = forms.DateField(
        label="Data inicial",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    data_fim = forms.DateField(
        label="Data final",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    fluxo = forms.ChoiceField(
        label="Regime legal",
        required=False,
        choices=[("", "Todos"), *FluxoManifestacao.choices],
    )
    tipo = forms.ChoiceField(
        label="Tipo de manifestação",
        required=False,
        choices=[("", "Todos"), *TipoManifestacao.choices],
    )
    canal = forms.ChoiceField(
        label="Canal de entrada",
        required=False,
        choices=[("", "Todos"), *CanalManifestacao.choices],
    )
    assunto_id = forms.ChoiceField(label="Assunto", required=False)
    unidade_id = forms.ChoiceField(label="Unidade", required=False)
    bairro = forms.CharField(label="Bairro", required=False, max_length=120)

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        ano_atual = timezone.localdate().year
        self.fields["ano"].choices = [("", "Período livre (últimos 180 dias)")] + [
            (str(a), str(a)) for a in range(ano_atual, ano_atual - 4, -1)
        ]
        opcoes = _opcoes_orgao(orgao)
        self.fields["assunto_id"].choices = opcoes["assuntos"]
        self.fields["unidade_id"].choices = opcoes["unidades"]


class FormularioPainelSalvo(forms.Form):
    """Formulário para salvar filtros recorrentes como painel parametrizado do órgão."""

    nome = forms.CharField(label="Nome do painel salvo", max_length=120)
    fluxo = forms.ChoiceField(
        label="Regime legal",
        required=False,
        choices=[("", "Todos"), *FluxoManifestacao.choices],
    )
    tipo = forms.ChoiceField(
        label="Tipo",
        required=False,
        choices=[("", "Todos"), *TipoManifestacao.choices],
    )
    canal = forms.ChoiceField(
        label="Canal",
        required=False,
        choices=[("", "Todos"), *CanalManifestacao.choices],
    )
    assunto_id = forms.ChoiceField(label="Assunto", required=False)
    unidade_id = forms.ChoiceField(label="Unidade", required=False)
    bairro_filtro = forms.CharField(label="Bairro", required=False, max_length=120)
    periodo_dias = forms.IntegerField(label="Janela padrão (dias)", min_value=1, max_value=3650, initial=180)

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        opcoes = _opcoes_orgao(orgao)
        self.fields["assunto_id"].choices = opcoes["assuntos"]
        self.fields["unidade_id"].choices = opcoes["unidades"]
