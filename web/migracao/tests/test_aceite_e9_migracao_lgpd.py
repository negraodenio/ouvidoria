import io
import zipfile
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone


def _preparar_orgao_e9():
    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import (
        UF,
        Assunto,
        Municipio,
        Orgao,
        OrgaoConfiguracao,
        Pessoa,
        TipoUnidade,
        Unidade,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura E9",
        tipo="prefeitura",
        cnpj="99887766000144",
        municipio=municipio,
        slug="pref-e9",
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, retencao_dados_meses=24)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD E9.", ativo=True)
    Unidade.todos_orgaos.create(orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública")
    admin_pessoa = Pessoa.objects.create(nome="Admin E9", email="admin.e9@exemplo.gov.br")
    return {"orgao": orgao, "cfg": cfg, "assunto": assunto, "admin_pessoa": admin_pessoa}


@pytest.mark.django_db
def test_rf_mig_01_importacao_csv_lote_com_relatorio_de_linhas_recusadas():
    """RF-MIG-01: CSV importa linhas válidas preservando data e lista linhas recusadas com motivo."""
    from manifestacoes.models import Manifestacao
    from migracao.models import LinhaImportacaoRecusada
    from migracao.servicos_importacao import (
        exportar_relatorio_recusadas_csv,
        importar_manifestacoes_csv,
    )

    ctx = _preparar_orgao_e9()
    orgao = ctx["orgao"]

    csv_conteudo = (
        "data;tipo;assunto;descricao;canal;nome_solicitante;email_solicitante\n"
        "2025-10-15;reclamacao;Iluminação Pública;Poste apagado na rua A.;web;Joana Alves;joana@exemplo.com\n"
        ";reclamacao;Iluminação Pública;Linha sem data deve ser recusada.;web;;\n"
        "2026-01-10;pedido_informacao;Transparência;Solicito balancete 2025.;presencial;"
        "Carlos Dias;carlos@exemplo.com\n"
        "2026-02-01;tipo_inexistente;Saúde;Linha com tipo inválido.;web;;\n"
    ).encode()

    lote = importar_manifestacoes_csv(orgao, ctx["admin_pessoa"], csv_conteudo, "legado_2025.csv")
    assert lote.total_linhas == 4
    assert lote.importadas == 2
    assert lote.recusadas == 2

    manif_hist = Manifestacao.todos_orgaos.get(orgao=orgao, descricao="Poste apagado na rua A.")
    assert manif_hist.criado_em.date().isoformat() == "2025-10-15"

    recusadas = list(LinhaImportacaoRecusada.todos_orgaos.filter(lote=lote).order_by("numero_linha"))
    assert len(recusadas) == 2
    assert recusadas[0].numero_linha == 3
    assert "data" in recusadas[0].motivo.lower()
    assert recusadas[1].numero_linha == 5
    assert "tipo" in recusadas[1].motivo.lower()

    relatorio_csv = exportar_relatorio_recusadas_csv(lote).decode("utf-8-sig")
    assert "Linha;Motivo" in relatorio_csv
    assert "data" in relatorio_csv.lower()


@pytest.mark.django_db
def test_rnf_con_01_e_02_lgpd_titular_e_anonimizacao_com_estatistica_preservada():
    """RNF-CON-01 e RNF-CON-02: exporta dados do titular e anonimiza mantendo estatísticas."""
    from manifestacoes.models import Solicitante, SolicitanteContato
    from manifestacoes.servicos import registrar_manifestacao
    from migracao.servicos_lgpd import anonimizar_dados_retencao, exportar_dados_titular
    from relatorios.servicos_analiticos import (
        atualizar_camada_analitica,
        calcular_indicadores_painel,
    )

    ctx = _preparar_orgao_e9()
    orgao = ctx["orgao"]
    assunto = ctx["assunto"]

    dados_joana = {
        "tipo_pessoa": "fisica",
        "nome": "Joana Titular",
        "cpf": "52998224725",
        "email": "joana.titular@exemplo.com",
        "contatos": [{"tipo": "telefone", "valor": "11977776666"}],
        "aceite_lgpd": True,
    }
    regs_joana = [
        registrar_manifestacao(
            orgao=orgao,
            tipo="reclamacao",
            assunto=assunto,
            identificacao="identificada",
            descricao=f"Demanda {i} da Joana.",
            dados_solicitante=dados_joana,
        )
        for i in range(1, 4)
    ]
    registrar_manifestacao(
        orgao=orgao,
        tipo="elogio",
        assunto=assunto,
        identificacao="identificada",
        descricao="Demanda de outro cidadão.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Marcos Terceiro",
            "cpf": "11144477735",
            "email": "marcos@exemplo.com",
            "aceite_lgpd": True,
        },
    )

    # RNF-CON-01: exportação de dados do titular contém exatamente as 3 de Joana e nada de Marcos
    pacote = exportar_dados_titular(orgao, "52998224725")
    assert pacote["titular"]["nome"] == "Joana Titular"
    assert len(pacote["manifestacoes"]) == 3
    assert all("Joana" in m["descricao"] for m in pacote["manifestacoes"])
    assert "Marcos Terceiro" not in str(pacote)
    assert "marcos@exemplo.com" not in str(pacote)

    # Atualiza analítico antes de rodar retenção
    atualizar_camada_analitica()
    ind_antes = calcular_indicadores_painel(orgao, {"ano": timezone.localdate().year})
    assert ind_antes["resumo"]["total"] == 4

    # Simula corte futuro além de retencao_dados_meses=24 para os registros de Joana
    referencia_futura = timezone.localdate() + timedelta(days=365 * 3)
    res_ret = anonimizar_dados_retencao(orgao, referencia=referencia_futura)
    assert res_ret["solicitantes_anonimizados"] == 2

    sol_joana = Solicitante.todos_orgaos.get(id=regs_joana[0].manifestacao.solicitante_id)
    assert sol_joana.nome == "Titular anonimizado"
    assert sol_joana.email == ""
    assert sol_joana.cpf_cifrado == ""
    assert not SolicitanteContato.todos_orgaos.filter(solicitante=sol_joana).exists()

    # RNF-CON-02: estatísticas analíticas permanecem exatamente iguais após anonimização
    ind_depois = calcular_indicadores_painel(orgao, {"ano": timezone.localdate().year})
    assert ind_depois["resumo"]["total"] == ind_antes["resumo"]["total"] == 4


@pytest.mark.django_db
def test_rf_mig_02_e_rn_mig_03_exportacao_e_exclusao_comprovada_com_termo():
    """RF-MIG-02 e RN-MIG-03: exclusão exige exportação confirmada, apaga tudo do órgão e gera termo PDF."""
    from manifestacoes.models import Manifestacao, Solicitante, Tramite
    from manifestacoes.servicos import registrar_manifestacao
    from migracao.servicos_encerramento import (
        confirmar_exportacao_orgao,
        executar_exclusao_comprovada_orgao,
    )
    from notificacoes.models import Notificacao
    from nucleo.models import Orgao

    ctx = _preparar_orgao_e9()
    orgao = ctx["orgao"]
    registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto"],
        identificacao="identificada",
        descricao="Registro antes do encerramento contratual.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadao Encerramento",
            "cpf": "52998224725",
            "email": "enc@exemplo.com",
            "aceite_lgpd": True,
        },
    )

    with pytest.raises(ValidationError):
        executar_exclusao_comprovada_orgao(orgao, ctx["admin_pessoa"], protocolo_id=999999)

    protocolo_dev, zip_bytes = confirmar_exportacao_orgao(orgao, ctx["admin_pessoa"])
    assert protocolo_dev.exportacao_confirmada_em is not None
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert {"manifesto.json", "manifestacoes.csv", "tramites.csv", "auditoria.csv"} <= set(zf.namelist())

    protocolo_excl, termo_pdf = executar_exclusao_comprovada_orgao(
        orgao, ctx["admin_pessoa"], protocolo_id=protocolo_dev.id
    )
    assert protocolo_excl.exclusao_executada_em is not None
    assert protocolo_excl.total_manifestacoes_excluidas == 1
    assert protocolo_excl.total_solicitantes_excluidos == 1
    assert termo_pdf.startswith(b"%PDF-1.4")
    assert not Manifestacao.todos_orgaos.filter(orgao=orgao).exists()
    assert not Tramite.todos_orgaos.filter(orgao=orgao).exists()
    assert not Solicitante.todos_orgaos.filter(orgao=orgao).exists()
    assert not Notificacao.todos_orgaos.filter(orgao=orgao).exists()
    assert Orgao.todos_orgaos.get(id=orgao.id).ativo is False
