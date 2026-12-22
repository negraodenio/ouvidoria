from django import forms

from notificacoes.models import CanalNotificacao, EventoNotificacao


class FormularioPesquisaSatisfacao(forms.Form):
    """Formulário público acessível para avaliação pós-resposta conclusiva (RF-NOT-04)."""

    nota = forms.ChoiceField(
        label="Nota geral do atendimento",
        choices=[
            ("5", "5 — Muito satisfeito(a)"),
            ("4", "4 — Satisfeito(a)"),
            ("3", "3 — Regular"),
            ("2", "2 — Insatisfeito(a)"),
            ("1", "1 — Muito insatisfeito(a)"),
        ],
    )
    resolvido = forms.ChoiceField(
        label="Sua demanda foi resolvida?",
        choices=[
            ("sim", "Sim, minha demanda foi resolvida"),
            ("nao", "Não, minha demanda não foi resolvida"),
        ],
    )
    comentario = forms.CharField(
        label="Comentário adicional (opcional)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Compartilhe sugestões para aprimorar o atendimento da ouvidoria.",
    )


class FormularioTemplateNotificacao(forms.Form):
    """Formulário para personalização de modelos de notificação por órgão (RF-NOT-01)."""

    evento = forms.ChoiceField(
        label="Evento visível ao cidadão",
        choices=EventoNotificacao.choices,
    )
    canal = forms.ChoiceField(
        label="Canal de envio",
        choices=CanalNotificacao.choices,
    )
    assunto = forms.CharField(
        label="Assunto do e-mail",
        max_length=200,
        required=False,
        help_text="Aceita {orgao}, {protocolo} e {prazo}. Opcional para mensagens SMS.",
    )
    corpo = forms.CharField(
        label="Texto da notificação",
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text=(
            "Variáveis disponíveis: {nome}, {protocolo}, {codigo_acesso}, "
            "{link_protocolo}, {link_pesquisa}, {prazo}, {orgao} e {texto}."
        ),
    )
    situacao = forms.ChoiceField(
        label="Situação do modelo",
        choices=[
            ("ativo", "Ativo (utilizado nos próximos disparos)"),
            ("inativo", "Inativo (usar texto padrão do sistema)"),
        ],
        initial="ativo",
    )
