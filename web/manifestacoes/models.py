from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from nucleo.managers import OrgaoManager
from nucleo.models import EstadoInterno


class TipoPessoa(models.TextChoices):
    """Natureza jurídica do solicitante (pessoa física ou jurídica)."""

    FISICA = "fisica", "Pessoa física"
    JURIDICA = "juridica", "Pessoa jurídica"


class OrigemSolicitante(models.TextChoices):
    """Canal inicial de criação do cadastro do solicitante."""

    PORTAL = "portal", "Portal público"
    INTERNO = "interno", "Atendimento interno"


class TipoContato(models.TextChoices):
    """Tipos de contato extra armazenados em 3FN para o solicitante."""

    TELEFONE = "telefone", "Telefone"
    WHATSAPP = "whatsapp", "WhatsApp"
    EMAIL = "email", "E-mail"


class FluxoManifestacao(models.TextChoices):
    """Regime legal aplicável à demanda (Ouvidoria ou LAI)."""

    OUVIDORIA = "ouvidoria", "Ouvidoria (Lei 13.460/2017)"
    LAI = "lai", "Acesso à Informação (Lei 12.527/2011)"


class TipoManifestacao(models.TextChoices):
    """Tipos legais de manifestação e pedido de acesso à informação."""

    RECLAMACAO = "reclamacao", "Reclamação"
    DENUNCIA = "denuncia", "Denúncia"
    SUGESTAO = "sugestao", "Sugestão"
    ELOGIO = "elogio", "Elogio"
    SOLICITACAO = "solicitacao", "Solicitação"
    PEDIDO_INFORMACAO = "pedido_informacao", "Pedido de informação (LAI)"


class CanalManifestacao(models.TextChoices):
    """Canal de entrada da manifestação."""

    WEB = "web", "Portal web"
    WHATSAPP = "whatsapp", "WhatsApp"
    EMAIL = "email", "E-mail"
    PRESENCIAL = "presencial", "Presencial"
    TELEFONE = "telefone", "Telefone"
    APP = "app", "Aplicativo"


class ModoIdentificacao(models.TextChoices):
    """Nível de proteção de identidade escolhido pelo cidadão."""

    IDENTIFICADA = "identificada", "Identificada"
    SIGILOSA = "sigilosa", "Sigilosa"
    ANONIMA = "anonima", "Anônima"


class PerfilManifestante(models.TextChoices):
    """Vínculo declarado do manifestante com o órgão público."""

    MUNICIPE = "municipe", "Munícipe / Cidadão"
    COLABORADOR = "colaborador", "Colaborador / Servidor"
    FORNECEDOR = "fornecedor", "Fornecedor"
    OUTRO = "outro", "Outro"


class EventoTramite(models.TextChoices):
    """Eventos canônicos da linha do tempo imutável de trâmites."""

    REGISTRO = "registro", "Registro"
    TRIAGEM = "triagem", "Triagem"
    ENCAMINHAMENTO = "encaminhamento", "Encaminhamento"
    REENCAMINHAMENTO = "reencaminhamento", "Reencaminhamento"
    DEVOLUCAO = "devolucao", "Devolução"
    RESPOSTA_INTERMEDIARIA = "resposta_intermediaria", "Resposta intermediária"
    PEDIDO_COMPLEMENTACAO = "pedido_complementacao", "Pedido de complementação"
    COMPLEMENTACAO_RECEBIDA = "complementacao_recebida", "Complementação recebida"
    PRORROGACAO = "prorrogacao", "Prorrogação de prazo"
    RESPOSTA_CONCLUSIVA = "resposta_conclusiva", "Resposta conclusiva"
    RECURSO = "recurso", "Recurso LAI"
    DECISAO_RECURSO = "decisao_recurso", "Decisão de recurso"
    ENCERRAMENTO = "encerramento", "Encerramento"
    REABERTURA = "reabertura", "Reabertura"
    NOTA_INTERNA = "nota_interna", "Nota interna"


class OrigemAnexo(models.TextChoices):
    """Origem do envio do arquivo anexo."""

    CIDADAO = "cidadao", "Cidadão"
    SERVIDOR = "servidor", "Servidor"


class SituacaoEncaminhamento(models.TextChoices):
    """Situação individual de cada encaminhamento na cadeia de tramitação (RF-TRA-08)."""

    PENDENTE = "pendente", "Pendente"
    EM_TRATAMENTO = "em_tratamento", "Em tratamento"
    RESPONDIDO = "respondido", "Respondido"
    DEVOLVIDO = "devolvido", "Devolvido"
    REENCAMINHADO = "reencaminhado", "Reencaminhado"
    VENCIDO = "vencido", "Vencido"


class ResultadoParecer(models.TextChoices):
    """Classificação estruturada do parecer de conclusão de encaminhamento (RF-TRA-10)."""

    RESOLVIDO = "resolvido", "Resolvido"
    PRECISA_OUTRA_UNIDADE = "precisa_outra_unidade", "Precisa de outra unidade"
    FORA_ATRIBUICAO = "fora_atribuicao", "Fora da atribuição"
    AGUARDANDO_TERCEIRO = "aguardando_terceiro", "Aguardando terceiro"


class TipoResposta(models.TextChoices):
    """Natureza da resposta registrada pela ouvidoria ao cidadão (RN-ATE-04, RN-ATE-05)."""

    INTERMEDIARIA = "intermediaria", "Resposta intermediária"
    CONCLUSIVA = "conclusiva", "Resposta conclusiva"


class MeioResposta(models.TextChoices):
    """Meio pelo qual a resposta oficial foi disponibilizada ao cidadão."""

    PORTAL = "portal", "Portal web"
    EMAIL = "email", "E-mail"
    PRESENCIAL = "presencial", "Presencial"
    TELEFONE = "telefone", "Telefone"


class TipoVinculo(models.TextChoices):
    """Tipos de relacionamento entre manifestações (RF-TRA-05)."""

    MESMO_FATO = "mesmo_fato", "Mesmo fato"
    MESMO_MANIFESTANTE = "mesmo_manifestante", "Mesmo manifestante"
    MESMO_ASSUNTO = "mesmo_assunto", "Mesmo assunto"
    MESMO_LOCAL = "mesmo_local", "Mesmo local"
    DUPLICADA = "duplicada", "Duplicada"
    DESDOBRAMENTO = "desdobramento", "Desdobramento"


class OrigemVinculo(models.TextChoices):
    """Origem da criação do vínculo entre manifestações."""

    MANUAL = "manual", "Manual"
    SUGERIDO = "sugerido", "Sugerido"


class NivelAlertaPrazo(models.TextChoices):
    """Nível do semáforo e alertas automáticos de prazo (RF-PRZ-06)."""

    VERDE = "verde", "No prazo"
    AMARELO = "amarelo", "Atenção (até 5 dias)"
    LARANJA = "laranja", "Urgente (1 dia)"
    VERMELHO = "vermelho", "Vencido"


class SituacaoRecursoLai(models.TextChoices):
    """Situação da tramitação do recurso em pedidos LAI (RN-REC-02)."""

    ABERTO = "aberto", "Em análise"
    DEFERIDO = "deferido", "Deferido"
    INDEFERIDO = "indeferido", "Indeferido"
    PARCIALMENTE_DEFERIDO = "parcialmente_deferido", "Parcialmente deferido"


class DestinatarioAlerta(models.TextChoices):
    """Público interno destinatário de um alerta diário de prazo (RF-PRZ-06)."""

    OUVIDOR = "ouvidor", "Ouvidor"
    SETOR = "setor", "Setor responsável"


class StatusJob(models.TextChoices):
    """Estado de execução de tarefa agendada no cron/banco (E4)."""

    PENDENTE = "pendente", "Pendente"
    EM_EXECUCAO = "em_execucao", "Em execução"
    CONCLUIDO = "concluido", "Concluído"
    ERRO = "erro", "Erro"


class TermoLgpdVersao(models.Model):
    """Versão histórica e imutável do termo de consentimento LGPD do órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da versão do termo de consentimento LGPD.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="termos_lgpd",
        db_comment="Identificador do órgão titular do termo LGPD.",
    )
    versao = models.CharField(
        max_length=20,
        db_comment="Identificador da versão do termo (ex.: v1.0).",
    )
    texto = models.TextField(
        db_comment="Texto integral da versão do termo apresentado ao cidadão.",
    )
    publicado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de publicação desta versão do termo.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se esta é a versão vigente para novos aceites.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "termos_lgpd_versoes"
        db_table_comment = "Versões publicadas do termo de consentimento LGPD por órgão."
        verbose_name = "Versão do termo LGPD"
        verbose_name_plural = "Versões do termo LGPD"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "ativo"], name="idx_termos_lgpd_orgao_ativo")]
        constraints = [
            models.UniqueConstraint(fields=["orgao", "versao"], name="uq_termos_lgpd_orgao_versao"),
        ]

    def __str__(self) -> str:
        return f"{self.orgao_id} - {self.versao}"


class Solicitante(models.Model):
    """Pessoa física ou jurídica solicitante vinculada a manifestações não anônimas."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do solicitante dentro do órgão.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="solicitantes",
        db_comment="Identificador do órgão ao qual o solicitante pertence.",
    )
    tipo_pessoa = models.CharField(
        max_length=15,
        choices=TipoPessoa.choices,
        default=TipoPessoa.FISICA,
        db_comment="Classificação do solicitante como pessoa física ou jurídica.",
    )
    nome = models.CharField(
        max_length=200,
        db_comment="Nome completo ou razão social do solicitante.",
    )
    cpf_cifrado = models.TextField(
        blank=True,
        default="",
        db_comment="CPF cifrado em repouso para proteção de dados pessoais.",
    )
    cpf_hash = models.CharField(
        max_length=64,
        blank=True,
        default="",
        db_index=True,
        db_comment="Resumo HMAC-SHA256 do CPF para localização de recorrentes sem expor o número.",
    )
    cnpj = models.CharField(
        max_length=14,
        blank=True,
        default="",
        db_index=True,
        db_comment="CNPJ da pessoa jurídica armazenado como texto de 14 dígitos numéricos.",
    )
    email = models.EmailField(
        blank=True,
        default="",
        db_comment="E-mail principal informado pelo solicitante para notificações.",
    )
    endereco = models.ForeignKey(
        "nucleo.Endereco",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="solicitantes",
        db_comment="Endereço normalizado em 3FN do solicitante (separado do local da ocorrência).",
    )
    termo_lgpd_versao = models.ForeignKey(
        TermoLgpdVersao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="solicitantes",
        db_comment="Versão específica do termo LGPD aceita pelo solicitante.",
    )
    consentimento_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora exatas em que o solicitante registrou aceite LGPD.",
    )
    origem = models.CharField(
        max_length=15,
        choices=OrigemSolicitante.choices,
        default=OrigemSolicitante.PORTAL,
        db_comment="Origem do cadastro do solicitante (portal público ou atendimento interno).",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do cadastro do solicitante.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "solicitantes"
        db_table_comment = "Solicitantes (pessoa física ou jurídica) de manifestações não anônimas."
        verbose_name = "Solicitante"
        verbose_name_plural = "Solicitantes"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "cpf_hash"], name="idx_solicitantes_orgao_cpf"),
            models.Index(fields=["orgao", "cnpj"], name="idx_solicitantes_orgao_cnpj"),
            models.Index(fields=["endereco"], name="idx_solicitantes_endereco"),
            models.Index(fields=["termo_lgpd_versao"], name="idx_solicitantes_termo_lgpd"),
        ]

    def __str__(self) -> str:
        return self.nome


class SolicitanteContato(models.Model):
    """Telefones, WhatsApp e e-mails extras do solicitante normalizados em 3FN."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do meio de contato do solicitante.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="contatos_solicitantes",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    solicitante = models.ForeignKey(
        Solicitante,
        on_delete=models.CASCADE,
        related_name="contatos",
        db_comment="Identificador do solicitante titular do contato.",
    )
    tipo = models.CharField(
        max_length=20,
        choices=TipoContato.choices,
        db_comment="Tipo do canal de contato (telefone, whatsapp ou email).",
    )
    valor = models.CharField(
        max_length=120,
        db_comment="Número ou endereço de contato armazenado como texto sem máscara fixa.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "solicitante_contatos"
        db_table_comment = "Contatos adicionais normalizados em 3FN para cada solicitante."
        verbose_name = "Contato do solicitante"
        verbose_name_plural = "Contatos dos solicitantes"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "valor"], name="idx_sol_contatos_orgao_valor"),
            models.Index(fields=["solicitante"], name="idx_sol_contatos_solicitante"),
        ]

    def __str__(self) -> str:
        return f"{self.tipo}: {self.valor}"


class SequenciaProtocolo(models.Model):
    """Contador sequencial anual por órgão para geração atômica de protocolos."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da sequência anual de protocolo do órgão.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="sequencias_protocolo",
        db_comment="Identificador do órgão dono da numeração sequencial.",
    )
    ano = models.PositiveSmallIntegerField(
        db_comment="Ano de referência (AAAA) da numeração do protocolo.",
    )
    ultimo_numero = models.PositiveIntegerField(
        default=0,
        db_comment="Último número sequencial emitido no ano para o órgão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "sequencias_protocolo"
        db_table_comment = "Controle atômico de numeração sequencial de protocolos por órgão e ano."
        verbose_name = "Sequência de protocolo"
        verbose_name_plural = "Sequências de protocolo"
        default_manager_name = "todos_orgaos"
        constraints = [
            models.UniqueConstraint(fields=["orgao", "ano"], name="uq_sequencias_orgao_ano"),
        ]

    def __str__(self) -> str:
        return f"{self.orgao_id}/{self.ano}: {self.ultimo_numero}"


class Manifestacao(models.Model):
    """Manifestação de ouvidoria ou pedido de acesso à informação (LAI)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da manifestação ou pedido LAI.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="manifestacoes",
        db_comment="Identificador do órgão destinatário da manifestação.",
    )
    protocolo = models.CharField(
        max_length=10,
        db_comment="Número de protocolo único no órgão no formato AAAA + 6 dígitos.",
    )
    codigo_acesso_hash = models.CharField(
        max_length=128,
        db_comment="Hash seguro do código de acesso de 8 caracteres para consulta sem login.",
    )
    fluxo = models.CharField(
        max_length=15,
        choices=FluxoManifestacao.choices,
        default=FluxoManifestacao.OUVIDORIA,
        db_comment="Regime legal que rege prazos e recursos (ouvidoria ou lai).",
    )
    tipo = models.CharField(
        max_length=25,
        choices=TipoManifestacao.choices,
        db_comment="Tipo legal da demanda (reclamação, denúncia, sugestão, elogio, solicitação ou LAI).",
    )
    assunto = models.ForeignKey(
        "nucleo.Assunto",
        on_delete=models.PROTECT,
        related_name="manifestacoes",
        db_comment="Assunto temático selecionado para classificação e roteamento.",
    )
    canal = models.CharField(
        max_length=20,
        choices=CanalManifestacao.choices,
        default=CanalManifestacao.WEB,
        db_comment="Canal de entrada pelo qual a manifestação foi registrada.",
    )
    identificacao = models.CharField(
        max_length=15,
        choices=ModoIdentificacao.choices,
        db_comment="Modo de identificação escolhido (identificada, sigilosa ou anonima).",
    )
    perfil_manifestante = models.CharField(
        max_length=20,
        choices=PerfilManifestante.choices,
        default=PerfilManifestante.MUNICIPE,
        db_comment="Perfil do manifestante em relação ao órgão público.",
    )
    solicitante = models.ForeignKey(
        Solicitante,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="manifestacoes",
        db_comment="Referência ao solicitante; obrigatoriamente nulo em manifestação anônima.",
    )
    descricao = models.TextField(
        db_comment="Relato original registrado pelo cidadão (imutável após o registro).",
    )
    local_ocorrencia = models.ForeignKey(
        "nucleo.Endereco",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ocorrencias",
        db_comment="Endereço normalizado em 3FN do local da ocorrência (separado do solicitante).",
    )
    local_complemento = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_comment="Número ou complemento informado para o local da ocorrência.",
    )
    local_referencia = models.CharField(
        max_length=200,
        blank=True,
        default="",
        db_comment="Ponto de referência textual para localização da ocorrência.",
    )
    local_lat = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Latitude exata do ponto marcado ou capturado na ocorrência (WGS84).",
    )
    local_lng = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Longitude exata do ponto marcado ou capturado na ocorrência (WGS84).",
    )
    local_precisao_metros = models.PositiveIntegerField(
        null=True,
        blank=True,
        db_comment="Precisão em metros da localização capturada no dispositivo do cidadão.",
    )
    regiao = models.ForeignKey(
        "nucleo.Regiao",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="manifestacoes",
        db_comment="Região administrativa inferida ou associada ao local da ocorrência.",
    )
    status = models.CharField(
        max_length=30,
        choices=EstadoInterno.choices,
        default=EstadoInterno.ABERTA,
        db_comment="Estado interno canônico da manifestação no motor de fluxo e prazos.",
    )
    prazo_final = models.DateField(
        db_comment="Data limite vigente para resposta conclusiva ao cidadão.",
    )
    prorrogada = models.BooleanField(
        default=False,
        db_comment="Indica se a prorrogação legal única já foi utilizada.",
    )
    suspensa_desde = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora do início da suspensão de prazo aguardando complementação.",
    )
    dias_suspensos = models.PositiveIntegerField(
        default=0,
        db_comment="Total acumulado de dias em que o prazo ficou suspenso.",
    )
    criado_em = models.DateTimeField(
        default=timezone.now,
        db_comment="Data e hora de registro oficial da manifestação.",
    )
    respondida_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora do envio da resposta conclusiva ao cidadão.",
    )
    encerrada_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora de encerramento definitivo da manifestação.",
    )
    classificacao_original_tipo = models.CharField(
        max_length=25,
        blank=True,
        default="",
        db_comment="Tipo legal original preservado antes da primeira reclassificação na triagem (RF-ATE-03).",
    )
    classificacao_original_assunto = models.ForeignKey(
        "nucleo.Assunto",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="manifestacoes_classificacao_original",
        db_comment="Assunto original preservado antes da primeira reclassificação na triagem (RF-ATE-03).",
    )
    manifestacao_principal = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="duplicadas",
        db_comment="Manifestação principal à qual esta duplicada foi unificada na triagem (RF-ATE-03).",
    )
    dias_prorrogados = models.PositiveIntegerField(
        default=0,
        db_comment=(
            "Quantidade de dias adicionados por prorrogação única autorizada pelo ouvidor (RN-PRZ-02)."
        ),
    )
    prazo_complementacao_final = models.DateField(
        null=True,
        blank=True,
        db_comment="Data limite para o cidadão responder ao pedido de complementação (RN-PRZ-05).",
    )
    alerta_prazo = models.CharField(
        max_length=15,
        choices=NivelAlertaPrazo.choices,
        default=NivelAlertaPrazo.VERDE,
        db_comment="Nível do semáforo atualizado pelo processo diário de prazos (RF-PRZ-06).",
    )
    ciencia_resposta_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora da primeira ciência da resposta pelo cidadão (marco inicial do recurso LAI).",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "manifestacoes"
        db_table_comment = "Registros de ouvidoria e pedidos de acesso à informação (LAI)."
        verbose_name = "Manifestação"
        verbose_name_plural = "Manifestações"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "status", "prazo_final"], name="idx_manif_orgao_status_prazo"),
            models.Index(fields=["assunto"], name="idx_manif_assunto"),
            models.Index(fields=["solicitante"], name="idx_manif_solicitante"),
            models.Index(fields=["local_ocorrencia"], name="idx_manif_local_ocorrencia"),
            models.Index(fields=["regiao"], name="idx_manif_regiao"),
            models.Index(fields=["classificacao_original_assunto"], name="idx_manif_class_orig_assunto"),
            models.Index(fields=["manifestacao_principal"], name="idx_manif_principal"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["orgao", "protocolo"], name="uq_manifestacoes_orgao_protocolo"),
            models.CheckConstraint(
                condition=~Q(identificacao="anonima", solicitante__isnull=False),
                name="ck_manifestacoes_anonima_sem_solicitante",
            ),
            models.CheckConstraint(
                condition=~Q(fluxo="lai", identificacao="anonima"),
                name="ck_manifestacoes_lai_nao_anonima",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.protocolo} ({self.get_status_display()})"


class ValorCampoFormulario(models.Model):
    """Valor tipado em 3FN para campos extras configurados pelo órgão na manifestação."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do valor preenchido em campo extra do formulário.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="valores_campos_formulario",
        db_comment="Identificador do órgão para isolamento direto por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="valores_campos",
        db_comment="Identificador da manifestação à qual o valor pertence.",
    )
    campo = models.ForeignKey(
        "nucleo.CampoFormulario",
        on_delete=models.PROTECT,
        related_name="valores",
        db_comment="Definição do campo do formulário respondido.",
    )
    valor_texto = models.TextField(
        blank=True,
        default="",
        db_comment="Valor preenchido quando o campo é do tipo texto.",
    )
    valor_data = models.DateField(
        null=True,
        blank=True,
        db_comment="Valor preenchido quando o campo é do tipo data.",
    )
    opcao = models.ForeignKey(
        "nucleo.CampoFormularioOpcao",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="valores",
        db_comment="Opção selecionada quando o campo é do tipo lista.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "valor_campo"
        db_table_comment = "Valores tipados em 3FN dos campos extras configurados por manifestação."
        verbose_name = "Valor de campo extra"
        verbose_name_plural = "Valores de campos extras"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_valor_campo_orgao"),
            models.Index(fields=["campo"], name="idx_valor_campo_campo"),
            models.Index(fields=["opcao"], name="idx_valor_campo_opcao"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["manifestacao", "campo"], name="uq_valor_campo_manif_campo"),
        ]

    def __str__(self) -> str:
        return f"Campo {self.campo_id} da manifestação {self.manifestacao_id}"


class Tramite(models.Model):
    """Registro histórico imutável (somente inclusão) de eventos da manifestação."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do evento na linha do tempo da manifestação.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="tramites",
        db_comment="Identificador do órgão para isolamento direto por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="tramites",
        db_comment="Identificador da manifestação à qual o trâmite pertence.",
    )
    evento = models.CharField(
        max_length=35,
        choices=EventoTramite.choices,
        db_comment="Tipo de evento ocorrido na linha do tempo da manifestação.",
    )
    encaminhamento = models.ForeignKey(
        "Encaminhamento",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tramites",
        db_comment="Encaminhamento específico associado ao evento na cadeia de tramitação (E3).",
    )
    autor_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tramites_registrados",
        db_comment="Pessoa da equipe autora do trâmite (nulo quando ação do cidadão).",
    )
    texto = models.TextField(
        db_comment="Descrição ou despacho registrado no trâmite.",
    )
    visivel_cidadao = models.BooleanField(
        default=False,
        db_comment="Indica se este trâmite pode ser exibido ao cidadão na consulta pública.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora exatas em que o trâmite foi registrado.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "tramites"
        db_table_comment = "Histórico imutável (somente inclusão) de eventos de cada manifestação."
        verbose_name = "Trâmite"
        verbose_name_plural = "Trâmites"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_tramites_orgao"),
            models.Index(fields=["manifestacao", "criado_em"], name="idx_tramites_manif_dt"),
            models.Index(fields=["autor_pessoa"], name="idx_tramites_autor"),
            models.Index(fields=["encaminhamento"], name="idx_tramites_encaminhamento"),
        ]

    def __str__(self) -> str:
        return f"{self.evento} ({self.manifestacao_id})"


class Anexo(models.Model):
    """Metadados de arquivo anexo armazenado em bucket privado fora da camada web."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do anexo da manifestação.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="anexos",
        db_comment="Identificador do órgão para isolamento direto por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="anexos",
        db_comment="Identificador da manifestação vinculada ao arquivo.",
    )
    tramite = models.ForeignKey(
        Tramite,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="anexos",
        db_comment="Trâmite específico ao qual o arquivo foi anexado, quando aplicável.",
    )
    storage_path = models.CharField(
        max_length=500,
        db_comment="Caminho lógico do objeto no armazenamento privado na região Brasil.",
    )
    nome_original = models.CharField(
        max_length=255,
        db_comment="Nome original do arquivo informado no envio.",
    )
    mime_detectado = models.CharField(
        max_length=100,
        db_comment="Tipo MIME real identificado pela assinatura binária (magic bytes).",
    )
    tamanho_bytes = models.PositiveIntegerField(
        db_comment="Tamanho exato do arquivo em bytes (máximo 10 MB).",
    )
    origem = models.CharField(
        max_length=15,
        choices=OrigemAnexo.choices,
        default=OrigemAnexo.CIDADAO,
        db_comment="Indica se o anexo foi enviado pelo cidadão ou por servidor.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de registro do anexo.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "anexos"
        db_table_comment = "Anexos validados por conteúdo real e armazenados em bucket privado."
        verbose_name = "Anexo"
        verbose_name_plural = "Anexos"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_anexos_orgao"),
            models.Index(fields=["manifestacao"], name="idx_anexos_manifestacao"),
            models.Index(fields=["tramite"], name="idx_anexos_tramite"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(tamanho_bytes__lte=10485760),
                name="ck_anexos_max_10mb",
            )
        ]

    def __str__(self) -> str:
        return self.nome_original


class UploadAssinado(models.Model):
    """Autorização temporária de upload por URL assinada sem expor credenciais de storage."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da solicitação de upload assinado.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="uploads_assinados",
        db_comment="Identificador do órgão associado ao upload.",
    )
    token_hash = models.CharField(
        max_length=128,
        unique=True,
        db_comment="Hash SHA-256 do token assinado de uso único para envio do anexo.",
    )
    storage_path = models.CharField(
        max_length=500,
        db_comment="Caminho reservado no bucket privado para gravação do arquivo.",
    )
    nome_original = models.CharField(
        max_length=255,
        db_comment="Nome original declarado para o arquivo.",
    )
    mime_esperado = models.CharField(
        max_length=100,
        db_comment="Tipo MIME permitido declarado para o upload.",
    )
    tamanho_max_bytes = models.PositiveIntegerField(
        default=10485760,
        db_comment="Limite máximo de tamanho autorizado para este upload em bytes.",
    )
    expira_em = models.DateTimeField(
        db_comment="Prazo curto de validade da URL assinada de upload.",
    )
    usado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que o upload assinado foi concluído.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de emissão da autorização de upload.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "uploads_assinados"
        db_table_comment = "Solicitações temporárias de upload assinado de anexos."
        verbose_name = "Upload assinado"
        verbose_name_plural = "Uploads assinados"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "expira_em"], name="idx_uploads_orgao_expira")]

    def __str__(self) -> str:
        return f"Upload {self.nome_original}"


class LimiteRequisicaoIp(models.Model):
    """Registro de eventos públicos por endereço IP para contenção de abuso (RNF-POR-08)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do evento contabilizado no controle de taxa.",
    )
    ip = models.GenericIPAddressField(
        db_comment="Endereço IP de origem da requisição pública.",
    )
    escopo = models.CharField(
        max_length=40,
        db_comment="Escopo da rota protegida (ex.: registro_publico, consulta_publica).",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora exatas da requisição contabilizada na janela deslizante.",
    )

    class Meta:
        db_table = "limites_requisicao_ip"
        db_table_comment = "Eventos de controle de taxa por IP em rotas públicas (RNF-POR-08)."
        verbose_name = "Limite de requisição por IP"
        verbose_name_plural = "Limites de requisição por IP"
        indexes = [models.Index(fields=["ip", "escopo", "criado_em"], name="idx_limites_ip_escopo_dt")]

    def __str__(self) -> str:
        return f"{self.ip} ({self.escopo})"


class Encaminhamento(models.Model):
    """Passo de tramitação em cadeia para unidade interna, pessoa ou ente externo."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do encaminhamento.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="encaminhamentos",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="encaminhamentos",
        db_comment="Identificador da manifestação encaminhada.",
    )
    encaminhamento_origem = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reencaminhamentos",
        db_comment="Encaminhamento anterior que originou este reencaminhamento na cadeia (RF-TRA-06).",
    )
    de_unidade = models.ForeignKey(
        "nucleo.Unidade",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaminhamentos_enviados",
        db_comment="Unidade remetente do encaminhamento.",
    )
    de_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaminhamentos_enviados",
        db_comment="Pessoa que realizou o envio (nulo quando roteamento automático na entrada).",
    )
    para_unidade = models.ForeignKey(
        "nucleo.Unidade",
        on_delete=models.PROTECT,
        related_name="encaminhamentos_recebidos",
        db_comment="Unidade interna ou ente externo destinatário do encaminhamento.",
    )
    para_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaminhamentos_recebidos",
        db_comment="Pessoa específica designada no destino, quando indicada (RF-TRA-01).",
    )
    despacho = models.TextField(
        db_comment="Orientação ou motivo obrigatório do encaminhamento, reencaminhamento ou devolução.",
    )
    prazo_final = models.DateField(
        db_comment="Prazo próprio do encaminhamento sem alterar o prazo legal da manifestação (RN-TRA-02).",
    )
    situacao = models.CharField(
        max_length=20,
        choices=SituacaoEncaminhamento.choices,
        default=SituacaoEncaminhamento.PENDENTE,
        db_comment=(
            "Situação própria do encaminhamento "
            "(pendente, em_tratamento, respondido, devolvido, reencaminhado, vencido)."
        ),
    )
    automatico = models.BooleanField(
        default=False,
        db_comment="Indica se o encaminhamento foi gerado automaticamente pelo assunto (RF-ATE-13).",
    )
    parecer_resultado = models.CharField(
        max_length=30,
        choices=ResultadoParecer.choices,
        blank=True,
        default="",
        db_comment="Resultado estruturado do parecer devolvido pela unidade destinatária (RF-TRA-10).",
    )
    parecer_texto = models.TextField(
        blank=True,
        default="",
        db_comment="Texto do parecer técnico ou justificativa de devolução da unidade.",
    )
    visto_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que a unidade ou responsável abriu este encaminhamento pela primeira vez.",
    )
    visto_por = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encaminhamentos_vistos",
        db_comment="Pessoa da unidade que registrou a ciência inicial do encaminhamento.",
    )
    respondido_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora de conclusão ou devolução do encaminhamento.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do encaminhamento.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "encaminhamentos"
        db_table_comment = (
            "Cadeia de encaminhamentos, reencaminhamentos e devoluções entre ouvidoria, setores e entes."
        )
        verbose_name = "Encaminhamento"
        verbose_name_plural = "Encaminhamentos"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "para_unidade", "situacao"], name="idx_enc_orgao_unid_sit"),
            models.Index(fields=["manifestacao", "criado_em"], name="idx_enc_manif_dt"),
            models.Index(fields=["encaminhamento_origem"], name="idx_enc_origem"),
            models.Index(fields=["de_unidade"], name="idx_enc_de_unidade"),
            models.Index(fields=["de_pessoa"], name="idx_enc_de_pessoa"),
            models.Index(fields=["para_pessoa"], name="idx_enc_para_pessoa"),
            models.Index(fields=["visto_por"], name="idx_enc_visto_por"),
        ]

    def __str__(self) -> str:
        return f"Encaminhamento #{self.id} -> {self.para_unidade_id} ({self.situacao})"


class AcessoEncaminhamento(models.Model):
    """Token seguro de uso único e expiração para resposta de ente externo sem login (RN-TRA-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do acesso externo por token.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="acessos_encaminhamento",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    encaminhamento = models.ForeignKey(
        Encaminhamento,
        on_delete=models.CASCADE,
        related_name="acessos_externos",
        db_comment="Encaminhamento vinculado ao link seguro externo.",
    )
    token_hash = models.CharField(
        max_length=128,
        unique=True,
        db_comment="Hash SHA-256 do token entregue no link externo (nunca armazena token em claro).",
    )
    expira_em = models.DateTimeField(
        db_comment="Data e hora limite em que o link seguro permanece válido.",
    )
    usado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que o ente externo enviou resposta/devolução invalidando o link.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de emissão do link externo.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "acessos_encaminhamento"
        db_table_comment = (
            "Tokens de uso único e validade temporária para resposta de entes externos sem login."
        )
        verbose_name = "Acesso externo de encaminhamento"
        verbose_name_plural = "Acessos externos de encaminhamento"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "expira_em"], name="idx_acesso_enc_orgao_exp"),
            models.Index(fields=["encaminhamento"], name="idx_acesso_enc_enc"),
        ]

    def __str__(self) -> str:
        return f"Acesso externo enc #{self.encaminhamento_id}"


class Resposta(models.Model):
    """Respostas intermediárias e conclusivas registradas pela ouvidoria em 3FN (RN-ATE-04, RN-ATE-05)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da resposta registrada.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="respostas",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="respostas",
        db_comment="Manifestação à qual a resposta pertence.",
    )
    tipo = models.CharField(
        max_length=20,
        choices=TipoResposta.choices,
        db_comment="Natureza da resposta ao cidadão (intermediaria ou conclusiva).",
    )
    texto = models.TextField(
        db_comment="Conteúdo oficial da resposta disponibilizado ao cidadão.",
    )
    autor_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        related_name="respostas_enviadas",
        db_comment="Pessoa da ouvidoria que assinou e emitiu a resposta.",
    )
    meio = models.CharField(
        max_length=20,
        choices=MeioResposta.choices,
        default=MeioResposta.PORTAL,
        db_comment="Meio de entrega da resposta ao cidadão.",
    )
    justificativa_pendencia = models.TextField(
        blank=True,
        default="",
        db_comment="Justificativa obrigatória caso haja encaminhamento ainda não respondido na conclusão.",
    )
    enviada_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora em que a resposta foi registrada e enviada.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "respostas"
        db_table_comment = "Respostas intermediárias e conclusivas emitidas ao cidadão pela ouvidoria."
        verbose_name = "Resposta"
        verbose_name_plural = "Respostas"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "manifestacao"], name="idx_respostas_orgao_manif"),
            models.Index(fields=["autor_pessoa"], name="idx_respostas_autor"),
        ]

    def __str__(self) -> str:
        return f"Resposta {self.tipo} #{self.id}"


class ModeloResposta(models.Model):
    """Modelos padronizados de resposta por órgão com preenchimento automático de variáveis (RF-ATE-08)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do modelo de resposta.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="modelos_resposta",
        db_comment="Identificador do órgão dono do modelo de resposta.",
    )
    assunto = models.ForeignKey(
        "nucleo.Assunto",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="modelos_resposta",
        db_comment="Assunto opcional ao qual o modelo é recomendado.",
    )
    titulo = models.CharField(
        max_length=150,
        db_comment="Título curto do modelo para seleção rápida na tela de detalhe.",
    )
    corpo = models.TextField(
        db_comment="Texto do modelo aceitando variáveis como {nome}, {protocolo} e {prazo}.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se o modelo está ativo para uso no painel.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do modelo.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "modelos_resposta"
        db_table_comment = (
            "Modelos de resposta parametrizados por órgão com substituição automática de variáveis."
        )
        verbose_name = "Modelo de resposta"
        verbose_name_plural = "Modelos de resposta"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "ativo"], name="idx_modelos_resp_orgao_ativo"),
            models.Index(fields=["assunto"], name="idx_modelos_resp_assunto"),
        ]

    def __str__(self) -> str:
        return self.titulo


class MensagemInterna(models.Model):
    """Comunicação interna entre áreas e pessoas dentro da manifestação, invisível ao cidadão (RF-TRA-04)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da mensagem interna.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="mensagens_internas",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="mensagens_internas",
        db_comment="Manifestação à qual a conversa interna se refere.",
    )
    de_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        related_name="mensagens_enviadas",
        db_comment="Pessoa da equipe remetente da mensagem interna.",
    )
    para_unidade = models.ForeignKey(
        "nucleo.Unidade",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mensagens_recebidas",
        db_comment="Unidade destinatária da mensagem interna, quando direcionada a um setor.",
    )
    para_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mensagens_recebidas",
        db_comment="Pessoa destinatária específica da mensagem interna, quando indicada.",
    )
    texto = models.TextField(
        db_comment="Conteúdo da mensagem interna (nunca exposto na consulta pública do cidadão).",
    )
    lida_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que a mensagem interna foi marcada como lida.",
    )
    lida_por = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mensagens_lidas",
        db_comment="Pessoa que registrou a leitura da mensagem interna.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de envio da mensagem interna.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "mensagens_internas"
        db_table_comment = "Mensagens internas entre unidades e servidores, sempre ocultas ao cidadão."
        verbose_name = "Mensagem interna"
        verbose_name_plural = "Mensagens internas"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "manifestacao", "criado_em"], name="idx_msg_int_org_manif_dt"),
            models.Index(fields=["de_pessoa"], name="idx_msg_int_de_pessoa"),
            models.Index(fields=["para_unidade"], name="idx_msg_int_para_unidade"),
            models.Index(fields=["para_pessoa"], name="idx_msg_int_para_pessoa"),
            models.Index(fields=["lida_por"], name="idx_msg_int_lida_por"),
        ]

    def __str__(self) -> str:
        return f"Msg #{self.id} (manif {self.manifestacao_id})"


class VinculoManifestacao(models.Model):
    """Vínculo bidirecional entre duas manifestações do mesmo órgão (RF-TRA-05)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do vínculo entre manifestações.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="vinculos_manifestacoes",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    origem = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="vinculos_origem",
        db_comment="Manifestação de origem do relacionamento.",
    )
    destino = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="vinculos_destino",
        db_comment="Manifestação vinculada como destino do relacionamento.",
    )
    tipo = models.CharField(
        max_length=25,
        choices=TipoVinculo.choices,
        db_comment="Classificação do vínculo (mesmo_fato, mesmo_manifestante, duplicada etc.).",
    )
    justificativa = models.TextField(
        blank=True,
        default="",
        db_comment="Justificativa do ouvidor ao criar o vínculo entre as manifestações.",
    )
    criado_por = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        related_name="vinculos_criados",
        db_comment="Pessoa da equipe que criou ou confirmou o vínculo.",
    )
    origem_vinculo = models.CharField(
        max_length=15,
        choices=OrigemVinculo.choices,
        default=OrigemVinculo.MANUAL,
        db_comment="Indica se o vínculo foi criado manualmente ou aceito de sugestão.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do vínculo.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "vinculos"
        db_table_comment = "Relacionamentos entre manifestações do mesmo órgão (base do grafo de vínculos)."
        verbose_name = "Vínculo entre manifestações"
        verbose_name_plural = "Vínculos entre manifestações"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "origem"], name="idx_vinculos_orgao_origem"),
            models.Index(fields=["orgao", "destino"], name="idx_vinculos_orgao_destino"),
            models.Index(fields=["criado_por"], name="idx_vinculos_criado_por"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(origem=F("destino")),
                name="ck_vinculos_sem_autovinculo",
            ),
            models.UniqueConstraint(
                fields=["orgao", "origem", "destino", "tipo"],
                name="uq_vinculos_orgao_origem_destino_tipo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.origem_id} -> {self.destino_id} ({self.tipo})"


class CienciaManifestacao(models.Model):
    """Registro de ciência da primeira visualização de uma manifestação por um responsável (RF-ATE-11)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do registro de ciência.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="ciencias_manifestacoes",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="ciencias",
        db_comment="Manifestação visualizada pela pessoa da equipe.",
    )
    pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        related_name="ciencias_manifestacoes",
        db_comment="Pessoa que abriu a manifestação pela primeira vez.",
    )
    visto_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora da primeira abertura da manifestação pela pessoa.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "ciencias_manifestacao"
        db_table_comment = (
            "Registro de primeira visualização (ciência) de manifestações por pessoa da equipe."
        )
        verbose_name = "Ciência de manifestação"
        verbose_name_plural = "Ciências de manifestação"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "pessoa"], name="idx_ciencias_orgao_pessoa"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["manifestacao", "pessoa"],
                name="uq_ciencias_manif_pessoa",
            ),
        ]

    def __str__(self) -> str:
        return f"Ciência {self.manifestacao_id} por {self.pessoa_id}"


class AcessoDadoPessoal(models.Model):
    """Trilha imutável de revelação sob demanda de dados pessoais do solicitante (RN-ATE-12)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do registro de revelação de dado pessoal.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="acessos_dados_pessoais",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="acessos_dados_pessoais",
        db_comment="Manifestação cujo solicitante teve os dados revelados.",
    )
    solicitante = models.ForeignKey(
        Solicitante,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="acessos_dados_pessoais",
        db_comment="Solicitante cujos dados pessoais foram consultados.",
    )
    pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="revelacoes_dados_pessoais",
        db_comment="Pessoa da equipe que solicitou a revelação dos dados.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="revelacoes_dados_pessoais",
        db_comment="Usuário autenticado responsável pela visualização dos dados pessoais.",
    )
    motivo = models.TextField(
        db_comment="Justificativa obrigatória registrada antes de revelar nome, CPF ou contatos.",
    )
    ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        db_comment="Endereço IP do cliente no momento da revelação sob demanda.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora exatas em que os dados pessoais foram revelados.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "acessos_dados_pessoais"
        db_table_comment = "Log imutável de acessos autorizados a dados pessoais sob demanda (RN-ATE-12)."
        verbose_name = "Acesso a dado pessoal"
        verbose_name_plural = "Acessos a dados pessoais"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "manifestacao", "criado_em"], name="idx_acesso_dp_org_manif_dt"),
            models.Index(fields=["solicitante"], name="idx_acesso_dp_solicitante"),
            models.Index(fields=["pessoa"], name="idx_acesso_dp_pessoa"),
            models.Index(fields=["user"], name="idx_acesso_dp_user"),
        ]

    def __str__(self) -> str:
        return f"Revelação #{self.id} (manif {self.manifestacao_id})"


class VersaoPseudonimizada(models.Model):
    """Versão editada do relato sem identificadores pessoais entregue a entes externos e áreas (RN-TRA-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da versão pseudonimizada.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="versoes_pseudonimizadas",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.OneToOneField(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="versao_pseudonimizada",
        db_comment="Manifestação original protegida por esta versão pseudonimizada.",
    )
    texto_editado = models.TextField(
        db_comment="Texto do relato com nomes, documentos e contatos do solicitante suprimidos.",
    )
    autor_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="versoes_pseudonimizadas_criadas",
        db_comment="Pessoa da ouvidoria responsável pela revisão pseudonimizada.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação da versão pseudonimizada.",
    )
    atualizado_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última atualização da versão pseudonimizada.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "versoes_pseudonimizadas"
        db_table_comment = (
            "Versão pseudonimizada do relato entregue a entes externos e áreas sem expor o titular."
        )
        verbose_name = "Versão pseudonimizada"
        verbose_name_plural = "Versões pseudonimizadas"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_versao_pseudo_orgao"),
            models.Index(fields=["autor_pessoa"], name="idx_versao_pseudo_autor"),
        ]

    def __str__(self) -> str:
        return f"Versão pseudonimizada (manif {self.manifestacao_id})"


class RecursoLai(models.Model):
    """Recurso em pedido de acesso à informação (1ª ou 2ª instância, Lei 12.527/2011 art. 15)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do recurso LAI.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="recursos_lai",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="recursos_lai",
        db_comment="Pedido LAI objeto do recurso.",
    )
    instancia = models.PositiveSmallIntegerField(
        db_comment="Instância recursal (1 para primeira instância, 2 para segunda instância).",
    )
    recurso_anterior = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recursos_posteriores",
        db_comment="Recurso de 1ª instância que originou o recurso de 2ª instância.",
    )
    justificativa = models.TextField(
        db_comment="Razões apresentadas pelo cidadão para revisão da decisão anterior.",
    )
    prazo_decisao = models.DateField(
        db_comment="Data limite legal para a autoridade decidir este recurso (5 dias, art. 15 § único).",
    )
    situacao = models.CharField(
        max_length=25,
        choices=SituacaoRecursoLai.choices,
        default=SituacaoRecursoLai.ABERTO,
        db_comment="Situação atual do recurso (aberto, deferido, indeferido ou parcialmente_deferido).",
    )
    autoridade_pessoa = models.ForeignKey(
        "nucleo.Pessoa",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recursos_decididos",
        db_comment="Pessoa com papel de autoridade de recurso responsável pela decisão.",
    )
    decisao_texto = models.TextField(
        blank=True,
        default="",
        db_comment="Fundamentação escrita da decisão da autoridade competente.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora em que o cidadão interpôs o recurso.",
    )
    decidido_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que a autoridade registrou a decisão do recurso.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "recursos_lai"
        db_table_comment = "Recursos de pedidos de acesso à informação (LAI) em 1ª e 2ª instâncias."
        verbose_name = "Recurso LAI"
        verbose_name_plural = "Recursos LAI"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "situacao", "prazo_decisao"], name="idx_rec_lai_org_sit_prazo"),
            models.Index(fields=["recurso_anterior"], name="idx_rec_lai_anterior"),
            models.Index(fields=["autoridade_pessoa"], name="idx_rec_lai_autoridade"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["manifestacao", "instancia"],
                name="uq_recursos_lai_manif_instancia",
            ),
            models.CheckConstraint(
                condition=Q(instancia__in=[1, 2]),
                name="ck_recursos_lai_instancia_1_ou_2",
            ),
        ]

    def __str__(self) -> str:
        return f"Recurso LAI {self.instancia}ª inst. (manif {self.manifestacao_id})"


class AlertaPrazo(models.Model):
    """Alertas diários gerados pelo processo de monitoramento de prazos (RF-PRZ-06)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do alerta de prazo.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        related_name="alertas_prazo",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="alertas_prazo",
        db_comment="Manifestação monitorada quanto ao vencimento do prazo.",
    )
    encaminhamento = models.ForeignKey(
        Encaminhamento,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="alertas_prazo",
        db_comment="Encaminhamento específico associado ao alerta de setor, quando aplicável.",
    )
    nivel = models.CharField(
        max_length=15,
        choices=NivelAlertaPrazo.choices,
        db_comment="Faixa do alerta (amarelo = 5 dias, laranja = 1 dia, vermelho = vencimento).",
    )
    destinatario_tipo = models.CharField(
        max_length=15,
        choices=DestinatarioAlerta.choices,
        db_comment="Público interno avisado pelo alerta (ouvidor ou setor).",
    )
    unidade = models.ForeignKey(
        "nucleo.Unidade",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="alertas_prazo",
        db_comment="Unidade destinatária quando o alerta é direcionado ao setor.",
    )
    data_referencia = models.DateField(
        db_comment="Data de execução do processo diário que gerou o alerta.",
    )
    mensagem = models.TextField(
        db_comment="Texto descritivo do alerta exibido no painel interno.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora em que o alerta foi gravado.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "alertas_prazo"
        db_table_comment = "Alertas de vencimento de prazo emitidos para ouvidor e setores."
        verbose_name = "Alerta de prazo"
        verbose_name_plural = "Alertas de prazo"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "data_referencia", "nivel"], name="idx_alerta_org_dt_nivel"),
            models.Index(fields=["manifestacao"], name="idx_alerta_manif"),
            models.Index(fields=["encaminhamento"], name="idx_alerta_encaminhamento"),
            models.Index(fields=["unidade"], name="idx_alerta_unidade"),
        ]

    def __str__(self) -> str:
        return f"Alerta {self.nivel} ({self.destinatario_tipo}) manif {self.manifestacao_id}"


class JobAgendado(models.Model):
    """Fila e histórico simples de tarefas agendadas executadas por cron no PostgreSQL."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da execução do job.",
    )
    orgao = models.ForeignKey(
        "nucleo.Orgao",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="jobs",
        db_comment="Órgão alvo do job (nulo quando execução global abrangendo todos os órgãos).",
    )
    tipo = models.CharField(
        max_length=60,
        db_comment="Nome técnico da rotina agendada (ex.: processar_prazos_diarios).",
    )
    referencia = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_comment="Chave textual de referência da execução (ex.: data ISO processada).",
    )
    executar_em = models.DateTimeField(
        db_comment="Horário programado para execução do job.",
    )
    status = models.CharField(
        max_length=20,
        choices=StatusJob.choices,
        default=StatusJob.PENDENTE,
        db_comment="Estado atual do processamento do job.",
    )
    tentativas = models.PositiveSmallIntegerField(
        default=0,
        db_comment="Número de tentativas executadas até a conclusão ou falha.",
    )
    erro = models.TextField(
        blank=True,
        default="",
        db_comment="Mensagem de erro resumida em caso de falha.",
    )
    executado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que o job concluiu a execução.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do registro do job.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager(incluir_nulo=True)

    class Meta:
        db_table = "jobs"
        db_table_comment = "Fila simples e histórico de tarefas agendadas executadas por cron."
        verbose_name = "Job agendado"
        verbose_name_plural = "Jobs agendados"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["status", "executar_em"], name="idx_jobs_status_executar"),
            models.Index(fields=["orgao"], name="idx_jobs_orgao"),
        ]

    def __str__(self) -> str:
        return f"Job {self.tipo} ({self.status})"
