import hashlib
import os
import random
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from manifestacoes.models import (
    CanalManifestacao,
    Encaminhamento,
    EventoTramite,
    FluxoManifestacao,
    Manifestacao,
    ModoIdentificacao,
    SequenciaProtocolo,
    SituacaoEncaminhamento,
    Solicitante,
    TermoLgpdVersao,
    TipoManifestacao,
    Tramite,
)
from notificacoes.models import PesquisaSatisfacao
from nucleo.models import (
    Assunto,
    DispositivoTotp,
    EstadoInterno,
    Lotacao,
    Orgao,
    OrgaoConfiguracao,
    Pessoa,
    TipoOrgao,
    TipoUnidade,
    Unidade,
)
from nucleo.permissoes import Papel
from nucleo.servicos_endereco import buscar_ou_criar_endereco
from nucleo.servicos_unidades import criar_pessoa_e_lotar
from relatorios.models import PainelSalvo
from relatorios.servicos_analiticos import atualizar_camada_analitica

SETORES_VE = [
    ("Ouvidoria Geral", "OUV", TipoUnidade.INTERNA),
    ("Secretaria de Saúde", "SAU", TipoUnidade.INTERNA),
    ("Secretaria de Educação", "EDU", TipoUnidade.INTERNA),
    ("Secretaria de Obras", "OBR", TipoUnidade.INTERNA),
    ("Secretaria de Transportes", "TRA", TipoUnidade.INTERNA),
    ("Secretaria de Limpeza Urbana", "LIM", TipoUnidade.INTERNA),
    ("Secretaria de Segurança", "SEG", TipoUnidade.INTERNA),
    ("Secretaria de Assistência Social", "SOC", TipoUnidade.INTERNA),
    ("Secretaria de Fazenda", "FAZ", TipoUnidade.INTERNA),
    ("Secretaria de Meio Ambiente", "AMB", TipoUnidade.INTERNA),
    ("Companhia de Energia", "ENE", TipoUnidade.EXTERNA),
    ("Companhia de Saneamento", "SAN", TipoUnidade.EXTERNA),
]

ASSUNTOS_VE = [
    "Iluminação Pública",
    "Tapa-buraco",
    "Poda de Árvore",
    "Coleta de Lixo",
    "Atendimento em UBS",
    "Falta de Medicamentos",
    "Agendamento de Consulta",
    "Vigilância Sanitária",
    "Matrícula Escolar",
    "Merenda Escolar",
    "Transporte Escolar",
    "Reforma de Escola",
    "Ônibus Atrasado",
    "Sinalização Viária",
    "Semáforo com Defeito",
    "Acessibilidade de Calçadas",
    "Bueiro Entupido",
    "Drenagem Pluvial",
    "Alagamento",
    "Fiscalização de Obras",
    "Segurança em Praça",
    "Câmeras de Monitoramento",
    "Guarda Municipal",
    "Abordagem Urbana",
    "CRAS / Benefícios",
    "Habitação Popular",
    "Acolhimento Social",
    "IPTU / Cobrança",
    "Nota Fiscal Eletrônica",
    "Licenciamento",
    "Folha de Pagamento (LAI)",
    "Contratos Públicos (LAI)",
    "Convênios (LAI)",
    "Diárias e Viagens (LAI)",
    "Queimada Urbana",
    "Poluição Sonora",
    "Bem-estar Animal",
    "Queda de Energia",
    "Vazamento de Água",
    "Conduta Funcional",
]


def _stub_cep_ve(cep: str) -> dict:
    dados = {
        "12245000": ("Centro", "Praça da Matriz", "-23.199500", "-45.891100"),
        "12245010": ("Jardim Esperança", "Avenida das Flores", "-23.204100", "-45.887200"),
        "12245020": ("Vila Nova", "Rua dos Ipês", "-23.210200", "-45.881000"),
        "12245030": ("Parque Industrial", "Alameda dos Trabalhadores", "-23.220000", "-45.875000"),
    }
    bairro, logradouro, lat, lng = dados[cep]
    return {
        "cep": cep,
        "uf": "SP",
        "uf_nome": "São Paulo",
        "ibge": "3549904",
        "localidade": "Vila Esperança",
        "bairro": bairro,
        "logradouro": logradouro,
        "lat": lat,
        "lng": lng,
    }


def _garantir_usuario_ve(orgao, unidade, username, nome, email, papel, senha, exigir_totp=False):
    User = get_user_model()
    user, criado = User.objects.get_or_create(
        username=username,
        defaults={"email": email, "first_name": nome, "is_active": True},
    )
    if criado:
        user.set_password(senha)
        user.save(update_fields=["password"])
    if exigir_totp and not DispositivoTotp.objects.filter(user=user, confirmado=True).exists():
        DispositivoTotp.objects.create(
            user=user,
            segredo="JBSWY3DPEHPK3PXP",
            confirmado=True,
            confirmado_em=timezone.now(),
        )
    if not Lotacao.todos_orgaos.filter(
        orgao=orgao, pessoa__email__iexact=email, unidade=unidade, papel=papel.value, fim__isnull=True
    ).exists():
        criar_pessoa_e_lotar(
            orgao=orgao,
            unidade=unidade,
            nome=nome,
            email=email,
            papel=papel,
            inicio=timezone.localdate(),
            user=user,
        )
    return Pessoa.objects.get(email=email)


class Command(BaseCommand):
    """Popula cenário completo e idempotente da Prefeitura de Vila Esperança para PoC (E9)."""

    help = "Cria seed Vila Esperança (12 setores, 40 assuntos, 300 manifestações em 6 meses)."

    @transaction.atomic
    def handle(self, *args, **options):
        senha = os.environ.get("SEED_SENHA_PADRAO", "VoxDev#2026local")
        enderecos = [
            buscar_ou_criar_endereco(cep, cliente_cep=_stub_cep_ve)
            for cep in ("12245000", "12245010", "12245020", "12245030")
        ]

        orgao, _ = Orgao.todos_orgaos.get_or_create(
            slug="vila-esperanca",
            defaults={
                "nome": "Prefeitura de Vila Esperança",
                "tipo": TipoOrgao.PREFEITURA,
                "cnpj": "45678912000133",
                "municipio": enderecos[0].bairro.municipio,
                "ativo": True,
            },
        )
        OrgaoConfiguracao.todos_orgaos.get_or_create(orgao=orgao)
        termo, _ = TermoLgpdVersao.todos_orgaos.get_or_create(
            orgao=orgao,
            versao="v1.0",
            defaults={"texto": "Termo LGPD da Prefeitura de Vila Esperança.", "ativo": True},
        )

        unidades = []
        for nome, sigla, tipo in SETORES_VE:
            u, _ = Unidade.todos_orgaos.get_or_create(
                orgao=orgao,
                sigla=sigla,
                defaults={"nome": nome, "tipo": tipo, "ativo": True},
            )
            unidades.append(u)
        ouvidoria = unidades[0]

        assuntos = []
        for idx, nome_assunto in enumerate(ASSUNTOS_VE):
            a, _ = Assunto.todos_orgaos.get_or_create(
                orgao=orgao,
                nome=nome_assunto,
                defaults={"unidade_padrao": unidades[idx % len(unidades)], "ativo": True},
            )
            assuntos.append(a)

        p_admin = _garantir_usuario_ve(
            orgao,
            ouvidoria,
            "admin_ve",
            "Admin Vila Esperança",
            "admin.ve@exemplo.gov.br",
            Papel.ADMIN_ORGAO,
            senha,
            exigir_totp=True,
        )
        p_ouv = _garantir_usuario_ve(
            orgao,
            ouvidoria,
            "ouvidor_ve",
            "Ouvidor Vila Esperança",
            "ouvidor.ve@exemplo.gov.br",
            Papel.OUVIDOR,
            senha,
            exigir_totp=True,
        )
        _garantir_usuario_ve(
            orgao,
            ouvidoria,
            "gestor_ve",
            "Gestor Vila Esperança",
            "gestor.ve@exemplo.gov.br",
            Papel.GESTOR,
            senha,
        )
        _garantir_usuario_ve(
            orgao,
            ouvidoria,
            "autoridade_ve",
            "Autoridade LAI Vila Esperança",
            "autoridade.ve@exemplo.gov.br",
            Papel.AUTORIDADE_RECURSO,
            senha,
        )
        _garantir_usuario_ve(
            orgao,
            unidades[1],
            "respondente_ve",
            "Respondente Vila Esperança",
            "respondente.ve@exemplo.gov.br",
            Papel.RESPONDENTE,
            senha,
        )

        PainelSalvo.todos_orgaos.get_or_create(
            orgao=orgao,
            nome="Semestre Vila Esperança",
            defaults={"criado_por": p_admin, "periodo_dias": 180, "compartilhado": True},
        )

        existentes = Manifestacao.todos_orgaos.filter(orgao=orgao).count()
        if existentes < 300:
            rng = random.Random(2026)
            hoje = timezone.localdate()
            ano_atual = hoje.year
            codigo_hash = make_password("VE202600")
            solicitante_demo, _ = Solicitante.todos_orgaos.get_or_create(
                orgao=orgao,
                email="cidadao.ve@exemplo.com",
                defaults={
                    "tipo_pessoa": "fisica",
                    "nome": "Cidadão Demonstrativo VE",
                    "endereco": enderecos[0],
                    "termo_lgpd_versao": termo,
                    "consentimento_em": timezone.now(),
                    "origem": "portal",
                },
            )
            tipos = list(TipoManifestacao.values)
            canais = [
                CanalManifestacao.WEB,
                CanalManifestacao.WHATSAPP,
                CanalManifestacao.PRESENCIAL,
                CanalManifestacao.TELEFONE,
                CanalManifestacao.EMAIL,
            ]
            estados = [
                EstadoInterno.ABERTA,
                EstadoInterno.EM_ANALISE,
                EstadoInterno.EM_ANDAMENTO,
                EstadoInterno.PENDENTE,
                EstadoInterno.RESPONDIDA,
                EstadoInterno.ENCERRADA,
                EstadoInterno.EM_RECURSO,
            ]

            for seq in range(existentes + 1, 301):
                dias_atras = rng.randint(0, 179)
                data_reg = hoje - timedelta(days=dias_atras)
                criado_em = timezone.make_aware(datetime.combine(data_reg, time(9, seq % 60)))
                tipo = tipos[seq % len(tipos)]
                fluxo = (
                    FluxoManifestacao.LAI
                    if tipo == TipoManifestacao.PEDIDO_INFORMACAO
                    else FluxoManifestacao.OUVIDORIA
                )
                status = estados[seq % len(estados)]
                assunto = assuntos[seq % len(assuntos)]
                prazo_dias = 20 if fluxo == FluxoManifestacao.LAI else 30
                prazo_final = data_reg + timedelta(days=prazo_dias)
                respondida_em = None
                encerrada_em = None
                if status in (EstadoInterno.RESPONDIDA, EstadoInterno.ENCERRADA):
                    atraso = 0 if seq % 5 != 0 else 6
                    data_resp = data_reg + timedelta(days=min(prazo_dias + atraso, 40))
                    respondida_em = timezone.make_aware(datetime.combine(data_resp, time(16, 0)))
                if status == EstadoInterno.ENCERRADA:
                    encerrada_em = respondida_em

                ident = ModoIdentificacao.ANONIMA if seq % 4 == 0 else ModoIdentificacao.IDENTIFICADA
                sol = None if ident == ModoIdentificacao.ANONIMA else solicitante_demo
                proto = f"{ano_atual}{seq:06d}"

                manif = Manifestacao.todos_orgaos.create(
                    orgao=orgao,
                    protocolo=proto,
                    codigo_acesso_hash=codigo_hash,
                    fluxo=fluxo,
                    tipo=tipo,
                    assunto=assunto,
                    canal=canais[seq % len(canais)],
                    identificacao=ident,
                    solicitante=sol,
                    descricao=f"Demanda sintética #{seq} referente a {assunto.nome}.",
                    local_ocorrencia=enderecos[seq % len(enderecos)],
                    status=status,
                    prazo_final=prazo_final,
                    criado_em=criado_em,
                    respondida_em=respondida_em,
                    encerrada_em=encerrada_em,
                )
                Tramite.todos_orgaos.create(
                    orgao=orgao,
                    manifestacao=manif,
                    evento=EventoTramite.REGISTRO,
                    autor_pessoa=p_ouv,
                    texto="Registro inicial do cenário demonstrativo Vila Esperança.",
                    visivel_cidadao=True,
                )
                if seq % 2 == 0:
                    Encaminhamento.todos_orgaos.create(
                        orgao=orgao,
                        manifestacao=manif,
                        de_unidade=ouvidoria,
                        de_pessoa=p_ouv,
                        para_unidade=unidades[1 + (seq % (len(unidades) - 1))],
                        despacho="Análise técnica do setor.",
                        prazo_final=data_reg + timedelta(days=20),
                        situacao=(
                            SituacaoEncaminhamento.RESPONDIDO
                            if respondida_em
                            else SituacaoEncaminhamento.PENDENTE
                        ),
                    )
                if respondida_em and seq % 3 == 0:
                    token_hash = hashlib.sha256(f"ve-pesq-{proto}".encode()).hexdigest()
                    PesquisaSatisfacao.todos_orgaos.create(
                        orgao=orgao,
                        manifestacao=manif,
                        token_hash=token_hash,
                        nota=rng.randint(2, 5),
                        resolvido=(seq % 4 != 0),
                        comentario="Avaliação sintética.",
                        respondido_em=respondida_em + timedelta(days=1),
                    )

            SequenciaProtocolo.todos_orgaos.update_or_create(
                orgao=orgao,
                ano=ano_atual,
                defaults={"ultimo_numero": 300},
            )

        atualizar_camada_analitica()
        self.stdout.write(
            self.style.SUCCESS("Seed Vila Esperança concluído: 12 setores, 40 assuntos, 300 manifestações.")
        )
