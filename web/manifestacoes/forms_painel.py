from django import forms

from manifestacoes.models import (
    CanalManifestacao,
    ResultadoParecer,
    SituacaoRecursoLai,
    TipoManifestacao,
    TipoResposta,
    TipoVinculo,
)
from nucleo.models import Assunto, Orgao, Pessoa, Unidade


class FormularioFiltrosFila(forms.Form):
    """Filtros combinados da fila de manifestações no painel (RF-ATE-02, RN-ATE-10)."""

    situacao = forms.ChoiceField(
        label="Situação",
        required=False,
        choices=[
            ("", "Todas as situações"),
            ("aberta", "Aberta"),
            ("em_andamento", "Em andamento"),
            ("pendente", "Pendente"),
            ("respondida", "Respondida"),
            ("encerrada", "Encerrada"),
        ],
    )
    assunto = forms.ModelChoiceField(
        label="Assunto",
        queryset=Assunto.todos_orgaos.none(),
        empty_label="Todos os assuntos",
        required=False,
    )
    unidade = forms.ModelChoiceField(
        label="Unidade",
        queryset=Unidade.todos_orgaos.none(),
        empty_label="Todas as unidades",
        required=False,
    )
    prazo = forms.ChoiceField(
        label="Prazo",
        required=False,
        choices=[
            ("", "Qualquer prazo"),
            ("vencidas", "Vencidas"),
            ("vence_5d", "Vencem em até 5 dias"),
            ("no_prazo", "No prazo"),
        ],
    )
    tipo = forms.ChoiceField(
        label="Tipo",
        required=False,
        choices=[("", "Todos os tipos"), *TipoManifestacao.choices],
    )
    canal = forms.ChoiceField(
        label="Canal",
        required=False,
        choices=[("", "Todos os canais"), *CanalManifestacao.choices],
    )
    texto = forms.CharField(
        label="Buscar protocolo ou relato",
        required=False,
        max_length=120,
    )

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assunto"].queryset = Assunto.todos_orgaos.filter(orgao=orgao).order_by("nome")
        self.fields["unidade"].queryset = Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by(
            "nome"
        )


class FormularioAtendimentoInterno(forms.Form):
    """Registro interno de manifestação presencial ou telefônica pelo servidor (RF-ATE-07)."""

    canal = forms.ChoiceField(
        label="Canal do atendimento",
        choices=[
            (CanalManifestacao.PRESENCIAL, "Atendimento presencial (balcão)"),
            (CanalManifestacao.TELEFONE, "Atendimento telefônico"),
        ],
    )
    tipo = forms.ChoiceField(label="Tipo", choices=TipoManifestacao.choices)
    assunto = forms.ModelChoiceField(
        label="Assunto",
        queryset=Assunto.todos_orgaos.none(),
        empty_label="Selecione o assunto",
    )
    identificacao = forms.ChoiceField(
        label="Identificação",
        choices=[
            ("identificada", "Identificada"),
            ("sigilosa", "Sigilosa"),
            ("anonima", "Anônima"),
        ],
    )
    nome = forms.CharField(label="Nome do solicitante", required=False, max_length=200)
    cpf = forms.CharField(label="CPF (opcional)", required=False, max_length=18)
    email = forms.EmailField(label="E-mail (opcional)", required=False)
    telefone = forms.CharField(label="Telefone (opcional)", required=False, max_length=30)
    aceite_lgpd = forms.BooleanField(
        label="Solicitante ciente e autorizou tratamento LGPD no atendimento",
        required=False,
    )
    descricao = forms.CharField(
        label="Relato registrado",
        widget=forms.Textarea(attrs={"rows": 4}),
    )

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assunto"].queryset = Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).order_by(
            "nome"
        )


class FormularioModeloResposta(forms.Form):
    """Cadastro de modelo padronizado de resposta com variáveis (RF-ATE-08)."""

    titulo = forms.CharField(label="Título do modelo", max_length=150)
    assunto = forms.ModelChoiceField(
        label="Assunto recomendado (opcional)",
        queryset=Assunto.todos_orgaos.none(),
        empty_label="Qualquer assunto",
        required=False,
    )
    corpo = forms.CharField(
        label="Texto do modelo",
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Variáveis disponíveis: {nome}, {protocolo} e {prazo}.",
    )

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assunto"].queryset = Assunto.todos_orgaos.filter(orgao=orgao).order_by("nome")


class FormularioEncaminhar(forms.Form):
    """Formulário para encaminhar manifestação a uma ou mais unidades/pessoas (RF-TRA-01, RN-TRA-09)."""

    unidades = forms.ModelMultipleChoiceField(
        label="Unidades de destino (internas ou entes externos)",
        queryset=Unidade.todos_orgaos.none(),
    )
    para_pessoa = forms.ModelChoiceField(
        label="Pessoa específica (opcional)",
        queryset=Pessoa.objects.none(),
        empty_label="Qualquer responsável da unidade",
        required=False,
    )
    prazo_dias = forms.IntegerField(
        label="Prazo em dias (opcional)", required=False, min_value=1, max_value=180
    )
    despacho = forms.CharField(
        label="Despacho obrigatório",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["unidades"].queryset = Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by(
            "nome"
        )
        self.fields["para_pessoa"].queryset = (
            Pessoa.objects.filter(lotacoes__orgao=orgao).distinct().order_by("nome")
        )


class FormularioRespostaPainel(forms.Form):
    """Formulário para registrar resposta intermediária ou conclusiva (RN-ATE-04, RN-ATE-05)."""

    tipo = forms.ChoiceField(
        label="Tipo de resposta",
        choices=[
            (TipoResposta.INTERMEDIARIA, "Intermediária (não encerra prazo)"),
            (TipoResposta.CONCLUSIVA, "Conclusiva"),
        ],
    )
    texto = forms.CharField(label="Texto da resposta", widget=forms.Textarea(attrs={"rows": 4}))
    justificativa_pendencia = forms.CharField(
        label="Justificativa caso haja setor pendente (se aplicável)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )


class FormularioParecerExterno(forms.Form):
    """Formulário de resposta estruturada sem login para ente externo (RN-TRA-03, RF-TRA-10)."""

    resultado = forms.ChoiceField(
        label="Resultado do parecer",
        choices=[("", "Selecione o resultado"), *ResultadoParecer.choices],
    )
    texto = forms.CharField(
        label="Parecer técnico ou motivo da devolução",
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class FormularioRevelarDados(forms.Form):
    """Exige motivo escrito para revelar dados pessoais do solicitante (RN-ATE-12)."""

    motivo = forms.CharField(
        label="Motivo para revelar os dados pessoais",
        max_length=300,
        help_text="Este acesso será registrado permanentemente para auditoria LGPD.",
    )


class FormularioMensagemInterna(forms.Form):
    """Mensagem interna entre áreas/pessoas dentro da manifestação (RF-TRA-04)."""

    para_unidade = forms.ModelChoiceField(
        label="Unidade destinatária (opcional)",
        queryset=Unidade.todos_orgaos.none(),
        empty_label="Toda a equipe envolvida",
        required=False,
    )
    texto = forms.CharField(
        label="Nova mensagem interna (não visível ao cidadão)",
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    def __init__(self, *args, orgao: Orgao, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["para_unidade"].queryset = Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by(
            "nome"
        )


class FormularioVinculoManual(forms.Form):
    """Vínculo manual entre manifestações pelo número de protocolo (RF-TRA-05)."""

    destino_protocolo = forms.CharField(label="Protocolo relacionado", max_length=20)
    tipo = forms.ChoiceField(label="Tipo de vínculo", choices=TipoVinculo.choices)
    justificativa = forms.CharField(label="Observação (opcional)", required=False, max_length=250)


class FormularioProrrogarPrazo(forms.Form):
    """Formulário para prorrogação única de prazo pela ouvidoria (RN-PRZ-04)."""

    justificativa = forms.CharField(
        label="Justificativa legal da prorrogação",
        widget=forms.Textarea(attrs={"rows": 2}),
    )


class FormularioDecidirRecurso(forms.Form):
    """Formulário de decisão de recurso LAI pela autoridade competente (RN-REC-02)."""

    decisao = forms.ChoiceField(
        label="Decisão do recurso",
        choices=[
            ("", "Selecione a decisão"),
            (SituacaoRecursoLai.DEFERIDO, "Deferido"),
            (SituacaoRecursoLai.INDEFERIDO, "Indeferido"),
            (SituacaoRecursoLai.PARCIALMENTE_DEFERIDO, "Parcialmente deferido"),
        ],
    )
    texto = forms.CharField(
        label="Fundamentação da decisão",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
