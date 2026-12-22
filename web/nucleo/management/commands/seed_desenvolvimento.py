import os
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from nucleo.models import (
    Assunto,
    CampoFormulario,
    Feriado,
    Lotacao,
    Orgao,
    TipoOrgao,
    TipoUnidade,
    Unidade,
)
from nucleo.permissoes import Papel
from nucleo.servicos_configuracao import (
    atualizar_identidade_visual,
    criar_campo_formulario,
    definir_status_exibicao,
    garantir_campos_legais_orgao,
    obter_configuracao_orgao,
)
from nucleo.servicos_endereco import buscar_ou_criar_endereco
from nucleo.servicos_unidades import criar_pessoa_e_lotar


def _stub_cep_seed(cep: str) -> dict:
    enderecos_ficticios = {
        "01001000": {
            "cep": "01001000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "São Paulo",
            "bairro": "Sé",
            "logradouro": "Praça da Sé",
            "lat": "-23.550309",
            "lng": "-46.634200",
        },
        "12245000": {
            "cep": "12245000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3549904",
            "localidade": "São José dos Campos",
            "bairro": "Jardim São Dimas",
            "logradouro": "Avenida Nove de Julho",
            "lat": "-23.199500",
            "lng": "-45.891100",
        },
    }
    return enderecos_ficticios[cep]


def _garantir_usuario_lotado(orgao, unidade, username, nome, email, papel, senha):
    User = get_user_model()
    user, criado = User.objects.get_or_create(
        username=username,
        defaults={"email": email, "first_name": nome, "is_active": True},
    )
    if criado:
        user.set_password(senha)
        user.save(update_fields=["password"])

    lotacao_existente = Lotacao.todos_orgaos.filter(
        orgao=orgao,
        pessoa__email__iexact=email,
        unidade=unidade,
        papel=papel.value,
        fim__isnull=True,
    ).exists()
    if not lotacao_existente:
        criar_pessoa_e_lotar(
            orgao=orgao,
            unidade=unidade,
            nome=nome,
            email=email,
            papel=papel,
            inicio=timezone.localdate(),
            user=user,
        )


class Command(BaseCommand):
    """Popula 2 órgãos fictícios para desenvolvimento local sem nenhum dado real."""

    help = "Cria dados fictícios de desenvolvimento (2 órgãos, unidades, assuntos, feriados e equipe)."

    @transaction.atomic
    def handle(self, *args, **options):
        senha_padrao = os.environ.get("SEED_SENHA_PADRAO", "VoxDev#2026local")

        end_a = buscar_ou_criar_endereco("01001000", cliente_cep=_stub_cep_seed)
        end_b = buscar_ou_criar_endereco("12245000", cliente_cep=_stub_cep_seed)

        feriados_nacionais = [
            (date(2026, 9, 7), "Independência do Brasil"),
            (date(2026, 11, 15), "Proclamação da República"),
            (date(2027, 1, 1), "Confraternização Universal"),
            (date(2027, 4, 21), "Tiradentes"),
            (date(2027, 5, 1), "Dia do Trabalho"),
            (date(2027, 9, 7), "Independência do Brasil"),
            (date(2027, 10, 12), "Nossa Senhora Aparecida"),
            (date(2027, 11, 2), "Finados"),
            (date(2027, 11, 15), "Proclamação da República"),
            (date(2027, 11, 20), "Dia da Consciência Negra"),
            (date(2027, 12, 25), "Natal"),
        ]
        for data_feriado, descricao in feriados_nacionais:
            Feriado.todos_orgaos.get_or_create(
                orgao=None,
                data=data_feriado,
                defaults={"descricao": descricao},
            )

        orgao_a, _ = Orgao.todos_orgaos.get_or_create(
            slug="prefeitura-modelo-a",
            defaults={
                "nome": "Prefeitura Modelo A",
                "tipo": TipoOrgao.PREFEITURA,
                "cnpj": "11111111000111",
                "municipio": end_a.bairro.municipio,
                "ativo": True,
            },
        )
        orgao_b, _ = Orgao.todos_orgaos.get_or_create(
            slug="camara-modelo-b",
            defaults={
                "nome": "Câmara Modelo B",
                "tipo": TipoOrgao.CAMARA,
                "cnpj": "22222222000122",
                "municipio": end_b.bairro.municipio,
                "ativo": True,
            },
        )

        especificacoes = [
            (orgao_a, "#1351b4", "#0c326f", date(2026, 1, 25), "Aniversário da Cidade A", "a"),
            (orgao_b, "#168821", "#0b4f12", date(2026, 7, 27), "Emancipação do Município B", "b"),
        ]

        for orgao, cor_1, cor_2, data_feriado, desc_feriado, sufixo in especificacoes:
            from manifestacoes.servicos_solicitante import obter_termo_lgpd_ativo

            cfg = obter_configuracao_orgao(orgao)
            if not cfg.link_carta_servicos:
                cfg.link_carta_servicos = f"https://{orgao.slug}.exemplo.gov.br/carta-de-servicos"
                cfg.save(update_fields=["link_carta_servicos"])
            obter_termo_lgpd_ativo(orgao)
            atualizar_identidade_visual(
                orgao,
                nome_exibicao=orgao.nome,
                cor_primaria=cor_1,
                cor_secundaria=cor_2,
                cor_fundo="#ffffff",
            )
            definir_status_exibicao(orgao, "em_analise", "Em apuração", cor_1)
            garantir_campos_legais_orgao(orgao)
            Feriado.todos_orgaos.get_or_create(
                orgao=orgao,
                data=data_feriado,
                defaults={"descricao": desc_feriado},
            )

            ouvidoria, _ = Unidade.todos_orgaos.get_or_create(
                orgao=orgao,
                sigla=f"OUV-{sufixo.upper()}",
                defaults={
                    "nome": f"Ouvidoria Geral ({sufixo.upper()})",
                    "tipo": TipoUnidade.INTERNA,
                    "email": f"ouvidoria.{sufixo}@exemplo.gov.br",
                },
            )
            saude, _ = Unidade.todos_orgaos.get_or_create(
                orgao=orgao,
                sigla=f"SAU-{sufixo.upper()}",
                defaults={
                    "nome": f"Secretaria de Saúde ({sufixo.upper()})",
                    "tipo": TipoUnidade.INTERNA,
                    "unidade_pai": ouvidoria,
                    "email": f"saude.{sufixo}@exemplo.gov.br",
                },
            )
            Unidade.todos_orgaos.get_or_create(
                orgao=orgao,
                sigla=f"EXT-{sufixo.upper()}",
                defaults={
                    "nome": f"Concessionária Parceira ({sufixo.upper()})",
                    "tipo": TipoUnidade.EXTERNA,
                    "natureza": "concessionaria",
                    "email": f"parceira.{sufixo}@exemplo.com.br",
                },
            )

            assunto_saude, _ = Assunto.todos_orgaos.get_or_create(
                orgao=orgao,
                nome="Saúde",
                defaults={"unidade_padrao": saude},
            )
            Assunto.todos_orgaos.get_or_create(
                orgao=orgao,
                nome="Atendimento",
                defaults={"unidade_padrao": ouvidoria},
            )

            if not CampoFormulario.todos_orgaos.filter(orgao=orgao, chave="unidade_saude").exists():
                criar_campo_formulario(
                    orgao=orgao,
                    chave="unidade_saude",
                    rotulo="Unidade de saúde",
                    condicao_assunto=assunto_saude,
                )

            _garantir_usuario_lotado(
                orgao,
                ouvidoria,
                f"ouvidor_{sufixo}",
                f"Ouvidor Fictício {sufixo.upper()}",
                f"ouvidor.{sufixo}@exemplo.gov.br",
                Papel.OUVIDOR,
                senha_padrao,
            )
            _garantir_usuario_lotado(
                orgao,
                saude,
                f"respondente_{sufixo}",
                f"Respondente Fictício {sufixo.upper()}",
                f"respondente.{sufixo}@exemplo.gov.br",
                Papel.RESPONDENTE,
                senha_padrao,
            )
            _garantir_usuario_lotado(
                orgao,
                ouvidoria,
                f"autoridade_{sufixo}",
                f"Autoridade LAI Fictícia {sufixo.upper()}",
                f"autoridade.{sufixo}@exemplo.gov.br",
                Papel.AUTORIDADE_RECURSO,
                senha_padrao,
            )

            from manifestacoes.models import Manifestacao, ModeloResposta
            from manifestacoes.servicos import registrar_manifestacao
            from manifestacoes.servicos_atendimento import criar_modelo_resposta
            from manifestacoes.servicos_tramitacao import encaminhar_manifestacao
            from notificacoes.models import CanalNotificacao, EventoNotificacao, TemplateNotificacao
            from notificacoes.servicos import TEMPLATES_PADRAO
            from nucleo.models import Pessoa
            from relatorios.models import PainelSalvo

            padrao_conc = TEMPLATES_PADRAO[EventoNotificacao.RESPOSTA_CONCLUSIVA]
            TemplateNotificacao.todos_orgaos.get_or_create(
                orgao=orgao,
                evento=EventoNotificacao.RESPOSTA_CONCLUSIVA,
                canal=CanalNotificacao.EMAIL,
                defaults={
                    "assunto": padrao_conc["assunto"],
                    "corpo": padrao_conc["corpo"],
                    "ativo": True,
                },
            )
            pessoa_ouv = Pessoa.objects.get(email=f"ouvidor.{sufixo}@exemplo.gov.br")
            PainelSalvo.todos_orgaos.get_or_create(
                orgao=orgao,
                nome="Visão Geral 180 dias",
                defaults={
                    "criado_por": pessoa_ouv,
                    "periodo_dias": 180,
                    "compartilhado": True,
                },
            )

            if not ModeloResposta.todos_orgaos.filter(orgao=orgao).exists():
                criar_modelo_resposta(
                    orgao,
                    titulo="Encaminhamento em apuração",
                    assunto=assunto_saude,
                    corpo=(
                        "Prezado(a) {nome}, sua manifestação (protocolo {protocolo}) "
                        "está em análise técnica com previsão até {prazo}."
                    ),
                )
            if not Manifestacao.todos_orgaos.filter(orgao=orgao).exists():
                pessoa_ouv = Pessoa.objects.get(email=f"ouvidor.{sufixo}@exemplo.gov.br")
                pessoa_saude = Pessoa.objects.get(email=f"respondente.{sufixo}@exemplo.gov.br")
                r_seed = registrar_manifestacao(
                    orgao=orgao,
                    tipo="reclamacao",
                    assunto=assunto_saude,
                    identificacao="sigilosa",
                    descricao="Demanda demonstrativa de atendimento na unidade básica.",
                    dados_solicitante={
                        "tipo_pessoa": "fisica",
                        "nome": "Munícipe Demonstrativo",
                        "cpf": "52998224725",
                        "email": "",
                        "aceite_lgpd": True,
                    },
                )
                encaminhar_manifestacao(
                    orgao,
                    r_seed.manifestacao,
                    pessoa_ouv,
                    destinos=[{"unidade": saude, "pessoa": pessoa_saude}],
                    despacho="Verificar escala de atendimento da unidade.",
                )

        from relatorios.servicos_analiticos import atualizar_camada_analitica

        atualizar_camada_analitica()
        self.stdout.write(
            self.style.SUCCESS("Seed de desenvolvimento concluído: Prefeitura Modelo A e Câmara Modelo B.")
        )
