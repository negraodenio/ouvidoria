import json
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone


def _preparar_orgao_e12():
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
        Regiao,
        TipoUnidade,
        Unidade,
    )
    from nucleo.permissoes import Papel

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura E12",
        tipo="prefeitura",
        cnpj="34343434000134",
        municipio=municipio,
        slug="pref-e12",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras_sul = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Regional Sul Obras", sigla="RSUL", tipo=TipoUnidade.INTERNA
    )
    obras_geral = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA
    )

    poligono_sul = json.dumps(
        {
            "type": "Polygon",
            "coordinates": [
                [
                    [-46.65, -23.56],
                    [-46.62, -23.56],
                    [-46.62, -23.54],
                    [-46.65, -23.54],
                    [-46.65, -23.56],
                ]
            ],
        }
    )
    regiao_sul = Regiao.todos_orgaos.create(orgao=orgao, nome="Subprefeitura Sul", contorno=poligono_sul)

    assunto_buraco = Assunto.todos_orgaos.create(
        orgao=orgao, nome="Buraco na via", unidade_padrao=obras_geral
    )
    assunto_assedio = Assunto.todos_orgaos.create(orgao=orgao, nome="Assédio", unidade_padrao=ouvidoria)

    User = get_user_model()
    user = User.objects.create_user(username="ouv_e12", email="ouv.e12@exemplo.gov.br", password="Senha!2026")
    DispositivoTotp.objects.create(
        user=user, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    pessoa = Pessoa.objects.create(nome="Ouvidor E12", email="ouv.e12@exemplo.gov.br", user=user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )
    return {
        "orgao": orgao,
        "ouvidoria": ouvidoria,
        "obras_sul": obras_sul,
        "obras_geral": obras_geral,
        "regiao_sul": regiao_sul,
        "assunto_buraco": assunto_buraco,
        "assunto_assedio": assunto_assedio,
        "user": user,
        "pessoa": pessoa,
    }


@pytest.mark.django_db
def test_e12_todas_disrupcoes_geo_roi_multimodal_e_sigilo():
    """RF-GEO-01 a RF-GEO-08 + sigilo de denúncias."""
    from automacao.servicos import reiterar_manifestacao
    from geointeligencia.models import AlertaCriseTerritorial, RotaRegional
    from geointeligencia.servicos import (
        apoiar_manifestacao_proxima,
        buscar_chamados_proximos,
        calcular_termometro_roi,
        gerar_boletim_executivo_semanal,
        gerar_mapa_territorial_painel,
        gerar_mapa_transparencia_publica,
        obter_carteira_impacto_manifestacao,
        registrar_evidencia_resolucao,
        triar_relato_multimodal,
    )
    from manifestacoes.models import Encaminhamento
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao

    ctx = _preparar_orgao_e12()
    orgao = ctx["orgao"]

    # RF-GEO-04: rota regional por polígono
    RotaRegional.todos_orgaos.create(
        orgao=orgao,
        regiao=ctx["regiao_sul"],
        assunto=ctx["assunto_buraco"],
        unidade=ctx["obras_sul"],
    )

    lat = Decimal("-23.550520")
    lng = Decimal("-46.633308")
    r1 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_buraco"],
        identificacao="anonima",
        descricao="Buraco grande na avenida.",
        local_lat=lat,
        local_lng=lng,
    )
    m1 = r1.manifestacao
    m1.refresh_from_db()
    assert m1.regiao_id == ctx["regiao_sul"].id
    assert Encaminhamento.todos_orgaos.filter(
        orgao=orgao, manifestacao=m1, para_unidade=ctx["obras_sul"], automatico=True
    ).exists()

    # Denúncia sigilosa no mesmo ponto NÃO pode vazar nos chamados próximos nem no mapa público
    m_den = registrar_manifestacao(
        orgao=orgao,
        tipo="denuncia",
        assunto=ctx["assunto_assedio"],
        identificacao="sigilosa",
        descricao="Denúncia sigilosa de teste.",
        local_lat=lat,
        local_lng=lng,
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Denunciante E12",
            "cpf": "52998224725",
            "email": "den.e12@exemplo.com",
            "aceite_lgpd": True,
        },
    ).manifestacao

    # RF-GEO-01: anti-duplicidade e apoio em 1 clique
    proximos = buscar_chamados_proximos(orgao, lat, lng, raio_metros=200, dias=30)
    ids_prox = {item["id"] for item in proximos}
    assert m1.id in ids_prox
    assert m_den.id not in ids_prox

    res_apoio = apoiar_manifestacao_proxima(orgao, m1, email_contato="apoio@exemplo.com", local_lat=lat)
    assert res_apoio["total_apoios"] == 1

    # RF-GEO-03: 3ª ocorrência pública no raio de 300 m / 24 h abre alerta preventivo de crise
    registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_buraco"],
        identificacao="anonima",
        descricao="Segundo buraco perto.",
        local_lat=Decimal("-23.550600"),
        local_lng=Decimal("-46.633400"),
    )
    registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto_buraco"],
        identificacao="anonima",
        descricao="Terceiro buraco perto.",
        local_lat=Decimal("-23.550700"),
        local_lng=Decimal("-46.633500"),
    )
    assert AlertaCriseTerritorial.todos_orgaos.filter(orgao=orgao, ocorrencias__gte=3).exists()

    # RF-GEO-02: mapa painel vs mapa público anonimizado (sem denúncia)
    mapa_painel = gerar_mapa_territorial_painel(orgao)
    mapa_publico = gerar_mapa_transparencia_publica(orgao)
    assert mapa_painel["total_pontos"] >= 3
    assert all(p["tipo"] != "denuncia" for p in mapa_publico["pontos"])

    # RF-GEO-05: triagem multimodal mascara dados pessoais e sugere região/assunto
    triagem = triar_relato_multimodal(
        orgao,
        texto="CPF 529.982.247-25 email joao@exemplo.com buraco na via principal.",
        local_lat=lat,
        local_lng=lng,
    )
    assert "529.982.247-25" not in triagem["texto_mascarado"]
    assert "joao@exemplo.com" not in triagem["texto_mascarado"]
    assert triagem["regiao_nome"] == "Subprefeitura Sul"
    assert triagem["assunto_nome"] == "Buraco na via"

    # RF-GEO-08: carteira de impacto antes/depois + bloqueio de evidência pública em denúncia
    registrar_evidencia_resolucao(
        orgao, m1, tipo_etapa="antes", nome_original="antes.jpg", storage_path="e12/antes.jpg", publica=True
    )
    registrar_evidencia_resolucao(
        orgao,
        m1,
        tipo_etapa="depois",
        nome_original="depois.jpg",
        storage_path="e12/depois.jpg",
        descricao="Asfalto recuperado.",
        publica=True,
    )
    with pytest.raises(ValidationError):
        registrar_evidencia_resolucao(
            orgao,
            m_den,
            tipo_etapa="depois",
            nome_original="sigilo.jpg",
            storage_path="e12/sigilo.jpg",
            publica=True,
        )
    carteira = obter_carteira_impacto_manifestacao(orgao, m1)
    assert carteira["total_cidadaos_impactados"] == 2
    assert len(carteira["antes"]) == 1 and len(carteira["depois"]) == 1

    # RF-GEO-06 e RF-GEO-07: termômetro ROI e boletim executivo semanal
    reiterar_manifestacao(orgao, m1, canal="web", observacao="Aguardando reparo.")
    executar_acao(
        orgao,
        m1,
        ctx["user"],
        "responder_conclusiva",
        {
            "texto": "Buraco corrigido pela equipe regional.",
            "justificativa_pendencia": "Conclusão direta após vistoria de campo.",
        },
    )
    roi = calcular_termometro_roi(orgao, custo_medio_judicializacao=2000.0)
    assert roi["resolvidas_no_prazo"] >= 1
    assert roi["economia_estimada"] >= 2000.0
    assert roi["total_reiteracoes"] >= 1

    boletim = gerar_boletim_executivo_semanal(orgao)
    assert boletim.orgao_id == orgao.id
    assert "Subprefeitura Sul" in boletim.resumo_texto
    assert boletim.resolvidas_periodo >= 1
