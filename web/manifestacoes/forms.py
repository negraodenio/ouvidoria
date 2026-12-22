from django import forms

from manifestacoes.models import (
    PerfilManifestante,
    TipoManifestacao,
    TipoPessoa,
)
from nucleo.models import Assunto, CampoFormulario, Orgao


class FormularioNovaManifestacao(forms.Form):
    """Formulário público de registro de manifestação ou pedido LAI (RF-POR-01..16)."""

    tipo = forms.ChoiceField(
        label="Tipo de manifestação",
        widget=forms.RadioSelect,
        choices=TipoManifestacao.choices,
        required=True,
        error_messages={"required": "Escolha o tipo da manifestação antes de enviar."},
    )
    assunto = forms.ModelChoiceField(
        label="Assunto",
        queryset=Assunto.todos_orgaos.none(),
        empty_label="Selecione um assunto",
        required=True,
        error_messages={"required": "Selecione o assunto da manifestação."},
    )
    identificacao = forms.ChoiceField(
        label="Como deseja se identificar?",
        widget=forms.RadioSelect,
        choices=[
            ("identificada", "Identificada (seus dados são usados para acompanhar e responder)"),
            ("sigilosa", "Sigilosa (somente a ouvidoria vê seus dados; o setor não)"),
            ("anonima", "Anônima (sem dados pessoais e sem garantia de retorno direto)"),
        ],
        required=True,
        error_messages={"required": "Escolha o modo de identificação."},
    )
    descricao = forms.CharField(
        label="Relato",
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Descreva o que aconteceu, quando e onde. Evite informar dados de terceiros.",
        error_messages={"required": "Descreva o relato da manifestação."},
    )
    perfil_manifestante = forms.ChoiceField(
        label="Seu vínculo com o órgão",
        choices=PerfilManifestante.choices,
        initial=PerfilManifestante.MUNICIPE,
        required=False,
    )

    # Dados do solicitante (para manifestações identificadas ou sigilosas)
    tipo_pessoa = forms.ChoiceField(
        label="Tipo de solicitante",
        choices=TipoPessoa.choices,
        initial=TipoPessoa.FISICA,
        required=False,
    )
    nome = forms.CharField(label="Nome completo ou razão social", required=False, max_length=200)
    cpf = forms.CharField(label="CPF", required=False, max_length=18)
    cnpj = forms.CharField(label="CNPJ", required=False, max_length=20)
    email = forms.EmailField(
        label="E-mail para acompanhamento",
        required=False,
        help_text="Enviaremos o protocolo e o código de acesso para este endereço.",
    )
    telefone = forms.CharField(label="Telefone ou WhatsApp (opcional)", required=False, max_length=30)
    solicitante_cep = forms.CharField(label="CEP do seu endereço (opcional)", required=False, max_length=9)
    solicitante_logradouro = forms.CharField(
        label="Seu logradouro / rua (opcional)", required=False, max_length=200
    )
    aceite_lgpd = forms.BooleanField(
        label="Li e concordo com o termo de tratamento de dados pessoais (LGPD)",
        required=False,
    )

    # Local da ocorrência (separado do endereço do solicitante: RF-POR-13 e RF-POR-16)
    local_cep = forms.CharField(label="CEP do local da ocorrência (opcional)", required=False, max_length=9)
    local_logradouro = forms.CharField(
        label="Logradouro da ocorrência (opcional)", required=False, max_length=200
    )
    local_complemento = forms.CharField(label="Número / complemento", required=False, max_length=120)
    local_referencia = forms.CharField(label="Ponto de referência", required=False, max_length=200)
    local_lat = forms.DecimalField(required=False, max_digits=9, decimal_places=6, widget=forms.HiddenInput)
    local_lng = forms.DecimalField(required=False, max_digits=9, decimal_places=6, widget=forms.HiddenInput)
    local_precisao_metros = forms.IntegerField(required=False, widget=forms.HiddenInput)
    captcha_token = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, orgao: Orgao, tipo_inicial: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.orgao = orgao
        self.fields["assunto"].queryset = Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).order_by(
            "nome"
        )
        if tipo_inicial and tipo_inicial in TipoManifestacao.values:
            self.fields["tipo"].initial = tipo_inicial

        # Campos dinâmicos configurados pelo órgão em E1 (RF-ADM-01)
        self.campos_dinamicos_chaves: list[str] = []
        self.campos_dinamicos_meta: list[dict[str, str]] = []
        campos_cfg = (
            CampoFormulario.todos_orgaos.filter(orgao=orgao, ativo=True, campo_legal_fixo=False)
            .prefetch_related("opcoes")
            .order_by("ordem", "id")
        )
        for campo_cfg in campos_cfg:
            nome_campo = f"dinamico__{campo_cfg.chave}"
            self.campos_dinamicos_chaves.append(nome_campo)
            self.campos_dinamicos_meta.append(
                {
                    "nome": nome_campo,
                    "condicao_assunto_id": str(campo_cfg.condicao_assunto_id or ""),
                    "condicao_tipo": campo_cfg.condicao_tipo_manifestacao or "",
                }
            )
            kwargs_campo = {
                "label": campo_cfg.rotulo,
                "required": False,
                "help_text": "",
            }
            if campo_cfg.tipo in ("select", "radio"):
                opcoes = [("", "Selecione")] + [
                    (op.valor, op.rotulo) for op in campo_cfg.opcoes.order_by("ordem", "id")
                ]
                self.fields[nome_campo] = forms.ChoiceField(choices=opcoes, **kwargs_campo)
            elif campo_cfg.tipo == "texto_longo":
                self.fields[nome_campo] = forms.CharField(
                    widget=forms.Textarea(attrs={"rows": 3}), **kwargs_campo
                )
            else:
                self.fields[nome_campo] = forms.CharField(**kwargs_campo)

    def extrair_valores_dinamicos(self) -> dict[str, object]:
        """Extrai apenas os campos dinâmicos preenchidos e com condição satisfeita."""
        valores: dict[str, object] = {}
        assunto_sel = self.cleaned_data.get("assunto")
        assunto_sel_id = str(assunto_sel.id) if assunto_sel is not None else ""
        tipo_sel = str(self.cleaned_data.get("tipo") or "")
        for meta in self.campos_dinamicos_meta:
            if meta["condicao_assunto_id"] and meta["condicao_assunto_id"] != assunto_sel_id:
                continue
            if meta["condicao_tipo"] and meta["condicao_tipo"] != tipo_sel:
                continue
            nome_campo = meta["nome"]
            valor = self.cleaned_data.get(nome_campo)
            if valor not in (None, ""):
                chave = nome_campo.removeprefix("dinamico__")
                valores[chave] = valor
        return valores


class FormularioConsultaProtocolo(forms.Form):
    """Formulário de consulta pública de manifestação por protocolo e código (RF-POR-04)."""

    protocolo = forms.CharField(
        label="Número do protocolo",
        max_length=20,
        help_text="Informe os 10 dígitos do protocolo (ex.: 2026000001).",
        error_messages={"required": "Informe o número do protocolo."},
    )
    codigo_acesso = forms.CharField(
        label="Código de acesso",
        max_length=12,
        help_text="Código de 8 caracteres exibido no comprovante de registro.",
        error_messages={"required": "Informe o código de acesso."},
    )


class FormularioComplementacao(forms.Form):
    """Formulário de envio de informações complementares pelo cidadão (RF-POR-05)."""

    protocolo = forms.CharField(widget=forms.HiddenInput)
    codigo_acesso = forms.CharField(widget=forms.HiddenInput)
    texto = forms.CharField(
        label="Complementação",
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Descreva os esclarecimentos solicitados pela ouvidoria.",
        error_messages={"required": "Informe o texto da complementação."},
    )


class FormularioRecursoLai(forms.Form):
    """Formulário de interposição de recurso LAI de 1ª ou 2ª instância pelo cidadão (RN-REC-01, 02)."""

    protocolo = forms.CharField(widget=forms.HiddenInput)
    codigo_acesso = forms.CharField(widget=forms.HiddenInput)
    justificativa = forms.CharField(
        label="Justificativa do recurso LAI",
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Explique os fundamentos para revisão da resposta ao pedido de acesso à informação.",
        error_messages={"required": "Informe a justificativa do recurso."},
    )
