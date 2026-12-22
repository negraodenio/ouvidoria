import re

_REGEX_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_REGEX_CNPJ = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_REGEX_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_REGEX_TELEFONE = re.compile(r"\b(?:\+55\s?)?(?:\(?\d{2}\)?\s?)?\d{4,5}-?\d{4}\b")


def mascarar_dados_pessoais(texto: str) -> str:
    """Mascara CPF, CNPJ, e-mail e telefone antes de enviar ao modelo externo (RNF-IA-03)."""
    saida = str(texto or "")
    saida = _REGEX_CNPJ.sub("[CNPJ]", saida)
    saida = _REGEX_CPF.sub("[CPF]", saida)
    saida = _REGEX_EMAIL.sub("[EMAIL]", saida)
    saida = _REGEX_TELEFONE.sub("[TELEFONE]", saida)
    return saida
