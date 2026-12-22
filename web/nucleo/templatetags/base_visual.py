from django import template

register = template.Library()


@register.filter
def com_aria(campo):
    """Renderiza o widget com ajuda e erro ligados por aria-describedby e aria-invalid quando houver erro."""
    id_ = campo.id_for_label
    descritores = []
    if campo.help_text:
        descritores.append(f"{id_}-ajuda")
    attrs = {}
    if campo.errors:
        descritores.append(f"{id_}-erro")
        attrs["aria-invalid"] = "true"
    if descritores:
        attrs["aria-describedby"] = " ".join(descritores)
    if campo.field.required:
        attrs["aria-required"] = "true"
    return campo.as_widget(attrs=attrs)
