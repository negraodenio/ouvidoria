from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from manifestacoes.models import Manifestacao
from notificacoes.models import (
    CanalNotificacao,
    EventoNotificacao,
    Notificacao,
    PesquisaSatisfacao,
    TemplateNotificacao,
    TentativaNotificacao,
)
from nucleo.contexto import contexto_orgao
from nucleo.models import UF, Assunto, Municipio, Orgao
from nucleo.verificacoes_schema import (
    listar_colunas_json_nao_autorizadas,
    listar_objetos_sem_comentario,
)


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e5():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, constraints SQL e comentários nas tabelas E5."""
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E5 A", tipo="prefeitura", cnpj="33334444000111", municipio=municipio, slug="org-e5-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E5 B", tipo="prefeitura", cnpj="44445555000122", municipio=municipio, slug="org-e5-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="A")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="B")

    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000011",
        codigo_acesso_hash="h1",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="identificada",
        descricao="Descrição A",
        prazo_final=hoje + timedelta(days=30),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000011",
        codigo_acesso_hash="h2",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="identificada",
        descricao="Descrição B",
        prazo_final=hoje + timedelta(days=30),
    )

    TemplateNotificacao.todos_orgaos.create(
        orgao=orgao_a,
        evento=EventoNotificacao.REGISTRO,
        canal=CanalNotificacao.EMAIL,
        assunto="A {protocolo}",
        corpo="Corpo A {link_protocolo}",
    )
    TemplateNotificacao.todos_orgaos.create(
        orgao=orgao_b,
        evento=EventoNotificacao.REGISTRO,
        canal=CanalNotificacao.EMAIL,
        assunto="B {protocolo}",
        corpo="Corpo B {link_protocolo}",
    )

    notif_a = Notificacao.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a,
        canal=CanalNotificacao.EMAIL,
        evento=EventoNotificacao.REGISTRO,
        destino="a@exemplo.com",
        assunto="A",
        corpo="Corpo A",
    )
    notif_b = Notificacao.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b,
        canal=CanalNotificacao.EMAIL,
        evento=EventoNotificacao.REGISTRO,
        destino="b@exemplo.com",
        assunto="B",
        corpo="Corpo B",
    )

    TentativaNotificacao.todos_orgaos.create(
        orgao=orgao_a, notificacao=notif_a, numero_tentativa=1, sucesso=True
    )
    TentativaNotificacao.todos_orgaos.create(
        orgao=orgao_b, notificacao=notif_b, numero_tentativa=1, sucesso=False, erro="Erro B"
    )

    PesquisaSatisfacao.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif_a, token_hash="hash-a-" + "0" * 57, nota=5, resolvido=True
    )
    PesquisaSatisfacao.todos_orgaos.create(
        orgao=orgao_b, manifestacao=manif_b, token_hash="hash-b-" + "0" * 57, nota=4, resolvido=True
    )

    with contexto_orgao(orgao_a.id):
        assert list(TemplateNotificacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(Notificacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(TentativaNotificacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(PesquisaSatisfacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        for tabela in (
            "templates_notificacao",
            "notificacoes",
            "tentativas_notificacao",
            "pesquisas_satisfacao",
        ):
            cursor.execute(f"SELECT DISTINCT orgao_id FROM public.{tabela}")
            assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        PesquisaSatisfacao.todos_orgaos.create(
            orgao=orgao_a, manifestacao=manif_b, token_hash="hash-invalido-" + "0" * 50, nota=6
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        Notificacao.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=manif_a,
            canal=CanalNotificacao.EMAIL,
            evento=EventoNotificacao.ANDAMENTO,
            destino="a@exemplo.com",
            corpo="Teste",
            max_tentativas=0,
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
