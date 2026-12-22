import pytest
from django.db import IntegrityError, connection, transaction


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e7():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, exceção JSON autorizada e comentários E7."""
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Municipio, Orgao
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )
    from whatsapp.models import ConversaWhatsapp, MensagemWhatsapp

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E7 A", tipo="prefeitura", cnpj="33339999000111", municipio=municipio, slug="org-e7-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E7 B", tipo="prefeitura", cnpj="44448888000122", municipio=municipio, slug="org-e7-b"
    )

    conv_a = ConversaWhatsapp.todos_orgaos.create(
        orgao=orgao_a, telefone="5511999990001", estado="menu", ano_mes="2026-12"
    )
    conv_b = ConversaWhatsapp.todos_orgaos.create(
        orgao=orgao_b, telefone="5511999990002", estado="menu", ano_mes="2026-12"
    )
    MensagemWhatsapp.todos_orgaos.create(orgao=orgao_a, conversa=conv_a, direcao="entrada", conteudo="Oi A")
    MensagemWhatsapp.todos_orgaos.create(orgao=orgao_b, conversa=conv_b, direcao="entrada", conteudo="Oi B")

    with contexto_orgao(orgao_a.id):
        assert list(ConversaWhatsapp.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(MensagemWhatsapp.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        for tabela in ("conversas_whatsapp", "mensagens_whatsapp"):
            cursor.execute(f"SELECT DISTINCT orgao_id FROM public.{tabela}")
            assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        ConversaWhatsapp.todos_orgaos.create(orgao=orgao_a, telefone="   ", estado="menu", ano_mes="2026-12")

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
