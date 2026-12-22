import pytest
from django.contrib.auth import get_user_model
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone

from manifestacoes.models import (
    AcessoDadoPessoal,
    AcessoEncaminhamento,
    CienciaManifestacao,
    Encaminhamento,
    Manifestacao,
    MensagemInterna,
    ModeloResposta,
    Resposta,
    TipoResposta,
    TipoVinculo,
    VersaoPseudonimizada,
    VinculoManifestacao,
)
from nucleo.contexto import contexto_orgao
from nucleo.models import UF, Assunto, Municipio, Orgao, Pessoa, TipoUnidade, Unidade
from nucleo.verificacoes_schema import (
    listar_colunas_json_nao_autorizadas,
    listar_objetos_sem_comentario,
)


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e3():
    """RN-ACE-01, RN-ATE-01, RN-ATE-12, RNF-DAD-02: RLS, constraints SQL e comentários nas 9 tabelas da E3."""
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E3 A", tipo="prefeitura", cnpj="66666666000166", municipio=municipio, slug="orgao-e3-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E3 B", tipo="prefeitura", cnpj="77777777000177", municipio=municipio, slug="orgao-e3-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Obras A")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Obras B")
    unid_a = Unidade.todos_orgaos.create(
        orgao=orgao_a, nome="Obras A", sigla="OBRA", tipo=TipoUnidade.INTERNA
    )
    unid_b = Unidade.todos_orgaos.create(
        orgao=orgao_b, nome="Obras B", sigla="OBRB", tipo=TipoUnidade.INTERNA
    )

    User = get_user_model()
    user_a = User.objects.create_user(
        username="u_rls_a", email="ua@exemplo.gov.br", password="SenhaForte!2026"
    )
    pessoa_a = Pessoa.objects.create(nome="Pessoa A", email="ua@exemplo.gov.br", user=user_a)
    user_b = User.objects.create_user(
        username="u_rls_b", email="ub@exemplo.gov.br", password="SenhaForte!2026"
    )
    pessoa_b = Pessoa.objects.create(nome="Pessoa B", email="ub@exemplo.gov.br", user=user_b)

    manif_a1 = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000001",
        codigo_acesso_hash="h1",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="A1",
        prazo_final=timezone.localdate(),
    )
    manif_a2 = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000002",
        codigo_acesso_hash="h2",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="A2",
        prazo_final=timezone.localdate(),
    )
    manif_b1 = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000001",
        codigo_acesso_hash="h3",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="anonima",
        descricao="B1",
        prazo_final=timezone.localdate(),
    )
    manif_b2 = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000002",
        codigo_acesso_hash="h4",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="anonima",
        descricao="B2",
        prazo_final=timezone.localdate(),
    )

    enc_a = Encaminhamento.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a1,
        de_pessoa=pessoa_a,
        para_unidade=unid_a,
        despacho="Despacho A",
        prazo_final=timezone.localdate(),
    )
    enc_b = Encaminhamento.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b1,
        de_pessoa=pessoa_b,
        para_unidade=unid_b,
        despacho="Despacho B",
        prazo_final=timezone.localdate(),
    )
    AcessoEncaminhamento.todos_orgaos.create(
        orgao=orgao_a, encaminhamento=enc_a, token_hash="tok_a", expira_em=timezone.now()
    )
    AcessoEncaminhamento.todos_orgaos.create(
        orgao=orgao_b, encaminhamento=enc_b, token_hash="tok_b", expira_em=timezone.now()
    )
    Resposta.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a1,
        tipo=TipoResposta.CONCLUSIVA,
        texto="Resp A",
        autor_pessoa=pessoa_a,
    )
    Resposta.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b1,
        tipo=TipoResposta.CONCLUSIVA,
        texto="Resp B",
        autor_pessoa=pessoa_b,
    )
    ModeloResposta.todos_orgaos.create(orgao=orgao_a, titulo="Mod A", corpo="Corpo A")
    ModeloResposta.todos_orgaos.create(orgao=orgao_b, titulo="Mod B", corpo="Corpo B")
    MensagemInterna.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif_a1, de_pessoa=pessoa_a, texto="Msg A"
    )
    MensagemInterna.todos_orgaos.create(
        orgao=orgao_b, manifestacao=manif_b1, de_pessoa=pessoa_b, texto="Msg B"
    )
    VinculoManifestacao.todos_orgaos.create(
        orgao=orgao_a,
        origem=manif_a1,
        destino=manif_a2,
        tipo=TipoVinculo.MESMO_FATO,
        criado_por=pessoa_a,
    )
    VinculoManifestacao.todos_orgaos.create(
        orgao=orgao_b,
        origem=manif_b1,
        destino=manif_b2,
        tipo=TipoVinculo.MESMO_FATO,
        criado_por=pessoa_b,
    )
    CienciaManifestacao.todos_orgaos.create(orgao=orgao_a, manifestacao=manif_a1, pessoa=pessoa_a)
    CienciaManifestacao.todos_orgaos.create(orgao=orgao_b, manifestacao=manif_b1, pessoa=pessoa_b)
    acesso_dp_a = AcessoDadoPessoal.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif_a1, pessoa=pessoa_a, user=user_a, motivo="Contato A"
    )
    AcessoDadoPessoal.todos_orgaos.create(
        orgao=orgao_b, manifestacao=manif_b1, pessoa=pessoa_b, user=user_b, motivo="Contato B"
    )
    VersaoPseudonimizada.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif_a1, texto_editado="Pseudo A", autor_pessoa=pessoa_a
    )
    VersaoPseudonimizada.todos_orgaos.create(
        orgao=orgao_b, manifestacao=manif_b1, texto_editado="Pseudo B", autor_pessoa=pessoa_b
    )

    with contexto_orgao(orgao_a.id):
        for model in (
            Encaminhamento,
            AcessoEncaminhamento,
            Resposta,
            ModeloResposta,
            MensagemInterna,
            VinculoManifestacao,
            CienciaManifestacao,
            AcessoDadoPessoal,
            VersaoPseudonimizada,
        ):
            assert model.objects.count() == 1
            assert model.objects.first().orgao_id == orgao_a.id

    tabelas = (
        "encaminhamentos",
        "acessos_encaminhamento",
        "respostas",
        "modelos_resposta",
        "mensagens_internas",
        "vinculos",
        "ciencias_manifestacao",
        "acessos_dados_pessoais",
        "versoes_pseudonimizadas",
    )
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        for tabela in tabelas:
            cursor.execute(f"SELECT DISTINCT orgao_id FROM public.{tabela}")
            assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    # Constraints SQL de integridade
    with pytest.raises(IntegrityError), transaction.atomic():
        Manifestacao.todos_orgaos.create(
            orgao=orgao_a,
            protocolo="2026000098",
            codigo_acesso_hash="hx",
            fluxo="ouvidoria",
            tipo="reclamacao",
            assunto=assunto_a,
            identificacao="anonima",
            descricao="Status inválido",
            status="estado_inexistente",
            prazo_final=timezone.localdate(),
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        Encaminhamento.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=manif_a1,
            de_pessoa=pessoa_a,
            para_unidade=unid_a,
            despacho="   ",
            prazo_final=timezone.localdate(),
        )

    with pytest.raises(IntegrityError), transaction.atomic():
        VinculoManifestacao.todos_orgaos.create(
            orgao=orgao_a,
            origem=manif_a1,
            destino=manif_a1,
            tipo=TipoVinculo.MESMO_FATO,
            criado_por=pessoa_a,
        )

    with pytest.raises(DatabaseError), transaction.atomic():
        AcessoDadoPessoal.todos_orgaos.filter(id=acesso_dp_a.id).update(motivo="Alterado")

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
