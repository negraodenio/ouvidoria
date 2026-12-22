from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied
from django.utils import timezone


def _preparar_orgao_e10():
    from django.contrib.auth import get_user_model

    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import (
        UF,
        Assunto,
        DispositivoTotp,
        Lotacao,
        Municipio,
        Orgao,
        OrgaoConfiguracao,
        Pessoa,
        TipoUnidade,
        Unidade,
    )
    from nucleo.permissoes import Papel

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Conselho E10",
        tipo="conselho",
        cnpj="88881111000177",
        municipio=municipio,
        slug="conselho-e10",
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, prazo_ouvidoria_dias=30, prazo_setor_dias=10)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    compliance = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Integridade", sigla="INT", tipo=TipoUnidade.INTERNA
    )
    assunto_geral = Assunto.todos_orgaos.create(
        orgao=orgao, nome="Conduta Interna", unidade_padrao=compliance
    )

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e10", email="ouv.e10@exemplo.gov.br", password="Senha!2026"
    )
    u_mem = User.objects.create_user(
        username="mem_e10", email="mem.e10@exemplo.gov.br", password="Senha!2026"
    )
    u_gestor = User.objects.create_user(
        username="gestor_e10", email="gestor.e10@exemplo.gov.br", password="Senha!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E10", email="ouv.e10@exemplo.gov.br", user=u_ouv)
    p_mem = Pessoa.objects.create(nome="Membro Comissão E10", email="mem.e10@exemplo.gov.br", user=u_mem)
    p_gestor = Pessoa.objects.create(nome="Gestor Fora E10", email="gestor.e10@exemplo.gov.br", user=u_gestor)

    hoje = timezone.localdate()
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=hoje
    )
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_mem, unidade=compliance, papel=Papel.RESPONDENTE, inicio=hoje
    )
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_gestor, unidade=ouvidoria, papel=Papel.GESTOR, inicio=hoje
    )

    return {
        "orgao": orgao,
        "cfg": cfg,
        "ouvidoria": ouvidoria,
        "compliance": compliance,
        "assunto_geral": assunto_geral,
        "u_ouv": u_ouv,
        "p_ouv": p_ouv,
        "u_mem": u_mem,
        "p_mem": p_mem,
        "u_gestor": u_gestor,
        "p_gestor": p_gestor,
    }


@pytest.mark.django_db
def test_rn_den_01_02_rf_den_03_04_e_rf_rel_05_denuncias_e_integridade():
    """RN-DEN-01, RN-DEN-02, RF-DEN-03, RF-DEN-04 e RF-REL-05."""
    from denuncias.models import CategoriaDenuncia, CriticidadeDenuncia, DecisaoApuracao
    from denuncias.servicos import (
        abrir_apuracao_para_ator,
        adicionar_anexo_apuracao,
        ativar_canal_assedio,
        atribuir_denuncia_comissao,
        calcular_indicadores_integridade,
        concluir_apuracao,
        devolver_apuracao_esclarecimentos,
        obter_visao_relato_para_ator,
        pseudonimizar_denuncia,
    )
    from manifestacoes.models import Anexo, OrigemAnexo
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import AcaoAuditoria, Assunto, Auditoria

    ctx = _preparar_orgao_e10()
    orgao = ctx["orgao"]

    # RF-DEN-04: ativação do modelo pronto de canal de assédio e discriminação
    ativacao = ativar_canal_assedio(orgao, responsavel=ctx["p_ouv"])
    comissao = ativacao["comissao"]
    assert Assunto.todos_orgaos.filter(orgao=orgao, nome__icontains="Assédio").exists()
    assert ativacao["categorias_criadas"] >= 2

    from denuncias.servicos import adicionar_membro_comissao

    adicionar_membro_comissao(orgao, comissao, ctx["p_mem"], papel_comissao="presidente")

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="denuncia",
        assunto=ctx["assunto_geral"],
        identificacao="identificada",
        descricao="Eu, João da Silva (CPF 529.982.247-25), presenciei assédio moral no setor.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "João da Silva",
            "cpf": "52998224725",
            "email": "joao.e10@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    manif = reg.manifestacao
    Anexo.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        storage_path="orgaos/1/prova_original.pdf",
        nome_original="prova_original.pdf",
        mime_detectado="application/pdf",
        tamanho_bytes=1024,
        origem=OrigemAnexo.CIDADAO,
    )

    apuracao = atribuir_denuncia_comissao(
        orgao=orgao,
        manifestacao=manif,
        comissao=comissao,
        categoria=CategoriaDenuncia.ASSEDIO_MORAL,
        criticidade=CriticidadeDenuncia.ALTA,
        responsavel=ctx["p_ouv"],
    )

    # RN-DEN-01: gestor fora da comissão tem acesso negado e auditado
    with pytest.raises(PermissionDenied):
        abrir_apuracao_para_ator(orgao, apuracao, ctx["u_gestor"], ctx["p_gestor"])
    assert Auditoria.todos_orgaos.filter(
        orgao=orgao,
        acao=AcaoAuditoria.ACESSO_NEGADO,
        entidade="apuracao_denuncia",
        entidade_id=str(apuracao.id),
    ).exists()

    # Membro da comissão e ouvidor acessam normalmente
    assert abrir_apuracao_para_ator(orgao, apuracao, ctx["u_mem"], ctx["p_mem"]).id == apuracao.id

    # RN-DEN-02: pseudonimização e ocultação de anexos originais para área/ente externo
    pseudonimizar_denuncia(
        orgao,
        manif,
        texto_editado="Relato de assédio moral no setor, sem identificação do denunciante.",
        autor_pessoa=ctx["p_ouv"],
        ocultar_anexos=True,
    )
    visao_area = obter_visao_relato_para_ator(orgao, manif, ctx["u_mem"], ctx["p_mem"])
    assert "João da Silva" not in visao_area["texto"]
    assert "sem identificação do denunciante" in visao_area["texto"]
    assert visao_area["anexos_visiveis"] == []

    visao_ouv = obter_visao_relato_para_ator(orgao, manif, ctx["u_ouv"], ctx["p_ouv"])
    assert "João da Silva" in visao_ouv["texto"]
    assert len(visao_ouv["anexos_visiveis"]) == 1

    # RF-DEN-03: devolução para esclarecimentos, anexo da comissão, parecer e decisão procedente
    devolver_apuracao_esclarecimentos(orgao, apuracao, ctx["p_mem"], motivo="Informar data aproximada.")
    adicionar_anexo_apuracao(
        orgao,
        apuracao,
        autor=ctx["p_mem"],
        nome_original="relatorio_comissao.pdf",
        storage_path="orgaos/1/apuracoes/relatorio_comissao.pdf",
        mime_detectado="application/pdf",
        tamanho_bytes=2048,
    )
    concluir_apuracao(
        orgao,
        apuracao,
        autor=ctx["p_mem"],
        parecer_final="Fatos confirmados por oitivas.",
        decisao_final=DecisaoApuracao.PROCEDENTE,
    )

    # RF-REL-05: indicadores de integridade batem com consulta de referência
    ind = calcular_indicadores_integridade(orgao)
    assert ind["total"] == 1
    assert ind["procedentes"] == 1
    assert ind["improcedentes"] == 0
    assert ind["em_apuracao"] == 0
    assert ind["por_categoria"][CategoriaDenuncia.ASSEDIO_MORAL] == 1
    assert ind["tempo_medio_horas"] >= 0


@pytest.mark.django_db
def test_rf_vin_01_02_e_rf_bpm_01_grafo_sugestoes_e_bpmn():
    """RF-VIN-01, RF-VIN-02 e RF-BPM-01."""
    from denuncias.servicos_bpmn import gerar_bpmn_xml_orgao
    from manifestacoes.models import Manifestacao, OrigemVinculo, TipoVinculo, VinculoManifestacao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import vincular_manifestacoes
    from manifestacoes.servicos_vinculos import (
        confirmar_vinculo_sugerido,
        construir_grafo_vinculos,
        sugerir_vinculos_manifestacao,
    )

    ctx = _preparar_orgao_e10()
    orgao = ctx["orgao"]

    r1 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_geral"],
        identificacao="anonima",
        descricao="Ocorrência na Rua das Flores, 100.",
        local_complemento="Rua das Flores, 100",
    )
    r2 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_geral"],
        identificacao="anonima",
        descricao="Mesmo problema na Rua das Flores, 100.",
        local_complemento="Rua das Flores, 100",
    )
    r3 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_geral"],
        identificacao="anonima",
        descricao="Outro relato relacionado.",
    )
    # Manifestação antiga (>90 dias) no mesmo endereço não deve entrar na sugestão
    m_antiga = Manifestacao.todos_orgaos.create(
        orgao=orgao,
        protocolo="2025000099",
        codigo_acesso_hash="h99",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=ctx["assunto_geral"],
        identificacao="anonima",
        descricao="Ocorrência antiga fora da janela de 90 dias.",
        local_complemento="Rua das Flores, 100",
        prazo_final=timezone.localdate() + timedelta(days=30),
        criado_em=timezone.now() - timedelta(days=95),
    )

    # RF-VIN-02: r2 aparece como sugestão em <=90 dias; m_antiga (>90 dias) fica de fora
    sugestoes = sugerir_vinculos_manifestacao(orgao, r1.manifestacao)
    ids_sugeridos = {s["manifestacao"].id for s in sugestoes}
    assert r2.manifestacao.id in ids_sugeridos
    assert m_antiga.id not in ids_sugeridos
    assert not VinculoManifestacao.todos_orgaos.filter(
        orgao=orgao, origem=r1.manifestacao, destino=r2.manifestacao
    ).exists()

    vinc = confirmar_vinculo_sugerido(
        orgao, r1.manifestacao, r2.manifestacao, TipoVinculo.MESMO_FATO, ctx["p_ouv"]
    )
    assert vinc.origem_vinculo == OrigemVinculo.SUGERIDO

    # Vínculo de segundo nível (r2 <-> r3)
    vincular_manifestacoes(
        orgao, r2.manifestacao, r3.manifestacao, tipo=TipoVinculo.DESDOBRAMENTO, criado_por=ctx["p_ouv"]
    )

    # RF-VIN-01: grafo de vínculos alcança segundo nível e fornece lista textual equivalente
    grafo = construir_grafo_vinculos(orgao, r1.manifestacao, profundidade=2)
    ids_nos = {n["id"] for n in grafo["nos"]}
    assert {r1.manifestacao.id, r2.manifestacao.id, r3.manifestacao.id}.issubset(ids_nos)
    assert len(grafo["lista_textual"]) >= 2

    # RF-BPM-01: diagrama BPMN 2.0 reflete mudança de prazo do setor
    xml_antes = gerar_bpmn_xml_orgao(orgao)
    assert "<bpmn:definitions" in xml_antes
    assert "Integridade (10 dias)" in xml_antes

    ctx["cfg"].prazo_setor_dias = 25
    ctx["cfg"].save(update_fields=["prazo_setor_dias"])
    xml_depois = gerar_bpmn_xml_orgao(orgao)
    assert "Integridade (25 dias)" in xml_depois
