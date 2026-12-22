from datetime import date

import pytest


def _criar_orgao_calc(contagem: str = "corridos", slug: str = "calc-e4"):
    from nucleo.models import UF, Municipio, Orgao, OrgaoConfiguracao

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Cálculo",
        tipo="prefeitura",
        cnpj="11223344000155",
        municipio=municipio,
        slug=slug,
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, contagem_dias=contagem)
    return orgao


CASOS_CORRIDOS = [
    (date(2026, 3, 1), 30, [], [], date(2026, 3, 31)),
    (date(2026, 1, 31), 28, [], [], date(2026, 3, 2)),
    (date(2024, 2, 1), 28, [], [], date(2024, 2, 29)),
    (date(2026, 12, 15), 20, [], [], date(2027, 1, 4)),
    (date(2026, 4, 2), 30, [], [], date(2026, 5, 4)),  # sábado 02/05 -> segunda 04/05
    (date(2026, 4, 3), 30, [], [], date(2026, 5, 4)),  # domingo 03/05 -> segunda 04/05
    (date(2026, 3, 1), 30, [date(2026, 3, 31)], [], date(2026, 4, 1)),  # feriado nacional
    (date(2026, 3, 1), 30, [], [date(2026, 3, 31)], date(2026, 4, 1)),  # feriado municipal
    (date(2026, 3, 2), 20, [], [date(2026, 3, 22)], date(2026, 3, 23)),  # domingo -> segunda
    (date(2026, 12, 20), 5, [date(2026, 12, 25)], [], date(2026, 12, 28)),  # Natal sexta -> 28/12
    (
        date(2026, 4, 2),
        30,
        [date(2026, 5, 4)],
        [date(2026, 5, 5)],
        date(2026, 5, 6),
    ),  # fim semana + 2 feriados seguidos
    (date(2026, 2, 2), 20, [], [], date(2026, 2, 23)),  # domingo 22/02 -> 23/02
    (date(2026, 5, 1), 10, [], [], date(2026, 5, 11)),  # recurso 10d segunda
    (date(2026, 5, 6), 10, [], [], date(2026, 5, 18)),  # recurso 10d cai no sábado 16/05 -> 18/05
    (date(2026, 5, 1), 5, [], [], date(2026, 5, 6)),  # decisão 5d quarta
    (date(2026, 5, 4), 5, [], [], date(2026, 5, 11)),  # decisão 5d sábado 09/05 -> 11/05
    (date(2028, 2, 1), 28, [], [], date(2028, 2, 29)),  # bissexto 2028 terça
    (date(2026, 10, 1), 30, [], [], date(2026, 11, 2)),  # 31/10 sábado -> 02/11 segunda
    (date(2026, 10, 1), 30, [date(2026, 11, 2)], [], date(2026, 11, 3)),  # 02/11 Finados -> 03/11
    (date(2026, 6, 1), 60, [], [], date(2026, 7, 31)),  # 30 + 30 prorrogação sexta
]

CASOS_UTEIS = [
    (date(2026, 3, 2), 5, [], [], date(2026, 3, 9)),  # seg + 5 úteis = prox seg
    (date(2026, 3, 2), 10, [], [], date(2026, 3, 16)),  # 2 semanas úteis
    (date(2026, 3, 2), 20, [], [], date(2026, 3, 30)),  # 4 semanas úteis
    (date(2026, 3, 2), 30, [], [], date(2026, 4, 13)),  # 6 semanas úteis
    (date(2026, 3, 2), 5, [date(2026, 3, 4)], [], date(2026, 3, 10)),  # 1 feriado nacional no meio
    (date(2026, 3, 2), 5, [], [date(2026, 3, 5)], date(2026, 3, 10)),  # 1 feriado municipal no meio
    (
        date(2026, 3, 2),
        5,
        [date(2026, 3, 4)],
        [date(2026, 3, 5)],
        date(2026, 3, 11),
    ),  # nacional + municipal na semana
    (date(2026, 3, 7), 1, [], [], date(2026, 3, 9)),  # início no sábado, 1 útil = segunda
    (date(2026, 3, 8), 1, [], [], date(2026, 3, 9)),  # início no domingo, 1 útil = segunda
    (date(2026, 12, 24), 5, [date(2026, 12, 25), date(2027, 1, 1)], [], date(2027, 1, 4)),  # Natal + Ano Novo
    (date(2026, 4, 30), 2, [date(2026, 5, 1)], [], date(2026, 5, 5)),  # feriado sexta + fim semana
    (date(2024, 2, 28), 3, [], [], date(2024, 3, 4)),  # bissexto 29/02 útil (1), 01/03 (2), 04/03 (3)
]


@pytest.mark.django_db
@pytest.mark.parametrize(("inicio", "dias", "fer_nac", "fer_mun", "esperado"), CASOS_CORRIDOS)
def test_motor_prazos_corridos_20_casos(inicio, dias, fer_nac, fer_mun, esperado):
    """RN-PRZ-01 e RN-PRZ-03: 20 casos de contagem em dias corridos com fins de semana e feriados."""
    from manifestacoes.servicos_prazos import calcular_data_prazo
    from nucleo.models import Feriado

    orgao = _criar_orgao_calc("corridos", slug=f"corr-{inicio:%Y%m%d}-{dias}-{len(fer_nac)}{len(fer_mun)}")
    for d in fer_nac:
        Feriado.todos_orgaos.get_or_create(orgao=None, data=d, defaults={"descricao": "Feriado Nacional"})
    for d in fer_mun:
        Feriado.todos_orgaos.get_or_create(orgao=orgao, data=d, defaults={"descricao": "Feriado Local"})

    assert calcular_data_prazo(orgao, inicio, dias) == esperado


@pytest.mark.django_db
@pytest.mark.parametrize(("inicio", "dias", "fer_nac", "fer_mun", "esperado"), CASOS_UTEIS)
def test_motor_prazos_uteis_12_casos(inicio, dias, fer_nac, fer_mun, esperado):
    """RN-PRZ-03: 12 casos de contagem em dias úteis pulando fins de semana e feriados."""
    from manifestacoes.servicos_prazos import calcular_data_prazo
    from nucleo.models import Feriado

    orgao = _criar_orgao_calc("uteis", slug=f"uteis-{inicio:%Y%m%d}-{dias}-{len(fer_nac)}{len(fer_mun)}")
    for d in fer_nac:
        Feriado.todos_orgaos.get_or_create(orgao=None, data=d, defaults={"descricao": "Feriado Nacional"})
    for d in fer_mun:
        Feriado.todos_orgaos.get_or_create(orgao=orgao, data=d, defaults={"descricao": "Feriado Local"})

    assert calcular_data_prazo(orgao, inicio, dias) == esperado


@pytest.mark.django_db
def test_motor_prazos_feriado_outro_orgao_nao_interfere_e_prorrogacao_apos_suspensao():
    """RN-PRZ-02 e RN-PRZ-03: feriado municipal é isolado por órgão; prorrogação soma sobre suspensão."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos_prazos import calcular_data_prazo, recalcular_prazo_final
    from nucleo.models import Assunto, Feriado, Orgao, OrgaoConfiguracao

    orgao_a = _criar_orgao_calc("corridos", slug="org-a-calc")
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura B Calc",
        tipo="prefeitura",
        cnpj="99887766000144",
        municipio=orgao_a.municipio,
        slug="org-b-calc",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao_b, contagem_dias="corridos")
    Feriado.todos_orgaos.create(orgao=orgao_b, data=date(2026, 3, 31), descricao="Aniversário de B")

    assert calcular_data_prazo(orgao_a, date(2026, 3, 1), 30) == date(2026, 3, 31)
    assert calcular_data_prazo(orgao_b, date(2026, 3, 1), 30) == date(2026, 4, 1)

    assunto = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Obras")
    manif = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000777",
        codigo_acesso_hash="h",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Caso combinado.",
        prazo_final=date(2026, 3, 31),
        dias_suspensos=6,
        dias_prorrogados=30,
    )
    # 01/03 + 30 (base) + 30 (prorrogação) + 6 (suspensão) = 06/05/2026
    assert recalcular_prazo_final(orgao_a, manif, data_inicio=date(2026, 3, 1)) == date(2026, 5, 6)
