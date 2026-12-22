from django.core.exceptions import ValidationError

OPCOES_POS_REGISTRO = ("nota_interna", "reclassificacao")


def validar_edicao_relato_registrado(registrada: bool) -> None:
    """Impede alterar o relato original após o registro e orienta usar nota ou reclassificação (RN-CFG-03)."""
    if registrada:
        raise ValidationError(
            "O conteúdo original de uma manifestação registrada é imutável e não pode ser editado. "
            "Registre uma nota interna ou uma reclassificação."
        )
