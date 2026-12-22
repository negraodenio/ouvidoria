import io
import zipfile
from datetime import timedelta

import pytest
from django.db import connection
from django.test import Client
from django.utils import timezone


def _montar_cenario_vila_esperanca():
    from django.contrib.auth import get_user_model

    from manifestacoes.models import (
        CanalManifestacao,
        Manifestacao,
        TermoLgpdVersao,
    )
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from notificacoes.servicos_pesquisa import responder_pesquisa_satisfacao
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
    from nucleo.servicos_endereco import buscar_ou_criar_endereco
    from relatorios.servicos_analiticos import atualizar_camada_analitica

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "Vila Esperança"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura de Vila Esperança",
        tipo="prefeitura",
        cnpj="77889900000144",
        municipio=municipio,
        slug="vila-esperanca",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA
    )
    saude = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Saúde", sigla="SAU", tipo=TipoUnidade.INTERNA
    )
    a_iluminacao = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública")
    a_atendimento = Assunto.todos_orgaos.create(orgao=orgao, nome="Atendimento em UBS")
    a_assedio = Assunto.todos_orgaos.create(orgao=orgao, nome="Conduta Funcional")

    def stub_cep_centro(_cep):
        return {
            "cep": "01001000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "Vila Esperança",
            "bairro": "Centro",
            "logradouro": "Praça Central",
            "lat": "-23.5503",
            "lng": "-46.6342",
        }

    def stub_cep_jardim(_cep):
        return {
            "cep": "01002000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "Vila Esperança",
            "bairro": "Jardim Esperança",
            "logradouro": "Rua das Palmeiras",
            "lat": "-23.5600",
            "lng": "-46.6400",
        }

    end_centro = buscar_ou_criar_endereco("01001000", cliente_cep=stub_cep_centro)
    end_jardim = buscar_ou_criar_endereco("01002000", cliente_cep=stub_cep_jardim)

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_ve", email="ouv.ve@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor VE", email="ouv.ve@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    u_gestor = User.objects.create_user(
        username="gestor_ve", email="gestor.ve@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_gestor = Pessoa.objects.create(nome="Gestor VE", email="gestor.ve@exemplo.gov.br", user=u_gestor)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_gestor, unidade=ouvidoria, papel=Papel.GESTOR, inicio=timezone.localdate()
    )

    u_admin = User.objects.create_user(
        username="admin_ve", email="admin.ve@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_admin, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_admin = Pessoa.objects.create(nome="Admin VE", email="admin.ve@exemplo.gov.br", user=u_admin)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_admin, unidade=ouvidoria, papel=Papel.ADMIN_ORGAO, inicio=timezone.localdate()
    )

    u_resp = User.objects.create_user(
        username="resp_ve", email="resp.ve@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_resp = Pessoa.objects.create(nome="Respondente VE", email="resp.ve@exemplo.gov.br", user=u_resp)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_resp, unidade=obras, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    # 1. Reclamação respondida no prazo via web (Centro), nota 5, resolvida=True
    r1 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=a_iluminacao,
        canal=CanalManifestacao.WEB,
        identificacao="identificada",
        descricao="Maria Joana Silva relata poste apagado e informa CPF 52998224725.",
        local_ocorrencia=end_centro,
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Maria Joana Silva",
            "cpf": "52998224725",
            "email": "maria.joana@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    executar_acao(
        orgao,
        r1.manifestacao,
        u_ouv,
        "encaminhar",
        {"destinos": [{"unidade": obras}], "despacho": "Trocar lâmpada."},
    )
    res1 = executar_acao(
        orgao,
        r1.manifestacao,
        u_ouv,
        "responder_conclusiva",
        {"texto": "Poste reparado.", "justificativa_pendencia": "Concluído em vistoria."},
    )
    responder_pesquisa_satisfacao(orgao, res1["pesquisa_token"], nota=5, resolvido=True, comentario="Rápido.")

    # 2. Pedido LAI respondido fora do prazo (simulando atraso), canal presencial, Jardim Esperança, nota 2
    r2 = registrar_manifestacao(
        orgao=orgao,
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=a_atendimento,
        canal=CanalManifestacao.PRESENCIAL,
        identificacao="identificada",
        descricao="Pedido de escala médica na UBS.",
        local_ocorrencia=end_jardim,
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Pedro Henrique",
            "cpf": "52998224725",
            "email": "pedro@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    res2 = executar_acao(orgao, r2.manifestacao, u_ouv, "responder_conclusiva", {"texto": "Escala enviada."})
    Manifestacao.todos_orgaos.filter(id=r2.manifestacao.id).update(
        prazo_final=timezone.localdate() - timedelta(days=5),
    )
    responder_pesquisa_satisfacao(
        orgao, res2["pesquisa_token"], nota=2, resolvido=False, comentario="Demorou."
    )

    # 3. Denúncia em apuração (aberta / em_analise), canal whatsapp, Centro
    r3 = registrar_manifestacao(
        orgao=orgao,
        tipo="denuncia",
        assunto=a_assedio,
        canal=CanalManifestacao.WHATSAPP,
        identificacao="anonima",
        descricao="Relato anônimo de irregularidade administrativa.",
        local_ocorrencia=end_centro,
    )
    executar_acao(
        orgao, r3.manifestacao, u_ouv, "encaminhar", {"destinos": [{"unidade": saude}], "despacho": "Apurar."}
    )

    # 4. Elogio encerrado no prazo
    r4 = registrar_manifestacao(
        orgao=orgao,
        tipo="elogio",
        assunto=a_atendimento,
        canal=CanalManifestacao.WEB,
        identificacao="anonima",
        descricao="Elogio à equipe de enfermagem.",
        local_ocorrencia=end_jardim,
    )
    executar_acao(
        orgao, r4.manifestacao, u_ouv, "arquivar", {"justificativa": "Elogio registrado e arquivado."}
    )

    atualizar_camada_analitica()
    return {
        "orgao": orgao,
        "u_ouv": u_ouv,
        "u_gestor": u_gestor,
        "u_admin": u_admin,
        "u_resp": u_resp,
        "p_gestor": p_gestor,
        "a_iluminacao": a_iluminacao,
        "obras": obras,
    }


def _client_autenticado(usuario, orgao, *, com_totp=False) -> Client:
    client = Client()
    client.force_login(usuario)
    s = client.session
    s["orgao_id"] = orgao.id
    if com_totp:
        s["totp_verificado"] = True
    s["ultimo_acesso_ts"] = timezone.now().timestamp()
    s.save()
    return client


@pytest.mark.django_db
def test_rf_rel_01_indicadores_batem_com_sql_referencia():
    """RF-REL-01: indicadores do painel batem exatamente com a consulta SQL de referência no seed."""
    from relatorios.servicos_analiticos import calcular_indicadores_painel

    ctx = _montar_cenario_vila_esperanca()
    orgao = ctx["orgao"]

    indicadores = calcular_indicadores_painel(orgao, {"ano": timezone.localdate().year})

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE respondida_em IS NOT NULL) AS respondidas,
                COUNT(*) FILTER (
                    WHERE (
                        respondida_em IS NOT NULL
                        AND (respondida_em AT TIME ZONE 'UTC')::date <= prazo_final
                    )
                    OR (
                        respondida_em IS NULL
                        AND encerrada_em IS NOT NULL
                        AND (encerrada_em AT TIME ZONE 'UTC')::date <= prazo_final
                    )
                    OR (
                        respondida_em IS NULL
                        AND encerrada_em IS NULL
                        AND CURRENT_DATE <= prazo_final
                    )
                ) AS no_prazo_total
            FROM public.manifestacoes
            WHERE orgao_id = %s
            """,
            [orgao.id],
        )
        total_ref, resp_ref, no_prazo_ref = cursor.fetchone()

        cursor.execute(
            """
            SELECT ROUND(AVG(nota)::numeric, 2), COUNT(*)
            FROM public.pesquisas_satisfacao
            WHERE orgao_id = %s AND respondido_em IS NOT NULL
            """,
            [orgao.id],
        )
        media_nota_ref, aval_ref = cursor.fetchone()

    resumo = indicadores["resumo"]
    assert resumo["total"] == total_ref == 4
    assert resumo["respondidas"] == resp_ref == 2
    assert resumo["no_prazo_total"] == no_prazo_ref == 3
    assert resumo["percentual_no_prazo"] == round((no_prazo_ref / total_ref) * 100, 1)
    assert float(resumo["satisfacao_media"]) == float(media_nota_ref) == 3.5
    assert resumo["avaliacoes_total"] == aval_ref == 2
    assert resumo["resolutividade_pesquisa_pct"] == 50.0
    assert {item["chave"]: item["total"] for item in indicadores["por_tipo"]} == {
        "reclamacao": 1,
        "pedido_informacao": 1,
        "denuncia": 1,
        "elogio": 1,
    }
    assert {item["rotulo"]: item["total"] for item in indicadores["por_bairro"]}["Centro"] == 2
    assert {item["rotulo"]: item["total"] for item in indicadores["por_bairro"]}["Jardim Esperança"] == 2
    assert indicadores["integridade"]["total_denuncias"] == 1


@pytest.mark.django_db
def test_rf_rel_02_rn_rel_03_rf_rel_04_exportacoes_dados_abertos_anual_e_permissoes():
    """RF-REL-02, RN-REL-03, RF-REL-04: exportações multi-formato, dados abertos sem PII e anual."""
    from relatorios.servicos_paineis import salvar_painel_salvo

    ctx = _montar_cenario_vila_esperanca()
    orgao = ctx["orgao"]
    ano = timezone.localdate().year

    c_gestor = _client_autenticado(ctx["u_gestor"], orgao)
    c_ouv = _client_autenticado(ctx["u_ouv"], orgao, com_totp=True)
    c_admin = _client_autenticado(ctx["u_admin"], orgao, com_totp=True)
    c_resp = _client_autenticado(ctx["u_resp"], orgao)

    # Permissão: respondente bloqueado (403); ouvidor, gestor e admin autorizados (200)
    assert c_resp.get(f"/api/relatorios/indicadores?ano={ano}").status_code == 403
    assert c_ouv.get(f"/api/relatorios/indicadores?ano={ano}").status_code == 200
    resp_json = c_gestor.get(f"/api/relatorios/indicadores?ano={ano}").json()
    assert resp_json["resumo"]["total"] == 4

    # RF-REL-02: CSV, XLSX, PDF e DOCX de indicadores contêm os números da tela
    r_csv = c_gestor.get(f"/api/relatorios/indicadores?ano={ano}&formato=csv")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv["Content-Type"]
    csv_txt = r_csv.content.decode("utf-8-sig")
    assert "Total de manifestações;4" in csv_txt

    r_xlsx = c_gestor.get(f"/api/relatorios/indicadores?ano={ano}&formato=xlsx")
    assert r_xlsx.status_code == 200
    assert "spreadsheetml.sheet" in r_xlsx["Content-Type"]
    with zipfile.ZipFile(io.BytesIO(r_xlsx.content)) as zf:
        nomes_xlsx = set(zf.namelist())
        assert "xl/workbook.xml" in nomes_xlsx
        conteudo_sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "Total de manifestações" in conteudo_sheet

    r_docx = c_gestor.get(f"/api/relatorios/indicadores?ano={ano}&formato=docx")
    assert r_docx.status_code == 200
    assert "wordprocessingml.document" in r_docx["Content-Type"]
    with zipfile.ZipFile(io.BytesIO(r_docx.content)) as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        assert "Prefeitura de Vila Esperança" in doc_xml

    r_pdf = c_gestor.get(f"/api/relatorios/indicadores?ano={ano}&formato=pdf")
    assert r_pdf.status_code == 200
    assert "application/pdf" in r_pdf["Content-Type"]
    assert r_pdf.content.startswith(b"%PDF-1.4")

    # RN-REL-03: Dados abertos não contêm relato nem nenhum dado pessoal
    r_abertos = c_gestor.get(f"/api/relatorios/dados-abertos?ano={ano}&formato=csv")
    assert r_abertos.status_code == 200
    abertos_txt = r_abertos.content.decode("utf-8-sig")
    for segredo in (
        "Maria Joana Silva",
        "52998224725",
        "maria.joana@exemplo.com",
        "poste apagado",
        "Pedro Henrique",
    ):
        assert segredo not in abertos_txt
    assert "Iluminação Pública" in abertos_txt

    # RF-REL-04: Relatório anual em 1 clique (Lei 13.460 art. 15)
    r_anual = c_gestor.get(f"/api/relatorios/anual?ano={ano}&formato=pdf")
    assert r_anual.status_code == 200
    assert "application/pdf" in r_anual["Content-Type"]
    assert r_anual.content.startswith(b"%PDF-1.4")
    r_anual_docx = c_gestor.get(f"/api/relatorios/anual?ano={ano}&formato=docx")
    assert r_anual_docx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_anual_docx.content)) as zf:
        anual_xml = zf.read("word/document.xml").decode("utf-8")
        assert "13.460" in anual_xml
        assert "pontos recorrentes" in anual_xml.lower()
        assert "recomendações" in anual_xml.lower()

    # Auditoria e base completa exclusivas de ADMIN_ORGAO
    assert c_gestor.get("/api/relatorios/auditoria?formato=csv").status_code == 403
    assert c_admin.get("/api/relatorios/auditoria?formato=csv").status_code == 200
    r_zip = c_admin.get("/api/relatorios/base-completa?formato=zip")
    assert r_zip.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_zip.content)) as zf:
        assert {"manifesto.json", "manifestacoes.csv", "tramites.csv", "auditoria.csv"} <= set(zf.namelist())

    # Painel salvo pelo órgão
    painel = salvar_painel_salvo(
        orgao,
        ctx["p_gestor"],
        {"nome": "Recorte Centro", "bairro_filtro": "Centro", "periodo_dias": 90},
    )
    assert c_gestor.get(f"/painel/relatorios?painel_id={painel.id}").status_code == 200
