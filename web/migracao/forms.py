from django import forms


class FormularioImportarCsv(forms.Form):
    """Upload de arquivo CSV legado para importação em lote (RF-MIG-01)."""

    arquivo_csv = forms.FileField(
        label="Arquivo CSV de manifestações",
        help_text="Colunas esperadas: data;tipo;assunto;descricao (UTF-8 ou Latin-1).",
    )


class FormularioExportarTitular(forms.Form):
    """Formulário para atender pedido de acesso aos dados do titular LGPD (RNF-CON-01)."""

    identificador = forms.CharField(
        label="CPF ou e-mail do titular",
        max_length=254,
        help_text="Informe o CPF (11 dígitos) ou e-mail exato do cidadão neste órgão.",
    )
