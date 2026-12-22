import time

import pytest
from django.utils import timezone


def _preparar_orgao_e8():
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
        nome="Prefeitura E8",
        tipo="prefeitura",
        cnpj="77772222000188",
        municipio=municipio,
        slug="pref-e8",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA
    )
    saude = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Saúde", sigla="SAU", tipo=TipoUnidade.INTERNA
    )
    parques = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Parques e Jardins", sigla="PAR", tipo=TipoUnidade.INTERNA
    )
    energia = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Companhia de Energia", sigla="ENE", tipo=TipoUnidade.EXTERNA
    )
    educacao = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Educação", sigla="EDU", tipo=TipoUnidade.INTERNA
    )

    a_iluminacao = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública", unidade_padrao=obras)
    a_saude = Assunto.todos_orgaos.create(orgao=orgao, nome="Atendimento em UBS", unidade_padrao=saude)
    a_escola = Assunto.todos_orgaos.create(orgao=orgao, nome="Merenda Escolar", unidade_padrao=educacao)
    a_buraco = Assunto.todos_orgaos.create(orgao=orgao, nome="Buraco na Rua", unidade_padrao=obras)

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e8", email="ouv.e8@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E8", email="ouv.e8@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    return {
        "orgao": orgao,
        "u_ouv": u_ouv,
        "p_ouv": p_ouv,
        "obras": obras,
        "saude": saude,
        "parques": parques,
        "energia": energia,
        "educacao": educacao,
        "a_iluminacao": a_iluminacao,
        "a_saude": a_saude,
        "a_escola": a_escola,
        "a_buraco": a_buraco,
    }


@pytest.mark.django_db
def test_rn_ia_01_rnf_ia_03_rf_ia_04_06_07_08_fluxos_completos():
    """RN-IA-01, RNF-IA-03, RF-IA-04, RF-IA-06, RF-IA-07 e RF-IA-08."""
    from ia.models import DecisaoIaSugestao, IaSugestao
    from ia.servicos import (
        gerar_resumo_ia,
        gerar_sugestao_destino_ia,
        gerar_sugestao_resposta_ia,
        mascarar_dados_pessoais,
        registrar_decisao_sugestao,
        transcrever_audio_manifestacao,
    )
    from manifestacoes.models import Anexo, Resposta
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import criar_modelo_resposta
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao, responder_encaminhamento

    ctx = _preparar_orgao_e8()
    orgao = ctx["orgao"]

    # RNF-IA-03: mascaramento obrigatório antes de enviar ao modelo
    bruto = "Meu CPF é 529.982.247-25, email maria@exemplo.com e telefone (11) 98888-7777."
    mascarado = mascarar_dados_pessoais(bruto)
    assert "529.982.247-25" not in mascarado
    assert "maria@exemplo.com" not in mascarado
    assert "98888-7777" not in mascarado
    assert "[CPF]" in mascarado and "[EMAIL]" in mascarado and "[TELEFONE]" in mascarado

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["a_iluminacao"],
        identificacao="identificada",
        descricao=(
            "CPF 529.982.247-25 telefone 11988887777. "
            + "Poste apagado e buraco profundo na avenida principal há várias semanas. " * 25
        ),
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Maria E8",
            "cpf": "52998224725",
            "email": "maria.e8@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    manif = reg.manifestacao

    enc_res = encaminhar_manifestacao(
        orgao,
        manif,
        ctx["p_ouv"],
        destinos=[{"unidade": ctx["obras"]}, {"unidade": ctx["energia"]}],
        despacho="Avaliar poste e asfalto.",
    )
    enc_obras, enc_energia = enc_res["encaminhamentos"]
    responder_encaminhamento(
        orgao, enc_obras, ctx["p_ouv"], resultado="resolvido", texto="Asfalto recuperado pela equipe."
    )
    responder_encaminhamento(
        orgao,
        enc_energia,
        ctx["p_ouv"],
        resultado="resolvido",
        texto="Iluminação restabelecida pela companhia de energia.",
    )
    criar_modelo_resposta(
        orgao,
        titulo="Padrão Institucional",
        corpo="Prezado(a) cidadão(ã), informamos que sua demanda {protocolo} foi tratada.",
    )

    # RF-IA-06: resumo com no máximo 3 linhas e texto enviado mascarado
    sug_resumo = gerar_resumo_ia(orgao, manif)
    assert len(sug_resumo.conteudo_sugerido.splitlines()) <= 3
    assert "529.982.247-25" not in sug_resumo.texto_enviado_mascarado
    assert "11988887777" not in sug_resumo.texto_enviado_mascarado

    # RF-IA-07 + RN-IA-01: consolida pareceres de Obras e energia; ouvidor edita e envia
    sug_resp = gerar_sugestao_resposta_ia(orgao, manif)
    assert "Asfalto" in sug_resp.conteudo_sugerido or "Iluminação" in sug_resp.conteudo_sugerido
    assert sug_resp.decisao == DecisaoIaSugestao.PENDENTE
    assert not Resposta.todos_orgaos.filter(manifestacao=manif).exists()

    texto_editado = "Informamos que o asfalto e a iluminação foram recuperados conforme vistoria final."
    registrar_decisao_sugestao(
        orgao,
        sug_resp,
        ctx["u_ouv"],
        ctx["p_ouv"],
        decisao=DecisaoIaSugestao.EDITADA,
        texto_final=texto_editado,
    )
    sug_resp.refresh_from_db()
    assert sug_resp.decisao == DecisaoIaSugestao.EDITADA
    resp_enviada = Resposta.todos_orgaos.get(manifestacao=manif)
    assert resp_enviada.texto == texto_editado

    # RF-IA-08: destino sugerido após parecer "fora da atribuição" de Parques e Jardins
    reg_dest = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["a_buraco"],
        identificacao="anonima",
        descricao="Buraco e asfalto cedendo próximo à praça central.",
    )
    sug_dest = gerar_sugestao_destino_ia(orgao, reg_dest.manifestacao, unidade_excluida=ctx["parques"])
    assert sug_dest.unidade_sugerida_id == ctx["obras"].id
    assert len(sug_dest.conteudo_sugerido) > 10

    # RF-IA-04: transcrição de áudio revisável mantendo áudio original anexado
    sug_audio = transcrever_audio_manifestacao(
        orgao,
        reg_dest.manifestacao,
        nome_arquivo="relato.mp3",
        conteudo_audio=b"ID3-audio-ficticio-para-teste",
        texto_transcricao_mock="Áudio relatando buraco na rua das flores.",
    )
    assert sug_audio.decisao == DecisaoIaSugestao.PENDENTE
    assert Anexo.todos_orgaos.filter(manifestacao=reg_dest.manifestacao, nome_original="relato.mp3").exists()
    assert IaSugestao.todos_orgaos.filter(orgao=orgao, tipo_sugestao="transcricao").exists()


@pytest.mark.django_db
def test_rf_ia_02_lote_100_manifestacoes_meta_acerto_e_tempo():
    """RF-IA-02: lote de 100 manifestações rotuladas com acerto assunto ≥80%, setor ≥75% e <5 s."""
    from ia.servicos import classificar_texto_ia

    ctx = _preparar_orgao_e8()
    orgao = ctx["orgao"]

    exemplos = [
        (
            "Poste apagado e falta de iluminação pública na avenida.",
            "Iluminação Pública",
            "Secretaria de Obras",
        ),
        (
            "Falta médico e demora no atendimento em UBS do bairro.",
            "Atendimento em UBS",
            "Secretaria de Saúde",
        ),
        ("Problema com merenda escolar na escola municipal.", "Merenda Escolar", "Secretaria de Educação"),
        ("Buraco na rua prejudicando carros e ônibus.", "Buraco na Rua", "Secretaria de Obras"),
    ]
    lote = [exemplos[i % len(exemplos)] for i in range(100)]

    t0 = time.monotonic()
    acertos_assunto = 0
    acertos_setor = 0
    for texto, assunto_esp, setor_esp in lote:
        pred = classificar_texto_ia(orgao, texto)
        if pred["assunto_nome"] == assunto_esp:
            acertos_assunto += 1
        if pred["unidade_nome"] == setor_esp:
            acertos_setor += 1
    duracao = time.monotonic() - t0

    assert acertos_assunto >= 80
    assert acertos_setor >= 75
    assert duracao < 5.0
