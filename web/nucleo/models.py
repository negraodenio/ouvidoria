from django.conf import settings
from django.db import models
from django.db.models import Q

from nucleo.managers import OrgaoManager


class TipoOrgao(models.TextChoices):
    """Tipos de órgão público atendidos pela plataforma."""

    PREFEITURA = "prefeitura", "Prefeitura"
    CAMARA = "camara", "Câmara Municipal"
    ASSEMBLEIA = "assembleia", "Assembleia Legislativa"
    AUTARQUIA = "autarquia", "Autarquia"
    CONSELHO = "conselho", "Conselho Profissional"
    ESTATAL = "estatal", "Empresa Estatal"


class ContagemDias(models.TextChoices):
    """Modo de contagem dos prazos legais configurado pelo órgão."""

    CORRIDOS = "corridos", "Dias corridos"
    UTEIS = "uteis", "Dias úteis"


class ModoEncaminhamentoAssunto(models.TextChoices):
    """Comportamento do encaminhamento automático associado ao assunto (RF-ATE-13)."""

    SUGERIR = "sugerir", "Sugerir unidade padrão na triagem"
    DIRETO = "direto", "Encaminhar automaticamente no registro"


class EstadoInterno(models.TextChoices):
    """Estados internos canônicos do fluxo de manifestações e pedidos LAI."""

    ABERTA = "aberta", "Aberta"
    EM_ANALISE = "em_analise", "Em análise"
    EM_ANDAMENTO = "em_andamento", "Em andamento"
    PENDENTE = "pendente", "Pendente"
    RESPONDIDA = "respondida", "Respondida"
    EM_RECURSO = "em_recurso", "Em recurso"
    REABERTA = "reaberta", "Reaberta"
    ENCERRADA = "encerrada", "Encerrada"


class TipoUnidade(models.TextChoices):
    """Natureza estrutural da unidade destinatária de encaminhamentos."""

    INTERNA = "interna", "Unidade interna"
    EXTERNA = "externa", "Ente externo"


class TipoCampoFormulario(models.TextChoices):
    """Tipos aceitos para campos configuráveis do formulário de entrada."""

    TEXTO = "texto", "Texto"
    LISTA = "lista", "Lista de opções"
    DATA = "data", "Data"


class PapelUsuario(models.TextChoices):
    """Papéis funcionais atribuídos a pessoas dentro de um órgão."""

    CIDADAO = "cidadao", "Cidadão"
    OUVIDOR = "ouvidor", "Ouvidor"
    RESPONDENTE = "respondente", "Respondente"
    AUTORIDADE_RECURSO = "autoridade_recurso", "Autoridade de recurso"
    GESTOR = "gestor", "Gestor"
    ADMIN_ORGAO = "admin_orgao", "Administrador do órgão"
    RESPONDENTE_EXTERNO = "respondente_externo", "Respondente externo"


class AcaoAuditoria(models.TextChoices):
    """Ações registradas na trilha imutável de auditoria."""

    INSERT = "INSERT", "Inclusão"
    UPDATE = "UPDATE", "Alteração"
    DELETE = "DELETE", "Exclusão"
    ACESSO_NEGADO = "ACESSO_NEGADO", "Acesso negado"


class UF(models.Model):
    """Unidade federativa brasileira normalizada em 3FN."""

    sigla = models.CharField(
        max_length=2,
        primary_key=True,
        db_comment="Sigla oficial da Unidade Federativa (ex.: SP, DF).",
    )
    nome = models.CharField(
        max_length=60,
        db_comment="Nome oficial por extenso da Unidade Federativa.",
    )

    class Meta:
        db_table = "ufs"
        db_table_comment = "Unidades federativas do Brasil em terceira forma normal."
        verbose_name = "UF"
        verbose_name_plural = "UFs"

    def __str__(self) -> str:
        return self.sigla


class Municipio(models.Model):
    """Município brasileiro identificado pelo código IBGE de 7 dígitos."""

    codigo_ibge = models.CharField(
        max_length=7,
        primary_key=True,
        db_comment="Código oficial do município no IBGE com 7 dígitos.",
    )
    uf = models.ForeignKey(
        UF,
        on_delete=models.PROTECT,
        related_name="municipios",
        db_column="uf_sigla",
        db_comment="Sigla da Unidade Federativa à qual o município pertence.",
    )
    nome = models.CharField(
        max_length=120,
        db_comment="Nome oficial do município.",
    )

    class Meta:
        db_table = "municipios"
        db_table_comment = "Municípios brasileiros identificados pelo código IBGE."
        verbose_name = "Município"
        verbose_name_plural = "Municípios"
        indexes = [models.Index(fields=["uf", "nome"], name="idx_municipios_uf_nome")]

    def __str__(self) -> str:
        return f"{self.nome}/{self.uf_id}"


class Bairro(models.Model):
    """Bairro normalizado vinculado a um único município."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do bairro.",
    )
    municipio = models.ForeignKey(
        Municipio,
        on_delete=models.PROTECT,
        related_name="bairros",
        db_column="municipio_codigo",
        db_comment="Código IBGE do município onde o bairro está localizado.",
    )
    nome = models.CharField(
        max_length=120,
        db_comment="Nome padronizado do bairro dentro do município.",
    )

    class Meta:
        db_table = "bairros"
        db_table_comment = "Bairros únicos por município para evitar duplicidade de grafia."
        verbose_name = "Bairro"
        verbose_name_plural = "Bairros"
        constraints = [
            models.UniqueConstraint(
                fields=["municipio", "nome"],
                name="uq_bairros_municipio_nome",
            )
        ]

    def __str__(self) -> str:
        return f"{self.nome} - {self.municipio_id}"


class Endereco(models.Model):
    """Endereço normalizado em 3FN com CEP de 8 dígitos e coordenadas geográficas."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do endereço reutilizado por solicitantes e ocorrências.",
    )
    bairro = models.ForeignKey(
        Bairro,
        on_delete=models.PROTECT,
        related_name="enderecos",
        db_comment="Identificador do bairro ao qual o endereço pertence.",
    )
    cep = models.CharField(
        max_length=8,
        db_index=True,
        db_comment="CEP armazenado como texto de 8 dígitos numéricos, preservando zero à esquerda.",
    )
    logradouro = models.CharField(
        max_length=200,
        db_comment="Nome do logradouro (rua, avenida, praça) sem abreviação divergente.",
    )
    lat = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Latitude geográfica em graus decimais (WGS84).",
    )
    lng = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Longitude geográfica em graus decimais (WGS84).",
    )

    class Meta:
        db_table = "enderecos"
        db_table_comment = "Endereços normalizados obtidos por busca-ou-cria via API de CEP."
        verbose_name = "Endereço"
        verbose_name_plural = "Endereços"
        constraints = [
            models.UniqueConstraint(
                fields=["bairro", "cep", "logradouro"],
                name="uq_enderecos_bairro_cep_logradouro",
            ),
            models.CheckConstraint(
                condition=Q(cep__regex=r"^[0-9]{8}$"),
                name="ck_enderecos_cep_8_digitos",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.logradouro} ({self.cep})"


class Orgao(models.Model):
    """Órgão público ou entidade contratante (tenant raiz do isolamento)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do órgão público (chave de isolamento multi-órgão).",
    )
    nome = models.CharField(
        max_length=200,
        db_comment="Razão social ou nome oficial do órgão público.",
    )
    tipo = models.CharField(
        max_length=20,
        choices=TipoOrgao.choices,
        db_comment="Categoria institucional do órgão (prefeitura, câmara, conselho, estatal etc.).",
    )
    cnpj = models.CharField(
        max_length=14,
        unique=True,
        db_comment="CNPJ do órgão armazenado como texto de 14 dígitos numéricos.",
    )
    municipio = models.ForeignKey(
        Municipio,
        on_delete=models.PROTECT,
        related_name="orgaos",
        db_column="municipio_ibge",
        db_comment="Código IBGE do município sede do órgão (define a UF por 3FN).",
    )
    slug = models.SlugField(
        max_length=80,
        unique=True,
        db_comment="Identificador amigável único usado na URL do portal do órgão.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se o órgão está ativo para atendimento e acesso ao painel.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do cadastro do órgão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager(campo_orgao="id")

    class Meta:
        db_table = "orgaos"
        db_table_comment = "Órgãos públicos atendidos pela plataforma multi-órgão VOX.ia."
        verbose_name = "Órgão"
        verbose_name_plural = "Órgãos"
        default_manager_name = "todos_orgaos"

    def __str__(self) -> str:
        return self.nome


class Regiao(models.Model):
    """Região administrativa ou bairro oficial configurado pelo órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da região administrativa do órgão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="regioes",
        db_comment="Identificador do órgão dono da divisão regional.",
    )
    nome = models.CharField(
        max_length=120,
        db_comment="Nome da região administrativa ou subprefeitura.",
    )
    contorno = models.TextField(
        blank=True,
        default="",
        db_comment="Representação textual do polígono geográfico (WKT/GeoJSON) da região.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "regioes"
        db_table_comment = "Regiões administrativas ou áreas de atuação territorial de cada órgão."
        verbose_name = "Região"
        verbose_name_plural = "Regiões"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_regioes_orgao")]
        constraints = [
            models.UniqueConstraint(fields=["orgao", "nome"], name="uq_regioes_orgao_nome"),
        ]

    def __str__(self) -> str:
        return self.nome


class OrgaoConfiguracao(models.Model):
    """Parâmetros tipados de prazos, sessão e identidade visual de um órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da configuração do órgão.",
    )
    orgao = models.OneToOneField(
        Orgao,
        on_delete=models.CASCADE,
        related_name="configuracao",
        db_comment="Identificador do órgão ao qual a configuração pertence (1 para 1).",
    )
    prazo_ouvidoria_dias = models.PositiveSmallIntegerField(
        default=30,
        db_comment="Prazo padrão em dias para resposta conclusiva de ouvidoria (Lei 13.460).",
    )
    prazo_prorrogacao_ouvidoria_dias = models.PositiveSmallIntegerField(
        default=30,
        db_comment="Prazo adicional único de prorrogação de ouvidoria em dias.",
    )
    prazo_lai_dias = models.PositiveSmallIntegerField(
        default=20,
        db_comment="Prazo padrão em dias para resposta a pedido de acesso à informação (LAI).",
    )
    prazo_prorrogacao_lai_dias = models.PositiveSmallIntegerField(
        default=10,
        db_comment="Prazo adicional único de prorrogação para pedidos LAI em dias.",
    )
    prazo_setor_dias = models.PositiveSmallIntegerField(
        default=20,
        db_comment="Prazo padrão em dias atribuído ao setor ou ente externo no encaminhamento.",
    )
    prazo_prorrogacao_setor_dias = models.PositiveSmallIntegerField(
        default=20,
        db_comment="Prazo adicional único de prorrogação para retorno de setor em dias (RN-PRZ-01).",
    )
    prazo_complementacao_dias = models.PositiveSmallIntegerField(
        default=20,
        db_comment="Prazo concedido ao cidadão para responder pedido de complementação em dias (RN-PRZ-01).",
    )
    prazo_recurso_interposicao_dias = models.PositiveSmallIntegerField(
        default=10,
        db_comment="Prazo em dias para o cidadão interpor recurso LAI após ciência da resposta (RN-REC-01).",
    )
    prazo_recurso_decisao_dias = models.PositiveSmallIntegerField(
        default=5,
        db_comment="Prazo em dias para autoridade decidir recurso LAI em cada instância (RN-REC-02).",
    )
    contagem_dias = models.CharField(
        max_length=10,
        choices=ContagemDias.choices,
        default=ContagemDias.CORRIDOS,
        db_comment="Regra de contagem dos prazos do órgão (corridos ou úteis).",
    )
    tempo_inatividade_minutos = models.PositiveSmallIntegerField(
        default=30,
        db_comment="Tempo máximo em minutos de inatividade antes de encerrar a sessão do painel.",
    )
    whatsapp_avisos_ativos = models.BooleanField(
        default=False,
        db_comment="Indica se o órgão habilitou envio ativo de avisos por WhatsApp.",
    )
    sms_avisos_ativos = models.BooleanField(
        default=False,
        db_comment=("Indica se o órgão habilitou envio opcional de avisos por SMS com controle de custo."),
    )
    url_base_portal = models.URLField(
        max_length=300,
        blank=True,
        default="",
        db_comment=("URL pública base do portal usada para compor links absolutos em notificações."),
    )
    retencao_dados_meses = models.PositiveSmallIntegerField(
        default=60,
        db_comment=(
            "Prazo de retenção em meses antes da anonimização automática de dados pessoais (RNF-CON-02)."
        ),
    )
    prazo_reabertura_dias = models.PositiveSmallIntegerField(
        default=30,
        db_comment=(
            "Prazo máximo em dias após encerramento para reabrir manifestação com justificativa (RN-ATE-09)."
        ),
    )
    modo_encaminhamento_assunto = models.CharField(
        max_length=15,
        choices=ModoEncaminhamentoAssunto.choices,
        default=ModoEncaminhamentoAssunto.SUGERIR,
        db_comment=(
            "Define se a unidade padrão do assunto apenas sugere ou encaminha direto no registro (RF-ATE-13)."
        ),
    )
    permitir_reencaminhamento_unidade = models.BooleanField(
        default=True,
        db_comment=(
            "Indica se unidades destinatárias podem reencaminhar encaminhamentos a terceiros (RF-TRA-06)."
        ),
    )
    nome_exibicao = models.CharField(
        max_length=200,
        blank=True,
        default="",
        db_comment="Nome institucional curto exibido no cabeçalho do portal e do painel.",
    )
    brasao_url = models.URLField(
        max_length=500,
        blank=True,
        default="",
        db_comment="Endereço da imagem oficial do brasão ou logotipo do órgão.",
    )
    cor_primaria = models.CharField(
        max_length=7,
        default="#1351b4",
        db_comment="Cor hexadecimal primária da identidade visual do órgão.",
    )
    cor_secundaria = models.CharField(
        max_length=7,
        default="#0c326f",
        db_comment="Cor hexadecimal secundária (escura) usada no menu e destaques do órgão.",
    )
    cor_fundo = models.CharField(
        max_length=7,
        default="#ffffff",
        db_comment="Cor hexadecimal de fundo usada para validação de contraste WCAG AA.",
    )
    texto_termo_lgpd = models.TextField(
        blank=True,
        default="",
        db_comment="Texto do termo de ciência e tratamento de dados pessoais (LGPD) do órgão.",
    )
    link_carta_servicos = models.URLField(
        max_length=500,
        blank=True,
        default="",
        db_comment="URL pública da Carta de Serviços ao Usuário do órgão.",
    )
    atualizado_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última atualização da configuração do órgão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "orgao_configuracao"
        db_table_comment = "Configurações tipadas de prazos, segurança e identidade visual de cada órgão."
        verbose_name = "Configuração do órgão"
        verbose_name_plural = "Configurações dos órgãos"
        default_manager_name = "todos_orgaos"

    def __str__(self) -> str:
        return f"Configuração de {self.orgao_id}"


class StatusExibicao(models.Model):
    """Nomenclatura e cor configuradas pelo órgão para cada estado interno."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do rótulo de status configurado pelo órgão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="status_exibicao",
        db_comment="Identificador do órgão dono da personalização do status.",
    )
    estado_interno = models.CharField(
        max_length=30,
        choices=EstadoInterno.choices,
        db_comment="Código canônico interno do estado usado pelo motor de prazos.",
    )
    nome_exibido = models.CharField(
        max_length=80,
        db_comment="Texto exibido ao cidadão e aos servidores para o estado interno.",
    )
    cor = models.CharField(
        max_length=7,
        default="#1351b4",
        db_comment="Cor hexadecimal associada ao selo do status na interface.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "status_exibicao"
        db_table_comment = "Nomes e cores exibidos por órgão para os estados internos do fluxo."
        verbose_name = "Status de exibição"
        verbose_name_plural = "Status de exibição"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_status_exibicao_orgao")]
        constraints = [
            models.UniqueConstraint(
                fields=["orgao", "estado_interno"],
                name="uq_status_exibicao_orgao_estado",
            )
        ]

    def __str__(self) -> str:
        return f"{self.estado_interno} -> {self.nome_exibido}"


class Unidade(models.Model):
    """Unidade interna do órgão ou ente externo destinatário de demandas."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da unidade organizacional ou ente externo.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="unidades",
        db_comment="Identificador do órgão ao qual a unidade pertence.",
    )
    nome = models.CharField(
        max_length=200,
        db_comment="Nome completo da secretaria, setor interno ou ente externo.",
    )
    sigla = models.CharField(
        max_length=30,
        blank=True,
        default="",
        db_comment="Sigla abreviada da unidade exibida em filas e relatórios.",
    )
    tipo = models.CharField(
        max_length=10,
        choices=TipoUnidade.choices,
        default=TipoUnidade.INTERNA,
        db_comment="Classificação da unidade como interna ao órgão ou ente externo.",
    )
    natureza = models.CharField(
        max_length=80,
        blank=True,
        default="",
        db_comment="Descrição da natureza institucional (ex.: secretaria, concessionária, conselho).",
    )
    unidade_pai = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="subunidades",
        db_comment="Referência hierárquica para a unidade superior na árvore organizacional.",
    )
    email = models.EmailField(
        blank=True,
        default="",
        db_comment="E-mail institucional da unidade para recebimento de avisos e links.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se a unidade está ativa para receber novos encaminhamentos.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "unidades"
        db_table_comment = "Árvore de unidades internas e entes externos de cada órgão."
        verbose_name = "Unidade"
        verbose_name_plural = "Unidades"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "ativo"], name="idx_unidades_orgao_ativo"),
            models.Index(fields=["unidade_pai"], name="idx_unidades_pai"),
        ]

    def __str__(self) -> str:
        return f"{self.sigla} - {self.nome}" if self.sigla else self.nome


class Assunto(models.Model):
    """Assunto temático configurável para classificação e roteamento automático."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do assunto de manifestação.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="assuntos",
        db_comment="Identificador do órgão dono da taxonomia de assuntos.",
    )
    nome = models.CharField(
        max_length=150,
        db_comment="Nome do assunto exibido ao cidadão e à equipe na triagem.",
    )
    unidade_padrao = models.ForeignKey(
        Unidade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assuntos_padrao",
        db_comment="Unidade de destino sugerida automaticamente para este assunto.",
    )
    prazo_dias = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_comment="Prazo específico em dias para este assunto, quando diverso do padrão.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se o assunto está disponível para novas manifestações.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "assuntos"
        db_table_comment = "Assuntos configurados por órgão com roteamento padrão opcional."
        verbose_name = "Assunto"
        verbose_name_plural = "Assuntos"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_assuntos_orgao"),
            models.Index(fields=["unidade_padrao"], name="idx_assuntos_unidade_padrao"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["orgao", "nome"], name="uq_assuntos_orgao_nome"),
        ]

    def __str__(self) -> str:
        return self.nome


class CampoFormulario(models.Model):
    """Definição de campos legais fixos ou extras configuráveis no formulário do órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da definição de campo do formulário.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="campos_formulario",
        db_comment="Identificador do órgão dono da configuração do campo.",
    )
    chave = models.SlugField(
        max_length=60,
        db_comment="Identificador técnico único do campo dentro do formulário do órgão.",
    )
    rotulo = models.CharField(
        max_length=120,
        db_comment="Rótulo acessível exibido ao cidadão no formulário.",
    )
    tipo = models.CharField(
        max_length=15,
        choices=TipoCampoFormulario.choices,
        default=TipoCampoFormulario.TEXTO,
        db_comment="Tipo de dado do campo (texto, lista ou data).",
    )
    obrigatorio = models.BooleanField(
        default=False,
        db_comment="Indica se o preenchimento do campo é obrigatório quando exibido.",
    )
    campo_legal_fixo = models.BooleanField(
        default=False,
        db_comment="Indica campo exigido por lei que não pode ser removido ou desativado.",
    )
    publico_alvo = models.CharField(
        max_length=30,
        blank=True,
        default="",
        db_comment="Perfil de manifestante que aciona a exibição condicional deste campo.",
    )
    condicao_tipo_manifestacao = models.CharField(
        max_length=30,
        blank=True,
        default="",
        db_comment="Tipo de manifestação que aciona a exibição condicional deste campo.",
    )
    condicao_assunto = models.ForeignKey(
        Assunto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="campos_condicionais",
        db_comment="Assunto específico que aciona a exibição condicional deste campo.",
    )
    ordem = models.PositiveSmallIntegerField(
        default=100,
        db_comment="Ordem numérica de exibição do campo no formulário.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se o campo está ativo para novas manifestações.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "formulario_campos"
        db_table_comment = "Campos fixos e extras configuráveis do formulário de entrada do órgão."
        verbose_name = "Campo do formulário"
        verbose_name_plural = "Campos do formulário"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "ordem"], name="idx_form_campos_orgao_ordem"),
            models.Index(fields=["condicao_assunto"], name="idx_form_campos_assunto"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["orgao", "chave"], name="uq_formulario_campos_orgao_chave"),
        ]

    def __str__(self) -> str:
        return f"{self.rotulo} ({self.chave})"


class CampoFormularioOpcao(models.Model):
    """Opções normalizadas em 3FN para campos do formulário do tipo lista."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da opção de seleção do campo.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="opcoes_formulario",
        db_comment="Identificador do órgão para isolamento direto por RLS.",
    )
    campo = models.ForeignKey(
        CampoFormulario,
        on_delete=models.CASCADE,
        related_name="opcoes",
        db_comment="Identificador do campo do formulário ao qual a opção pertence.",
    )
    valor = models.CharField(
        max_length=80,
        db_comment="Valor técnico armazenado ao selecionar esta opção.",
    )
    rotulo = models.CharField(
        max_length=120,
        db_comment="Texto exibido ao usuário para escolha na lista.",
    )
    ordem = models.PositiveSmallIntegerField(
        default=0,
        db_comment="Ordem de apresentação da opção dentro da lista.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "formulario_campo_opcoes"
        db_table_comment = "Opções normalizadas de campos de lista do formulário configurável."
        verbose_name = "Opção de campo"
        verbose_name_plural = "Opções de campo"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_form_opcoes_orgao"),
            models.Index(fields=["campo", "ordem"], name="idx_form_opcoes_campo_ordem"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["campo", "valor"],
                name="uq_formulario_campo_opcoes_campo_valor",
            )
        ]

    def __str__(self) -> str:
        return self.rotulo


class Feriado(models.Model):
    """Feriados nacionais (órgão nulo) ou locais configurados por órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do feriado.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="feriados",
        db_comment="Identificador do órgão; nulo representa feriado nacional aplicável a todos.",
    )
    data = models.DateField(
        db_comment="Data do feriado considerada na contagem de prazos em dias úteis.",
    )
    descricao = models.CharField(
        max_length=150,
        db_comment="Nome ou motivo oficial do feriado.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager(incluir_nulo=True)

    class Meta:
        db_table = "feriados"
        db_table_comment = "Calendário de feriados nacionais e locais por órgão para cálculo de prazos."
        verbose_name = "Feriado"
        verbose_name_plural = "Feriados"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "data"], name="idx_feriados_orgao_data")]
        constraints = [
            models.UniqueConstraint(
                fields=["orgao", "data"],
                condition=Q(orgao__isnull=False),
                name="uq_feriados_orgao_data",
            ),
            models.UniqueConstraint(
                fields=["data"],
                condition=Q(orgao__isnull=True),
                name="uq_feriados_nacional_data",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.data} - {self.descricao}"


class Pessoa(models.Model):
    """Pessoa física atuante em unidades internas ou entes externos (com ou sem login)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da pessoa vinculável a unidades e encaminhamentos.",
    )
    nome = models.CharField(
        max_length=200,
        db_comment="Nome completo da pessoa exibido na linha do tempo e nas lotações.",
    )
    email = models.EmailField(
        unique=True,
        db_comment="E-mail de contato ou autenticação da pessoa.",
    )
    telefone = models.CharField(
        max_length=20,
        blank=True,
        default="",
        db_comment="Telefone de contato armazenado como texto sem formatação fixa.",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pessoa",
        db_comment="Usuário Django opcional vinculado para acesso autenticado ao painel.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do cadastro da pessoa.",
    )

    class Meta:
        db_table = "pessoas"
        db_table_comment = "Pessoas (servidores e técnicos externos) que atuam nas manifestações."
        verbose_name = "Pessoa"
        verbose_name_plural = "Pessoas"

    def __str__(self) -> str:
        return self.nome


class Lotacao(models.Model):
    """Vínculo temporal de uma pessoa com uma unidade e um papel no órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da lotação da pessoa em uma unidade do órgão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="lotacoes",
        db_comment="Identificador do órgão ao qual o vínculo de lotação pertence.",
    )
    pessoa = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="lotacoes",
        db_comment="Identificador da pessoa vinculada à unidade.",
    )
    unidade = models.ForeignKey(
        Unidade,
        on_delete=models.PROTECT,
        related_name="lotacoes",
        db_comment="Identificador da unidade interna ou ente externo do vínculo.",
    )
    papel = models.CharField(
        max_length=30,
        choices=PapelUsuario.choices,
        db_comment="Papel exercido pela pessoa nesta unidade para autorização de ações.",
    )
    inicio = models.DateField(
        db_comment="Data de início de vigência do vínculo na unidade.",
    )
    fim = models.DateField(
        null=True,
        blank=True,
        db_comment="Data de desligamento do vínculo; nulo enquanto ativo, preservando histórico.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "lotacoes"
        db_table_comment = "Vínculos e papéis das pessoas nas unidades com histórico de vigência."
        verbose_name = "Lotação"
        verbose_name_plural = "Lotações"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "unidade", "fim"], name="idx_lotacoes_orgao_unid_fim"),
            models.Index(fields=["pessoa", "fim"], name="idx_lotacoes_pessoa_fim"),
        ]

    def __str__(self) -> str:
        return f"{self.pessoa_id} em {self.unidade_id} ({self.papel})"


class DispositivoTotp(models.Model):
    """Configuração de segundo fator TOTP (RFC 6238) do usuário autenticado."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do dispositivo autenticador TOTP.",
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dispositivo_totp",
        db_comment="Identificador do usuário proprietário do segundo fator TOTP.",
    )
    segredo = models.CharField(
        max_length=128,
        db_comment="Segredo Base32 compartilhado com o aplicativo autenticador.",
    )
    confirmado = models.BooleanField(
        default=False,
        db_comment="Indica se o usuário já validou o primeiro código TOTP com sucesso.",
    )
    confirmado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que o dispositivo TOTP foi confirmado pelo usuário.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do dispositivo TOTP.",
    )

    class Meta:
        db_table = "dispositivos_totp"
        db_table_comment = "Segredos de autenticação em dois fatores (TOTP) por usuário."
        verbose_name = "Dispositivo TOTP"
        verbose_name_plural = "Dispositivos TOTP"

    def __str__(self) -> str:
        return f"TOTP usuário {self.user_id}"


class CodigoRecuperacaoTotp(models.Model):
    """Códigos de recuperação de uso único para perda do aplicativo autenticador."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do código de recuperação de segundo fator.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="codigos_recuperacao_totp",
        db_comment="Identificador do usuário dono do código de recuperação.",
    )
    codigo_hash = models.CharField(
        max_length=128,
        db_comment="Resumo criptográfico (hash) do código de recuperação de uso único.",
    )
    usado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora do uso; quando preenchido, o código não pode ser reutilizado.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de geração do código de recuperação.",
    )

    class Meta:
        db_table = "codigos_recuperacao_totp"
        db_table_comment = "Códigos de backup de uso único para recuperação de acesso TOTP."
        verbose_name = "Código de recuperação TOTP"
        verbose_name_plural = "Códigos de recuperação TOTP"
        indexes = [models.Index(fields=["user", "usado_em"], name="idx_cod_recup_user_usado")]

    def __str__(self) -> str:
        return f"Código recuperação {self.id} (usuário {self.user_id})"


class BloqueioLogin(models.Model):
    """Controle de falhas consecutivas de login para bloqueio temporário por 15 minutos."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do registro de controle de bloqueio de login.",
    )
    identificador = models.CharField(
        max_length=254,
        unique=True,
        db_comment="E-mail ou nome de usuário normalizado monitorado contra força bruta.",
    )
    falhas_consecutivas = models.PositiveSmallIntegerField(
        default=0,
        db_comment="Quantidade de tentativas inválidas consecutivas desde o último sucesso.",
    )
    ultima_falha_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora da última tentativa de autenticação malsucedida.",
    )
    bloqueado_ate = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora até quando novas tentativas de login ficam bloqueadas.",
    )

    class Meta:
        db_table = "bloqueios_login"
        db_table_comment = "Estado de bloqueio temporário de contas após tentativas erradas seguidas."
        verbose_name = "Bloqueio de login"
        verbose_name_plural = "Bloqueios de login"

    def __str__(self) -> str:
        return f"{self.identificador} ({self.falhas_consecutivas} falhas)"


class TokenRedefinicaoSenha(models.Model):
    """Token de redefinição de senha de uso único e validade máxima de 1 hora."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do token de redefinição de senha.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tokens_redefinicao_senha",
        db_comment="Identificador do usuário solicitante da redefinição de senha.",
    )
    token_hash = models.CharField(
        max_length=128,
        unique=True,
        db_comment="Hash SHA-256 do token enviado ao e-mail validado do usuário.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de emissão do token de redefinição.",
    )
    expira_em = models.DateTimeField(
        db_comment="Data e hora limite de validade do token (máximo de 1 hora após criação).",
    )
    usado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que o token foi consumido; impede reutilização.",
    )

    class Meta:
        db_table = "tokens_redefinicao_senha"
        db_table_comment = "Tokens de uso único para redefinição de senha com validade máxima de 1 hora."
        verbose_name = "Token de redefinição de senha"
        verbose_name_plural = "Tokens de redefinição de senha"
        indexes = [models.Index(fields=["user", "expira_em"], name="idx_token_redef_user_expira")]

    def __str__(self) -> str:
        return f"Token redefinição {self.id} (usuário {self.user_id})"


class Auditoria(models.Model):
    """Registro imutável de auditoria de cadastros e tentativas de acesso negado."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do evento de auditoria.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="registros_auditoria",
        db_comment="Identificador do órgão associado ao evento auditado.",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registros_auditoria",
        db_comment="Identificador do usuário que executou ou tentou executar a operação.",
    )
    acao = models.CharField(
        max_length=20,
        choices=AcaoAuditoria.choices,
        db_comment=(
            "Operação executada no banco ou evento de segurança (INSERT, UPDATE, DELETE, ACESSO_NEGADO)."
        ),
    )
    entidade = models.CharField(
        max_length=80,
        db_comment="Nome da tabela ou entidade de negócio afetada.",
    )
    entidade_id = models.CharField(
        max_length=64,
        db_comment="Identificador do registro afetado convertido para texto.",
    )
    antes = models.JSONField(
        null=True,
        blank=True,
        db_comment="Fotografia JSONB do registro antes da alteração (exceção 1 da decisão 0006).",
    )
    depois = models.JSONField(
        null=True,
        blank=True,
        db_comment="Fotografia JSONB do registro após a alteração (exceção 1 da decisão 0006).",
    )
    ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        db_comment="Endereço IP de origem da requisição HTTP que gerou o evento.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora exatas da gravação do registro de auditoria.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "auditoria"
        db_table_comment = "Trilha imutável (somente inclusão) de auditoria de cadastros e acessos."
        verbose_name = "Auditoria"
        verbose_name_plural = "Registros de auditoria"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "entidade", "criado_em"], name="idx_auditoria_orgao_ent_dt"),
            models.Index(fields=["entidade", "entidade_id"], name="idx_auditoria_entidade_id"),
        ]

    def __str__(self) -> str:
        return f"{self.acao} em {self.entidade}#{self.entidade_id}"
