from django import forms


class FormularioExemplo(forms.Form):
    """Usado só no catálogo de componentes, para mostrar o campo nos estados normal e com erro."""

    nome = forms.CharField(label="Nome completo", help_text="Como está no documento.")
    email = forms.EmailField(label="E-mail", required=False)


class FormularioLogin(forms.Form):
    """Formulário de autenticação da equipe do órgão."""

    identificador = forms.CharField(label="E-mail ou usuário")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)
    orgao = forms.CharField(label="Código do órgão", required=False)


class FormularioTotp(forms.Form):
    """Formulário de confirmação ou verificação do segundo fator."""

    codigo = forms.CharField(
        label="Código do autenticador ou de recuperação",
        help_text="Informe os 6 dígitos do aplicativo ou um código de recuperação.",
    )


class FormularioSolicitarRedefinicaoSenha(forms.Form):
    """Solicitação de link de redefinição para o e-mail cadastrado."""

    email = forms.EmailField(label="E-mail cadastrado")


class FormularioRedefinirSenha(forms.Form):
    """Definição de nova senha por link temporário de uso único."""

    nova_senha = forms.CharField(label="Nova senha", widget=forms.PasswordInput)
    confirmacao_senha = forms.CharField(label="Confirmar nova senha", widget=forms.PasswordInput)

    def clean(self):
        dados = super().clean()
        nova = dados.get("nova_senha")
        conf = dados.get("confirmacao_senha")
        if nova and conf and nova != conf:
            self.add_error("confirmacao_senha", "As senhas informadas não conferem.")
        return dados
