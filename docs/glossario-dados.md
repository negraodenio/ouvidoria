# Glossário de Dados – VOX.ia

> Gerado automaticamente a partir dos comentários do PostgreSQL (`pg_catalog`) pelo comando
> `python manage.py gerar_glossario_dados` (`RNF-DAD-03`, Decisão `0006`). Não editar manualmente.

## Tabelas

### `acessos_dados_pessoais`

Log imutável de acessos autorizados a dados pessoais sob demanda (RN-ATE-12).

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do registro de revelação de dado pessoal. |
| `motivo` | `text` | Sim | Justificativa obrigatória registrada antes de revelar nome, CPF ou contatos. |
| `ip` | `inet` | Não | Endereço IP do cliente no momento da revelação sob demanda. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora exatas em que os dados pessoais foram revelados. |
| `manifestacao_id` | `bigint` | Sim | Manifestação cujo solicitante teve os dados revelados. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `pessoa_id` | `bigint` | Não | Pessoa da equipe que solicitou a revelação dos dados. |
| `solicitante_id` | `bigint` | Não | Solicitante cujos dados pessoais foram consultados. |
| `user_id` | `integer` | Sim | Usuário autenticado responsável pela visualização dos dados pessoais. |

### `acessos_encaminhamento`

Tokens de uso único e validade temporária para resposta de entes externos sem login.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do acesso externo por token. |
| `token_hash` | `character varying(128)` | Sim | Hash SHA-256 do token entregue no link externo (nunca armazena token em claro). |
| `expira_em` | `timestamp with time zone` | Sim | Data e hora limite em que o link seguro permanece válido. |
| `usado_em` | `timestamp with time zone` | Não | Data e hora em que o ente externo enviou resposta/devolução invalidando o link. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de emissão do link externo. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `encaminhamento_id` | `bigint` | Sim | Encaminhamento vinculado ao link seguro externo. |

### `alertas_crise_territorial`

Alertas preventivos por concentração geográfica de ocorrências.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do alerta preventivo de crise territorial. |
| `titulo` | `character varying(160)` | Sim | Título resumido do alerta exibido no painel executivo. |
| `centro_lat` | `numeric(9,6)` | Sim | Latitude central do foco geográfico detectado. |
| `centro_lng` | `numeric(9,6)` | Sim | Longitude central do foco geográfico detectado. |
| `raio_metros` | `integer` | Sim | Raio em metros utilizado na detecção da concentração. |
| `ocorrencias` | `integer` | Sim | Quantidade de manifestações públicas agrupadas na janela do alerta. |
| `criticidade` | `character varying(15)` | Sim | Nível de criticidade do alerta (atencao, alta ou critica). |
| `situacao` | `character varying(15)` | Sim | Situação operacional do alerta (aberto, reconhecido ou encerrado). |
| `reconhecido_em` | `timestamp with time zone` | Não | Data e hora do reconhecimento do alerta. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de abertura automática do alerta. |
| `atualizado_em` | `timestamp with time zone` | Sim | Data e hora da última atualização da contagem do alerta. |
| `assunto_id` | `bigint` | Não | Assunto predominante do pico detectado. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono deste alerta. |
| `reconhecido_por_id` | `bigint` | Não | Servidor responsável por reconhecer o alerta de crise. |
| `regiao_id` | `bigint` | Não | Região administrativa afetada pelo pico de ocorrências, quando identificada. |

### `alertas_prazo`

Alertas de vencimento de prazo emitidos para ouvidor e setores.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do alerta de prazo. |
| `nivel` | `character varying(15)` | Sim | Faixa do alerta (amarelo = 5 dias, laranja = 1 dia, vermelho = vencimento). |
| `destinatario_tipo` | `character varying(15)` | Sim | Público interno avisado pelo alerta (ouvidor ou setor). |
| `data_referencia` | `date` | Sim | Data de execução do processo diário que gerou o alerta. |
| `mensagem` | `text` | Sim | Texto descritivo do alerta exibido no painel interno. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora em que o alerta foi gravado. |
| `encaminhamento_id` | `bigint` | Não | Encaminhamento específico associado ao alerta de setor, quando aplicável. |
| `manifestacao_id` | `bigint` | Sim | Manifestação monitorada quanto ao vencimento do prazo. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `unidade_id` | `bigint` | Não | Unidade destinatária quando o alerta é direcionado ao setor. |

### `anexos`

Anexos validados por conteúdo real e armazenados em bucket privado.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do anexo da manifestação. |
| `storage_path` | `character varying(500)` | Sim | Caminho lógico do objeto no armazenamento privado na região Brasil. |
| `nome_original` | `character varying(255)` | Sim | Nome original do arquivo informado no envio. |
| `mime_detectado` | `character varying(100)` | Sim | Tipo MIME real identificado pela assinatura binária (magic bytes). |
| `tamanho_bytes` | `integer` | Sim | Tamanho exato do arquivo em bytes (máximo 10 MB). |
| `origem` | `character varying(15)` | Sim | Indica se o anexo foi enviado pelo cidadão ou por servidor. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de registro do anexo. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento direto por RLS. |
| `manifestacao_id` | `bigint` | Sim | Identificador da manifestação vinculada ao arquivo. |
| `tramite_id` | `bigint` | Não | Trâmite específico ao qual o arquivo foi anexado, quando aplicável. |

### `anexos_apuracao`

Anexos sigilosos juntados pela comissão nas apurações de denúncias.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do anexo da apuração. |
| `nome_original` | `character varying(255)` | Sim | Nome original do arquivo juntado à apuração. |
| `storage_path` | `character varying(500)` | Sim | Caminho lógico do arquivo no armazenamento privado. |
| `mime_detectado` | `character varying(100)` | Sim | Tipo MIME validado do arquivo. |
| `tamanho_bytes` | `integer` | Sim | Tamanho exato do arquivo em bytes. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de juntada do anexo na apuração. |
| `autor_id` | `bigint` | Sim | Membro da comissão responsável pela juntada do documento. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `apuracao_id` | `bigint` | Sim | Apuração de denúncia à qual o documento pertence. |

### `apoios_geograficos`

Apoios em 1 clique para reduzir chamados duplicados por proximidade.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do apoio georreferenciado. |
| `email_contato` | `character varying(254)` | Sim | E-mail opcional para aviso quando a demanda for resolvida. |
| `telefone_contato` | `character varying(25)` | Sim | Telefone opcional para acompanhamento da resolução. |
| `local_lat` | `numeric(9,6)` | Não | Latitude aproximada informada no momento do apoio. |
| `local_lng` | `numeric(9,6)` | Não | Longitude aproximada informada no momento do apoio. |
| `observacao` | `character varying(240)` | Sim | Observação curta opcional deixada pelo apoiador. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora do registro do apoio. |
| `manifestacao_id` | `bigint` | Sim | Manifestação pública apoiada pelo cidadão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |

### `apuracoes_denuncia`

Apurações sigilosas de denúncias conduzidas por comissão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da apuração da denúncia. |
| `categoria` | `character varying(30)` | Sim | Categoria da denúncia para indicadores de integridade. |
| `criticidade` | `character varying(15)` | Sim | Criticidade atribuída à denúncia (baixa, média, alta ou crítica). |
| `situacao` | `character varying(30)` | Sim | Situação atual da apuração (em_apuracao, aguardando_esclarecimentos ou concluida). |
| `ocultar_anexos` | `boolean` | Sim | Quando verdadeiro, oculta anexos originais do denunciante para áreas e entes (RN-DEN-02). |
| `parecer_final` | `text` | Sim | Parecer conclusivo registrado pela comissão de apuração. |
| `decisao_final` | `character varying(30)` | Sim | Decisão final parametrizável da apuração (procedente, improcedente etc.). |
| `devolvida_motivo` | `text` | Sim | Motivo registrado quando a comissão devolve a denúncia para esclarecimentos. |
| `iniciada_em` | `timestamp with time zone` | Sim | Data e hora de início formal da apuração. |
| `concluida_em` | `timestamp with time zone` | Não | Data e hora de conclusão da apuração pela comissão. |
| `manifestacao_id` | `bigint` | Sim | Manifestação de denúncia vinculada à apuração. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta apuração. |
| `comissao_id` | `bigint` | Sim | Comissão responsável pela condução sigilosa da apuração. |

### `assuntos`

Assuntos configurados por órgão com roteamento padrão opcional.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do assunto de manifestação. |
| `nome` | `character varying(150)` | Sim | Nome do assunto exibido ao cidadão e à equipe na triagem. |
| `prazo_dias` | `smallint` | Não | Prazo específico em dias para este assunto, quando diverso do padrão. |
| `ativo` | `boolean` | Sim | Indica se o assunto está disponível para novas manifestações. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da taxonomia de assuntos. |
| `unidade_padrao_id` | `bigint` | Não | Unidade de destino sugerida automaticamente para este assunto. |

### `auditoria`

Trilha imutável (somente inclusão) de auditoria de cadastros e acessos.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do evento de auditoria. |
| `acao` | `character varying(20)` | Sim | Operação executada no banco ou evento de segurança (INSERT, UPDATE, DELETE, ACESSO_NEGADO). |
| `entidade` | `character varying(80)` | Sim | Nome da tabela ou entidade de negócio afetada. |
| `entidade_id` | `character varying(64)` | Sim | Identificador do registro afetado convertido para texto. |
| `antes` | `jsonb` | Não | Fotografia JSONB do registro antes da alteração (exceção 1 da decisão 0006). |
| `depois` | `jsonb` | Não | Fotografia JSONB do registro após a alteração (exceção 1 da decisão 0006). |
| `ip` | `inet` | Não | Endereço IP de origem da requisição HTTP que gerou o evento. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora exatas da gravação do registro de auditoria. |
| `user_id` | `integer` | Não | Identificador do usuário que executou ou tentou executar a operação. |
| `orgao_id` | `bigint` | Não | Identificador do órgão associado ao evento auditado. |

### `bairros`

Bairros únicos por município para evitar duplicidade de grafia.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do bairro. |
| `nome` | `character varying(120)` | Sim | Nome padronizado do bairro dentro do município. |
| `municipio_codigo` | `character varying(7)` | Sim | Código IBGE do município onde o bairro está localizado. |

### `bloqueios_login`

Estado de bloqueio temporário de contas após tentativas erradas seguidas.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do registro de controle de bloqueio de login. |
| `identificador` | `character varying(254)` | Sim | E-mail ou nome de usuário normalizado monitorado contra força bruta. |
| `falhas_consecutivas` | `smallint` | Sim | Quantidade de tentativas inválidas consecutivas desde o último sucesso. |
| `ultima_falha_em` | `timestamp with time zone` | Não | Data e hora da última tentativa de autenticação malsucedida. |
| `bloqueado_ate` | `timestamp with time zone` | Não | Data e hora até quando novas tentativas de login ficam bloqueadas. |

### `boletins_executivos`

Boletins executivos semanais gerados automaticamente para gestores.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do boletim executivo semanal. |
| `periodo_inicio` | `date` | Sim | Data inicial coberta pelo boletim executivo. |
| `periodo_fim` | `date` | Sim | Data final coberta pelo boletim executivo. |
| `titulo` | `character varying(160)` | Sim | Título descritivo do boletim semanal. |
| `resumo_texto` | `text` | Sim | Texto consolidado pronto para envio por e-mail ou WhatsApp. |
| `total_abertas_periodo` | `integer` | Sim | Quantidade de manifestações abertas no período analisado. |
| `resolvidas_periodo` | `integer` | Sim | Quantidade de manifestações respondidas no período analisado. |
| `gargalos_vencendo` | `integer` | Sim | Quantidade de demandas ativas com prazo vencido ou próximo do vencimento. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de geração do boletim executivo. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono deste boletim. |

### `ciencias_manifestacao`

Registro de primeira visualização (ciência) de manifestações por pessoa da equipe.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do registro de ciência. |
| `visto_em` | `timestamp with time zone` | Sim | Data e hora da primeira abertura da manifestação pela pessoa. |
| `manifestacao_id` | `bigint` | Sim | Manifestação visualizada pela pessoa da equipe. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `pessoa_id` | `bigint` | Sim | Pessoa que abriu a manifestação pela primeira vez. |

### `codigos_recuperacao_totp`

Códigos de backup de uso único para recuperação de acesso TOTP.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do código de recuperação de segundo fator. |
| `codigo_hash` | `character varying(128)` | Sim | Resumo criptográfico (hash) do código de recuperação de uso único. |
| `usado_em` | `timestamp with time zone` | Não | Data e hora do uso; quando preenchido, o código não pode ser reutilizado. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de geração do código de recuperação. |
| `user_id` | `integer` | Sim | Identificador do usuário dono do código de recuperação. |

### `comissoes_apuracao`

Comissões de apuração de denúncias com acesso restrito por órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da comissão de apuração. |
| `nome` | `character varying(150)` | Sim | Nome oficial da comissão de apuração ou integridade. |
| `descricao` | `text` | Sim | Escopo de atuação e portaria de instituição da comissão. |
| `ativa` | `boolean` | Sim | Indica se a comissão está ativa para receber novas apurações. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação da comissão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta comissão. |

### `conversas_whatsapp`

Conversas do canal WhatsApp com máquina de estados e controle mensal de custo.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da conversa no canal WhatsApp. |
| `telefone` | `character varying(25)` | Sim | Número do cidadão no formato internacional (somente dígitos). |
| `estado` | `character varying(25)` | Sim | Estado atual do atendimento guiado ou fila humana. |
| `contexto` | `jsonb` | Sim | Estado temporário da conversa (exceção 3 da decisão 0006), limpo ao encerrar. |
| `ano_mes` | `character varying(7)` | Sim | Competência mensal AAAA-MM para controle de custo de conversas (RF-WPP-05). |
| `tipo_conversa` | `character varying(25)` | Sim | Categoria de tarifação da conversa para relatório mensal de custo. |
| `iniciada_em` | `timestamp with time zone` | Sim | Data e hora de início da conversa. |
| `atualizada_em` | `timestamp with time zone` | Sim | Data e hora da última interação registrada na conversa. |
| `encerrada_em` | `timestamp with time zone` | Não | Data e hora de encerramento da conversa. |
| `atendente_id` | `bigint` | Não | Servidor responsável quando a conversa está em atendimento humano. |
| `manifestacao_ultima_id` | `bigint` | Não | Última manifestação registrada ou consultada durante a conversa. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta conversa. |

### `dispositivos_totp`

Segredos de autenticação em dois fatores (TOTP) por usuário.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do dispositivo autenticador TOTP. |
| `segredo` | `character varying(128)` | Sim | Segredo Base32 compartilhado com o aplicativo autenticador. |
| `confirmado` | `boolean` | Sim | Indica se o usuário já validou o primeiro código TOTP com sucesso. |
| `confirmado_em` | `timestamp with time zone` | Não | Data e hora em que o dispositivo TOTP foi confirmado pelo usuário. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do dispositivo TOTP. |
| `user_id` | `integer` | Sim | Identificador do usuário proprietário do segundo fator TOTP. |

### `encaminhamentos`

Cadeia de encaminhamentos, reencaminhamentos e devoluções entre ouvidoria, setores e entes.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do encaminhamento. |
| `despacho` | `text` | Sim | Orientação ou motivo obrigatório do encaminhamento, reencaminhamento ou devolução. |
| `prazo_final` | `date` | Sim | Prazo próprio do encaminhamento sem alterar o prazo legal da manifestação (RN-TRA-02). |
| `situacao` | `character varying(20)` | Sim | Situação própria do encaminhamento (pendente, em_tratamento, respondido, devolvido, reencaminhado, vencido). |
| `automatico` | `boolean` | Sim | Indica se o encaminhamento foi gerado automaticamente pelo assunto (RF-ATE-13). |
| `parecer_resultado` | `character varying(30)` | Sim | Resultado estruturado do parecer devolvido pela unidade destinatária (RF-TRA-10). |
| `parecer_texto` | `text` | Sim | Texto do parecer técnico ou justificativa de devolução da unidade. |
| `visto_em` | `timestamp with time zone` | Não | Data e hora em que a unidade ou responsável abriu este encaminhamento pela primeira vez. |
| `respondido_em` | `timestamp with time zone` | Não | Data e hora de conclusão ou devolução do encaminhamento. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do encaminhamento. |
| `de_pessoa_id` | `bigint` | Não | Pessoa que realizou o envio (nulo quando roteamento automático na entrada). |
| `de_unidade_id` | `bigint` | Não | Unidade remetente do encaminhamento. |
| `encaminhamento_origem_id` | `bigint` | Não | Encaminhamento anterior que originou este reencaminhamento na cadeia (RF-TRA-06). |
| `manifestacao_id` | `bigint` | Sim | Identificador da manifestação encaminhada. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `para_pessoa_id` | `bigint` | Não | Pessoa específica designada no destino, quando indicada (RF-TRA-01). |
| `para_unidade_id` | `bigint` | Sim | Unidade interna ou ente externo destinatário do encaminhamento. |
| `visto_por_id` | `bigint` | Não | Pessoa da unidade que registrou a ciência inicial do encaminhamento. |

### `enderecos`

Endereços normalizados obtidos por busca-ou-cria via API de CEP.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do endereço reutilizado por solicitantes e ocorrências. |
| `cep` | `character varying(8)` | Sim | CEP armazenado como texto de 8 dígitos numéricos, preservando zero à esquerda. |
| `logradouro` | `character varying(200)` | Sim | Nome do logradouro (rua, avenida, praça) sem abreviação divergente. |
| `lat` | `numeric(9,6)` | Não | Latitude geográfica em graus decimais (WGS84). |
| `lng` | `numeric(9,6)` | Não | Longitude geográfica em graus decimais (WGS84). |
| `bairro_id` | `bigint` | Sim | Identificador do bairro ao qual o endereço pertence. |

### `evidencias_resolucao`

Evidências antes e depois para comprovação de resultado ao cidadão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da evidência de resolução. |
| `tipo_etapa` | `character varying(10)` | Sim | Etapa da evidência (antes ou depois da intervenção). |
| `nome_original` | `character varying(255)` | Sim | Nome original do arquivo de evidência. |
| `storage_path` | `character varying(500)` | Sim | Caminho lógico do arquivo no armazenamento privado. |
| `descricao` | `character varying(240)` | Sim | Legenda curta explicando o estado registrado na evidência. |
| `publica` | `boolean` | Sim | Indica se a evidência pode aparecer no mapa público (proibido para denúncias). |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de registro da evidência. |
| `manifestacao_id` | `bigint` | Sim | Manifestação vinculada à evidência de antes ou depois. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da evidência. |

### `execucoes_regras`

Histórico rastreável das execuções de regras de automação.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da execução da regra. |
| `sucesso` | `boolean` | Sim | Indica se a ação automática foi executada com sucesso. |
| `detalhe` | `text` | Sim | Descrição resumida do resultado da execução automática. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora da execução automática. |
| `manifestacao_id` | `bigint` | Sim | Manifestação afetada pela regra automática. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `regra_id` | `bigint` | Sim | Regra de automação aplicada. |

### `feriados`

Calendário de feriados nacionais e locais por órgão para cálculo de prazos.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do feriado. |
| `data` | `date` | Sim | Data do feriado considerada na contagem de prazos em dias úteis. |
| `descricao` | `character varying(150)` | Sim | Nome ou motivo oficial do feriado. |
| `orgao_id` | `bigint` | Não | Identificador do órgão; nulo representa feriado nacional aplicável a todos. |

### `formulario_campo_opcoes`

Opções normalizadas de campos de lista do formulário configurável.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da opção de seleção do campo. |
| `valor` | `character varying(80)` | Sim | Valor técnico armazenado ao selecionar esta opção. |
| `rotulo` | `character varying(120)` | Sim | Texto exibido ao usuário para escolha na lista. |
| `ordem` | `smallint` | Sim | Ordem de apresentação da opção dentro da lista. |
| `campo_id` | `bigint` | Sim | Identificador do campo do formulário ao qual a opção pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento direto por RLS. |

### `formulario_campos`

Campos fixos e extras configuráveis do formulário de entrada do órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da definição de campo do formulário. |
| `chave` | `character varying(60)` | Sim | Identificador técnico único do campo dentro do formulário do órgão. |
| `rotulo` | `character varying(120)` | Sim | Rótulo acessível exibido ao cidadão no formulário. |
| `tipo` | `character varying(15)` | Sim | Tipo de dado do campo (texto, lista ou data). |
| `obrigatorio` | `boolean` | Sim | Indica se o preenchimento do campo é obrigatório quando exibido. |
| `campo_legal_fixo` | `boolean` | Sim | Indica campo exigido por lei que não pode ser removido ou desativado. |
| `publico_alvo` | `character varying(30)` | Sim | Perfil de manifestante que aciona a exibição condicional deste campo. |
| `condicao_tipo_manifestacao` | `character varying(30)` | Sim | Tipo de manifestação que aciona a exibição condicional deste campo. |
| `ordem` | `smallint` | Sim | Ordem numérica de exibição do campo no formulário. |
| `ativo` | `boolean` | Sim | Indica se o campo está ativo para novas manifestações. |
| `condicao_assunto_id` | `bigint` | Não | Assunto específico que aciona a exibição condicional deste campo. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da configuração do campo. |

### `ia_sugestoes`

Sugestões de IA auditáveis e obrigatoriamente revisadas por servidor.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da sugestão de IA. |
| `tipo_sugestao` | `character varying(20)` | Sim | Função executada pela IA (classificação, resumo, resposta, destino ou transcrição). |
| `conteudo_sugerido` | `text` | Sim | Texto ou justificativa sugerida pela IA para revisão humana. |
| `texto_enviado_mascarado` | `text` | Sim | Cópia auditável do texto enviado ao modelo já sem dados pessoais (RNF-IA-03). |
| `urgencia_sugerida` | `character varying(15)` | Sim | Nível de urgência sugerido (baixa, media ou alta). |
| `decisao` | `character varying(15)` | Sim | Decisão humana sobre a sugestão (pendente, aceita, editada ou rejeitada). |
| `texto_final` | `text` | Sim | Texto final efetivamente adotado após revisão humana. |
| `revisado_em` | `timestamp with time zone` | Não | Data e hora da revisão humana da sugestão. |
| `provedor` | `character varying(40)` | Sim | Identificador do provedor ou motor de IA utilizado. |
| `tempo_ms` | `integer` | Sim | Latência em milissegundos para geração da sugestão. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação da sugestão de IA. |
| `assunto_sugerido_id` | `bigint` | Não | Assunto sugerido pela IA na triagem, quando aplicável. |
| `manifestacao_id` | `bigint` | Sim | Manifestação vinculada à sugestão gerada. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta sugestão. |
| `revisado_por_id` | `bigint` | Não | Servidor responsável por aceitar, editar ou rejeitar a sugestão. |
| `unidade_sugerida_id` | `bigint` | Não | Unidade sugerida pela IA na triagem ou após fora de atribuição. |

### `jobs`

Fila simples e histórico de tarefas agendadas executadas por cron.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da execução do job. |
| `tipo` | `character varying(60)` | Sim | Nome técnico da rotina agendada (ex.: processar_prazos_diarios). |
| `referencia` | `character varying(120)` | Sim | Chave textual de referência da execução (ex.: data ISO processada). |
| `executar_em` | `timestamp with time zone` | Sim | Horário programado para execução do job. |
| `status` | `character varying(20)` | Sim | Estado atual do processamento do job. |
| `tentativas` | `smallint` | Sim | Número de tentativas executadas até a conclusão ou falha. |
| `erro` | `text` | Sim | Mensagem de erro resumida em caso de falha. |
| `executado_em` | `timestamp with time zone` | Não | Data e hora em que o job concluiu a execução. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do registro do job. |
| `orgao_id` | `bigint` | Não | Órgão alvo do job (nulo quando execução global abrangendo todos os órgãos). |

### `limites_requisicao_ip`

Eventos de controle de taxa por IP em rotas públicas (RNF-POR-08).

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do evento contabilizado no controle de taxa. |
| `ip` | `inet` | Sim | Endereço IP de origem da requisição pública. |
| `escopo` | `character varying(40)` | Sim | Escopo da rota protegida (ex.: registro_publico, consulta_publica). |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora exatas da requisição contabilizada na janela deslizante. |

### `linhas_importacao_recusadas`

Linhas recusadas com respectivo motivo durante importação em lote CSV.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do registro de linha recusada. |
| `numero_linha` | `integer` | Sim | Número da linha no arquivo CSV original (incluindo cabeçalho na linha 1). |
| `conteudo_resumido` | `character varying(300)` | Sim | Resumo sanitizado do conteúdo da linha recusada para diagnóstico. |
| `motivo` | `text` | Sim | Descrição objetiva do motivo de recusa desta linha. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão do lote para isolamento direto por RLS. |
| `lote_id` | `bigint` | Sim | Lote de importação ao qual esta recusa pertence. |

### `lotacoes`

Vínculos e papéis das pessoas nas unidades com histórico de vigência.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da lotação da pessoa em uma unidade do órgão. |
| `papel` | `character varying(30)` | Sim | Papel exercido pela pessoa nesta unidade para autorização de ações. |
| `inicio` | `date` | Sim | Data de início de vigência do vínculo na unidade. |
| `fim` | `date` | Não | Data de desligamento do vínculo; nulo enquanto ativo, preservando histórico. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão ao qual o vínculo de lotação pertence. |
| `pessoa_id` | `bigint` | Sim | Identificador da pessoa vinculada à unidade. |
| `unidade_id` | `bigint` | Sim | Identificador da unidade interna ou ente externo do vínculo. |

### `lotes_importacao`

Lotes de importação em lote de manifestações por CSV (RF-MIG-01).

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do lote de importação CSV. |
| `arquivo_nome` | `character varying(200)` | Sim | Nome original do arquivo CSV importado. |
| `total_linhas` | `integer` | Sim | Total de linhas de dados lidas no arquivo CSV. |
| `importadas` | `integer` | Sim | Quantidade de manifestações importadas com sucesso neste lote. |
| `recusadas` | `integer` | Sim | Quantidade de linhas recusadas por erro de validação neste lote. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de processamento do lote de importação. |
| `criado_por_id` | `bigint` | Sim | Administrador do órgão que executou a importação do lote. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão destinatário da importação. |

### `manifestacoes`

Registros de ouvidoria e pedidos de acesso à informação (LAI).

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da manifestação ou pedido LAI. |
| `protocolo` | `character varying(10)` | Sim | Número de protocolo único no órgão no formato AAAA + 6 dígitos. |
| `codigo_acesso_hash` | `character varying(128)` | Sim | Hash seguro do código de acesso de 8 caracteres para consulta sem login. |
| `fluxo` | `character varying(15)` | Sim | Regime legal que rege prazos e recursos (ouvidoria ou lai). |
| `tipo` | `character varying(25)` | Sim | Tipo legal da demanda (reclamação, denúncia, sugestão, elogio, solicitação ou LAI). |
| `canal` | `character varying(20)` | Sim | Canal de entrada pelo qual a manifestação foi registrada. |
| `identificacao` | `character varying(15)` | Sim | Modo de identificação escolhido (identificada, sigilosa ou anonima). |
| `perfil_manifestante` | `character varying(20)` | Sim | Perfil do manifestante em relação ao órgão público. |
| `descricao` | `text` | Sim | Relato original registrado pelo cidadão (imutável após o registro). |
| `local_complemento` | `character varying(120)` | Sim | Número ou complemento informado para o local da ocorrência. |
| `local_referencia` | `character varying(200)` | Sim | Ponto de referência textual para localização da ocorrência. |
| `local_lat` | `numeric(9,6)` | Não | Latitude exata do ponto marcado ou capturado na ocorrência (WGS84). |
| `local_lng` | `numeric(9,6)` | Não | Longitude exata do ponto marcado ou capturado na ocorrência (WGS84). |
| `local_precisao_metros` | `integer` | Não | Precisão em metros da localização capturada no dispositivo do cidadão. |
| `status` | `character varying(30)` | Sim | Estado interno canônico da manifestação no motor de fluxo e prazos. |
| `prazo_final` | `date` | Sim | Data limite vigente para resposta conclusiva ao cidadão. |
| `prorrogada` | `boolean` | Sim | Indica se a prorrogação legal única já foi utilizada. |
| `suspensa_desde` | `timestamp with time zone` | Não | Data e hora do início da suspensão de prazo aguardando complementação. |
| `dias_suspensos` | `integer` | Sim | Total acumulado de dias em que o prazo ficou suspenso. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de registro oficial da manifestação. |
| `respondida_em` | `timestamp with time zone` | Não | Data e hora do envio da resposta conclusiva ao cidadão. |
| `encerrada_em` | `timestamp with time zone` | Não | Data e hora de encerramento definitivo da manifestação. |
| `assunto_id` | `bigint` | Sim | Assunto temático selecionado para classificação e roteamento. |
| `local_ocorrencia_id` | `bigint` | Não | Endereço normalizado em 3FN do local da ocorrência (separado do solicitante). |
| `orgao_id` | `bigint` | Sim | Identificador do órgão destinatário da manifestação. |
| `regiao_id` | `bigint` | Não | Região administrativa inferida ou associada ao local da ocorrência. |
| `solicitante_id` | `bigint` | Não | Referência ao solicitante; obrigatoriamente nulo em manifestação anônima. |
| `classificacao_original_assunto_id` | `bigint` | Não | Assunto original preservado antes da primeira reclassificação na triagem (RF-ATE-03). |
| `classificacao_original_tipo` | `character varying(25)` | Sim | Tipo legal original preservado antes da primeira reclassificação na triagem (RF-ATE-03). |
| `manifestacao_principal_id` | `bigint` | Não | Manifestação principal à qual esta duplicada foi unificada na triagem (RF-ATE-03). |
| `alerta_prazo` | `character varying(15)` | Sim | Nível do semáforo atualizado pelo processo diário de prazos (RF-PRZ-06). |
| `ciencia_resposta_em` | `timestamp with time zone` | Não | Data e hora da primeira ciência da resposta pelo cidadão (marco inicial do recurso LAI). |
| `dias_prorrogados` | `integer` | Sim | Quantidade de dias adicionados por prorrogação única autorizada pelo ouvidor (RN-PRZ-02). |
| `prazo_complementacao_final` | `date` | Não | Data limite para o cidadão responder ao pedido de complementação (RN-PRZ-05). |

### `membros_comissao`

Membros autorizados a acessar apurações da comissão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do vínculo do membro na comissão. |
| `papel_comissao` | `character varying(20)` | Sim | Papel desempenhado na comissão (presidente ou membro). |
| `ativo` | `boolean` | Sim | Indica se a participação do membro na comissão está vigente. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de inclusão do membro na comissão. |
| `comissao_id` | `bigint` | Sim | Comissão de apuração à qual o membro pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `pessoa_id` | `bigint` | Sim | Servidor ou conselheiro designado como membro da comissão. |

### `mensagens_internas`

Mensagens internas entre unidades e servidores, sempre ocultas ao cidadão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da mensagem interna. |
| `texto` | `text` | Sim | Conteúdo da mensagem interna (nunca exposto na consulta pública do cidadão). |
| `lida_em` | `timestamp with time zone` | Não | Data e hora em que a mensagem interna foi marcada como lida. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de envio da mensagem interna. |
| `de_pessoa_id` | `bigint` | Sim | Pessoa da equipe remetente da mensagem interna. |
| `lida_por_id` | `bigint` | Não | Pessoa que registrou a leitura da mensagem interna. |
| `manifestacao_id` | `bigint` | Sim | Manifestação à qual a conversa interna se refere. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `para_pessoa_id` | `bigint` | Não | Pessoa destinatária específica da mensagem interna, quando indicada. |
| `para_unidade_id` | `bigint` | Não | Unidade destinatária da mensagem interna, quando direcionada a um setor. |

### `mensagens_whatsapp`

Mensagens recebidas e enviadas nas conversas de WhatsApp do órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da mensagem de WhatsApp. |
| `direcao` | `character varying(10)` | Sim | Indica se a mensagem é de entrada (cidadão) ou saída (sistema/atendente). |
| `conteudo` | `text` | Sim | Texto da mensagem recebida ou enviada no canal. |
| `provedor_id` | `character varying(120)` | Sim | Identificador externo do BSP para garantir idempotência do webhook. |
| `enviada_em` | `timestamp with time zone` | Sim | Data e hora em que a mensagem foi processada. |
| `conversa_id` | `bigint` | Sim | Conversa à qual esta mensagem pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento direto por RLS. |

### `modelos_resposta`

Modelos de resposta parametrizados por órgão com substituição automática de variáveis.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do modelo de resposta. |
| `titulo` | `character varying(150)` | Sim | Título curto do modelo para seleção rápida na tela de detalhe. |
| `corpo` | `text` | Sim | Texto do modelo aceitando variáveis como {nome}, {protocolo} e {prazo}. |
| `ativo` | `boolean` | Sim | Indica se o modelo está ativo para uso no painel. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do modelo. |
| `assunto_id` | `bigint` | Não | Assunto opcional ao qual o modelo é recomendado. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono do modelo de resposta. |

### `municipios`

Municípios brasileiros identificados pelo código IBGE.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `codigo_ibge` | `character varying(7)` | Sim | Código oficial do município no IBGE com 7 dígitos. |
| `nome` | `character varying(120)` | Sim | Nome oficial do município. |
| `uf_sigla` | `character varying(2)` | Sim | Sigla da Unidade Federativa à qual o município pertence. |

### `notificacoes`

Fila transacional de avisos ao cidadão por e-mail e SMS com retentativas.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da notificação na fila transacional. |
| `canal` | `character varying(10)` | Sim | Canal utilizado para entrega desta notificação (email ou sms). |
| `evento` | `character varying(32)` | Sim | Evento da linha do tempo que originou o enfileiramento do aviso. |
| `destino` | `character varying(255)` | Sim | Endereço de e-mail ou telefone de destino da notificação. |
| `assunto` | `character varying(200)` | Sim | Assunto já renderizado enviado ao destinatário quando aplicável. |
| `corpo` | `text` | Sim | Conteúdo textual já renderizado da mensagem enfileirada. |
| `status` | `character varying(16)` | Sim | Situação atual na fila (pendente, enviada, falha ou esgotada). |
| `tentativas` | `smallint` | Sim | Quantidade de tentativas já executadas para esta notificação. |
| `max_tentativas` | `smallint` | Sim | Limite máximo de tentativas (tentativa inicial mais 3 retentativas). |
| `proxima_tentativa_em` | `timestamp with time zone` | Sim | Data e hora a partir da qual o worker pode processar ou retentar este envio. |
| `enviado_em` | `timestamp with time zone` | Não | Data e hora da entrega confirmada pelo provedor de envio. |
| `ultimo_erro` | `text` | Sim | Mensagem resumida do último erro reportado pelo provedor. |
| `custo_centavos` | `integer` | Sim | Custo unitário contabilizado em centavos de real (aplicável principalmente a SMS). |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do registro na fila de notificações. |
| `manifestacao_id` | `bigint` | Sim | Manifestação vinculada ao aviso enviado ao cidadão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão emissor da notificação. |

### `orgao_configuracao`

Configurações tipadas de prazos, segurança e identidade visual de cada órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da configuração do órgão. |
| `prazo_ouvidoria_dias` | `smallint` | Sim | Prazo padrão em dias para resposta conclusiva de ouvidoria (Lei 13.460). |
| `prazo_prorrogacao_ouvidoria_dias` | `smallint` | Sim | Prazo adicional único de prorrogação de ouvidoria em dias. |
| `prazo_lai_dias` | `smallint` | Sim | Prazo padrão em dias para resposta a pedido de acesso à informação (LAI). |
| `prazo_prorrogacao_lai_dias` | `smallint` | Sim | Prazo adicional único de prorrogação para pedidos LAI em dias. |
| `prazo_setor_dias` | `smallint` | Sim | Prazo padrão em dias atribuído ao setor ou ente externo no encaminhamento. |
| `contagem_dias` | `character varying(10)` | Sim | Regra de contagem dos prazos do órgão (corridos ou úteis). |
| `tempo_inatividade_minutos` | `smallint` | Sim | Tempo máximo em minutos de inatividade antes de encerrar a sessão do painel. |
| `whatsapp_avisos_ativos` | `boolean` | Sim | Indica se o órgão habilitou envio ativo de avisos por WhatsApp. |
| `nome_exibicao` | `character varying(200)` | Sim | Nome institucional curto exibido no cabeçalho do portal e do painel. |
| `brasao_url` | `character varying(500)` | Sim | Endereço da imagem oficial do brasão ou logotipo do órgão. |
| `cor_primaria` | `character varying(7)` | Sim | Cor hexadecimal primária da identidade visual do órgão. |
| `cor_secundaria` | `character varying(7)` | Sim | Cor hexadecimal secundária (escura) usada no menu e destaques do órgão. |
| `cor_fundo` | `character varying(7)` | Sim | Cor hexadecimal de fundo usada para validação de contraste WCAG AA. |
| `texto_termo_lgpd` | `text` | Sim | Texto do termo de ciência e tratamento de dados pessoais (LGPD) do órgão. |
| `link_carta_servicos` | `character varying(500)` | Sim | URL pública da Carta de Serviços ao Usuário do órgão. |
| `atualizado_em` | `timestamp with time zone` | Sim | Data e hora da última atualização da configuração do órgão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão ao qual a configuração pertence (1 para 1). |
| `modo_encaminhamento_assunto` | `character varying(15)` | Sim | Define se a unidade padrão do assunto apenas sugere ou encaminha direto no registro (RF-ATE-13). |
| `permitir_reencaminhamento_unidade` | `boolean` | Sim | Indica se unidades destinatárias podem reencaminhar encaminhamentos a terceiros (RF-TRA-06). |
| `prazo_reabertura_dias` | `smallint` | Sim | Prazo máximo em dias após encerramento para reabrir manifestação com justificativa (RN-ATE-09). |
| `prazo_complementacao_dias` | `smallint` | Sim | Prazo concedido ao cidadão para responder pedido de complementação em dias (RN-PRZ-01). |
| `prazo_prorrogacao_setor_dias` | `smallint` | Sim | Prazo adicional único de prorrogação para retorno de setor em dias (RN-PRZ-01). |
| `prazo_recurso_decisao_dias` | `smallint` | Sim | Prazo em dias para autoridade decidir recurso LAI em cada instância (RN-REC-02). |
| `prazo_recurso_interposicao_dias` | `smallint` | Sim | Prazo em dias para o cidadão interpor recurso LAI após ciência da resposta (RN-REC-01). |
| `sms_avisos_ativos` | `boolean` | Sim | Indica se o órgão habilitou envio opcional de avisos por SMS com controle de custo. |
| `url_base_portal` | `character varying(300)` | Sim | URL pública base do portal usada para compor links absolutos em notificações. |
| `retencao_dados_meses` | `smallint` | Sim | Prazo de retenção em meses antes da anonimização automática de dados pessoais (RNF-CON-02). |

### `orgaos`

Órgãos públicos atendidos pela plataforma multi-órgão VOX.ia.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do órgão público (chave de isolamento multi-órgão). |
| `nome` | `character varying(200)` | Sim | Razão social ou nome oficial do órgão público. |
| `tipo` | `character varying(20)` | Sim | Categoria institucional do órgão (prefeitura, câmara, conselho, estatal etc.). |
| `cnpj` | `character varying(14)` | Sim | CNPJ do órgão armazenado como texto de 14 dígitos numéricos. |
| `slug` | `character varying(80)` | Sim | Identificador amigável único usado na URL do portal do órgão. |
| `ativo` | `boolean` | Sim | Indica se o órgão está ativo para atendimento e acesso ao painel. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do cadastro do órgão. |
| `municipio_ibge` | `character varying(7)` | Sim | Código IBGE do município sede do órgão (define a UF por 3FN). |

### `paineis_salvos`

Filtros de indicadores gerenciais salvos e parametrizados por órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do painel salvo de indicadores. |
| `nome` | `character varying(120)` | Sim | Título descritivo do recorte de indicadores salvo pelo órgão. |
| `fluxo` | `character varying(15)` | Sim | Filtro opcional de regime legal (ouvidoria, lai ou vazio para todos). |
| `tipo` | `character varying(25)` | Sim | Filtro opcional de tipo legal de manifestação. |
| `canal` | `character varying(20)` | Sim | Filtro opcional de canal de entrada das manifestações. |
| `bairro_filtro` | `character varying(120)` | Sim | Nome padronizado do bairro filtrado neste painel, quando aplicável. |
| `periodo_dias` | `smallint` | Sim | Janela relativa padrão em dias utilizada quando datas fixas estão vazias. |
| `data_inicio` | `date` | Não | Data inicial fixa opcional do recorte analítico. |
| `data_fim` | `date` | Não | Data final fixa opcional do recorte analítico. |
| `compartilhado` | `boolean` | Sim | Indica se o recorte salvo fica visível aos demais gestores do órgão. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do painel salvo. |
| `atualizado_em` | `timestamp with time zone` | Sim | Data e hora da última atualização dos filtros salvos. |
| `assunto_id` | `bigint` | Não | Assunto específico filtrado neste painel, quando selecionado. |
| `criado_por_id` | `bigint` | Sim | Pessoa da equipe que criou o recorte de filtros. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono do painel salvo. |
| `unidade_id` | `bigint` | Não | Unidade ou secretaria específica filtrada neste painel. |

### `pesquisas_satisfacao`

Avaliações de satisfação do cidadão respondidas por link único.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da pesquisa de satisfação do cidadão. |
| `token_hash` | `character varying(64)` | Sim | Hash SHA-256 do token único enviado no link da pesquisa de satisfação. |
| `nota` | `smallint` | Não | Nota atribuída pelo cidadão de 1 a 5 após a resposta conclusiva. |
| `resolvido` | `boolean` | Não | Indica se o cidadão considerou sua demanda resolvida. |
| `comentario` | `text` | Sim | Comentário livre opcional registrado pelo cidadão na avaliação. |
| `respondido_em` | `timestamp with time zone` | Não | Data e hora em que a pesquisa foi respondida (bloqueia novos envios). |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação da pesquisa após a resposta conclusiva. |
| `manifestacao_id` | `bigint` | Sim | Manifestação concluída avaliada pelo cidadão (1 para 1). |
| `orgao_id` | `bigint` | Sim | Identificador do órgão avaliado na pesquisa. |

### `pessoas`

Pessoas (servidores e técnicos externos) que atuam nas manifestações.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da pessoa vinculável a unidades e encaminhamentos. |
| `nome` | `character varying(200)` | Sim | Nome completo da pessoa exibido na linha do tempo e nas lotações. |
| `email` | `character varying(254)` | Sim | E-mail de contato ou autenticação da pessoa. |
| `telefone` | `character varying(20)` | Sim | Telefone de contato armazenado como texto sem formatação fixa. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do cadastro da pessoa. |
| `user_id` | `integer` | Não | Usuário Django opcional vinculado para acesso autenticado ao painel. |

### `protocolos_devolucao_exclusao`

Protocolos formais de devolução da base e exclusão comprovada ao sucessor.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do protocolo de devolução e exclusão contratual. |
| `exportacao_sha256` | `character varying(64)` | Sim | Resumo SHA-256 do pacote estruturado entregue ao sucessor antes da exclusão. |
| `exportacao_confirmada_em` | `timestamp with time zone` | Sim | Data e hora da confirmação de exportação completa do órgão (pré-requisito). |
| `exclusao_executada_em` | `timestamp with time zone` | Não | Data e hora em que a exclusão definitiva dos dados operacionais foi concluída. |
| `total_manifestacoes_excluidas` | `integer` | Sim | Quantidade de manifestações definitivamente removidas na exclusão. |
| `total_solicitantes_excluidos` | `integer` | Sim | Quantidade de cadastros de solicitantes removidos na exclusão. |
| `termo_texto` | `text` | Sim | Texto consolidado do Termo de Exclusão Comprovada emitido ao fim do contrato. |
| `executado_por_id` | `bigint` | Sim | Administrador responsável pela confirmação da devolução e exclusão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão alvo da devolução e exclusão comprovada. |

### `recursos_lai`

Recursos de pedidos de acesso à informação (LAI) em 1ª e 2ª instâncias.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do recurso LAI. |
| `instancia` | `smallint` | Sim | Instância recursal (1 para primeira instância, 2 para segunda instância). |
| `justificativa` | `text` | Sim | Razões apresentadas pelo cidadão para revisão da decisão anterior. |
| `prazo_decisao` | `date` | Sim | Data limite legal para a autoridade decidir este recurso (5 dias, art. 15 § único). |
| `situacao` | `character varying(25)` | Sim | Situação atual do recurso (aberto, deferido, indeferido ou parcialmente_deferido). |
| `decisao_texto` | `text` | Sim | Fundamentação escrita da decisão da autoridade competente. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora em que o cidadão interpôs o recurso. |
| `decidido_em` | `timestamp with time zone` | Não | Data e hora em que a autoridade registrou a decisão do recurso. |
| `autoridade_pessoa_id` | `bigint` | Não | Pessoa com papel de autoridade de recurso responsável pela decisão. |
| `manifestacao_id` | `bigint` | Sim | Pedido LAI objeto do recurso. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `recurso_anterior_id` | `bigint` | Não | Recurso de 1ª instância que originou o recurso de 2ª instância. |

### `regioes`

Regiões administrativas ou áreas de atuação territorial de cada órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da região administrativa do órgão. |
| `nome` | `character varying(120)` | Sim | Nome da região administrativa ou subprefeitura. |
| `contorno` | `text` | Sim | Representação textual do polígono geográfico (WKT/GeoJSON) da região. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da divisão regional. |

### `regras_automacao`

Regras declarativas quando-se-então do órgão sem violar travas legais.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da regra de automação. |
| `nome` | `character varying(150)` | Sim | Nome legível da regra exibido na linha do tempo das execuções (RF-AUT-03). |
| `ativa` | `boolean` | Sim | Indica se a regra está ativa para execução automática. |
| `gatilho` | `character varying(25)` | Sim | Evento que dispara a avaliação da regra. |
| `condicao_tipo` | `character varying(30)` | Sim | Condição opcional pelo tipo da manifestação. |
| `condicao_canal` | `character varying(20)` | Sim | Condição opcional pelo canal de entrada. |
| `condicao_identificacao` | `character varying(20)` | Sim | Condição opcional pelo nível de identificação do manifestante. |
| `condicao_resultado_parecer` | `character varying(30)` | Sim | Condição opcional pelo resultado do parecer técnico. |
| `acao` | `character varying(30)` | Sim | Ação segura executada quando as condições da regra são atendidas. |
| `prazo_acao_dias` | `smallint` | Não | Prazo em dias atribuído ao encaminhamento automático, quando aplicável. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação da regra de automação. |
| `condicao_assunto_id` | `bigint` | Não | Condição opcional pelo assunto da manifestação. |
| `destino_unidade_id` | `bigint` | Não | Unidade destinatária quando a ação for encaminhar. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta regra. |

### `reiteracoes_manifestacao`

Reiterações de manifestações e escalonamento automático à chefia.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da reiteração. |
| `canal` | `character varying(20)` | Sim | Canal utilizado pelo cidadão para reiterar (web, whatsapp etc.). |
| `observacao` | `text` | Sim | Texto opcional de cobrança informado pelo cidadão. |
| `escalou_chefia` | `boolean` | Sim | Indica se esta reiteração atingiu o limite e escalou para a chefia da ouvidoria. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora em que a reiteração foi registrada. |
| `manifestacao_id` | `bigint` | Sim | Manifestação reiterada pelo cidadão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da manifestação reiterada. |

### `respostas`

Respostas intermediárias e conclusivas emitidas ao cidadão pela ouvidoria.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da resposta registrada. |
| `tipo` | `character varying(20)` | Sim | Natureza da resposta ao cidadão (intermediaria ou conclusiva). |
| `texto` | `text` | Sim | Conteúdo oficial da resposta disponibilizado ao cidadão. |
| `meio` | `character varying(20)` | Sim | Meio de entrega da resposta ao cidadão. |
| `justificativa_pendencia` | `text` | Sim | Justificativa obrigatória caso haja encaminhamento ainda não respondido na conclusão. |
| `enviada_em` | `timestamp with time zone` | Sim | Data e hora em que a resposta foi registrada e enviada. |
| `autor_pessoa_id` | `bigint` | Sim | Pessoa da ouvidoria que assinou e emitiu a resposta. |
| `manifestacao_id` | `bigint` | Sim | Manifestação à qual a resposta pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |

### `rotas_regionais`

Mapeamento de regiões administrativas e assuntos para roteamento automático.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da rota regional. |
| `ativa` | `boolean` | Sim | Indica se a rota regional está ativa para novos registros. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de cadastro da rota regional. |
| `assunto_id` | `bigint` | Não | Assunto opcional que restringe a rota regional. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono desta rota regional. |
| `regiao_id` | `bigint` | Sim | Região administrativa cujo polígono aciona o roteamento. |
| `unidade_id` | `bigint` | Sim | Unidade ou subprefeitura destinatária automática. |

### `sequencias_protocolo`

Controle atômico de numeração sequencial de protocolos por órgão e ano.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da sequência anual de protocolo do órgão. |
| `ano` | `smallint` | Sim | Ano de referência (AAAA) da numeração do protocolo. |
| `ultimo_numero` | `integer` | Sim | Último número sequencial emitido no ano para o órgão. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da numeração sequencial. |

### `solicitante_contatos`

Contatos adicionais normalizados em 3FN para cada solicitante.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do meio de contato do solicitante. |
| `tipo` | `character varying(20)` | Sim | Tipo do canal de contato (telefone, whatsapp ou email). |
| `valor` | `character varying(120)` | Sim | Número ou endereço de contato armazenado como texto sem máscara fixa. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `solicitante_id` | `bigint` | Sim | Identificador do solicitante titular do contato. |

### `solicitantes`

Solicitantes (pessoa física ou jurídica) de manifestações não anônimas.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do solicitante dentro do órgão. |
| `tipo_pessoa` | `character varying(15)` | Sim | Classificação do solicitante como pessoa física ou jurídica. |
| `nome` | `character varying(200)` | Sim | Nome completo ou razão social do solicitante. |
| `cpf_cifrado` | `text` | Sim | CPF cifrado em repouso para proteção de dados pessoais. |
| `cpf_hash` | `character varying(64)` | Sim | Resumo HMAC-SHA256 do CPF para localização de recorrentes sem expor o número. |
| `cnpj` | `character varying(14)` | Sim | CNPJ da pessoa jurídica armazenado como texto de 14 dígitos numéricos. |
| `email` | `character varying(254)` | Sim | E-mail principal informado pelo solicitante para notificações. |
| `consentimento_em` | `timestamp with time zone` | Não | Data e hora exatas em que o solicitante registrou aceite LGPD. |
| `origem` | `character varying(15)` | Sim | Origem do cadastro do solicitante (portal público ou atendimento interno). |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do cadastro do solicitante. |
| `endereco_id` | `bigint` | Não | Endereço normalizado em 3FN do solicitante (separado do local da ocorrência). |
| `orgao_id` | `bigint` | Sim | Identificador do órgão ao qual o solicitante pertence. |
| `termo_lgpd_versao_id` | `bigint` | Não | Versão específica do termo LGPD aceita pelo solicitante. |

### `status_exibicao`

Nomes e cores exibidos por órgão para os estados internos do fluxo.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do rótulo de status configurado pelo órgão. |
| `estado_interno` | `character varying(30)` | Sim | Código canônico interno do estado usado pelo motor de prazos. |
| `nome_exibido` | `character varying(80)` | Sim | Texto exibido ao cidadão e aos servidores para o estado interno. |
| `cor` | `character varying(7)` | Sim | Cor hexadecimal associada ao selo do status na interface. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono da personalização do status. |

### `templates_notificacao`

Modelos configuráveis de notificação por órgão, evento e canal.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do modelo de notificação do órgão. |
| `evento` | `character varying(32)` | Sim | Evento da manifestação que dispara este modelo de aviso. |
| `canal` | `character varying(10)` | Sim | Canal de entrega do modelo de notificação (email ou sms). |
| `assunto` | `character varying(200)` | Sim | Assunto parametrizado com variáveis para envio por e-mail. |
| `corpo` | `text` | Sim | Corpo do aviso parametrizado com variáveis como {protocolo} e {link_protocolo}. |
| `ativo` | `boolean` | Sim | Indica se este modelo personalizado do órgão está ativo para novos envios. |
| `atualizado_em` | `timestamp with time zone` | Sim | Data e hora da última alteração do modelo de notificação. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão dono deste modelo de notificação. |

### `tentativas_notificacao`

Histórico unitário de tentativas e falhas no disparo de notificações.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do log da tentativa de envio. |
| `numero_tentativa` | `smallint` | Sim | Ordem sequencial da tentativa executada (1 a max_tentativas). |
| `sucesso` | `boolean` | Sim | Indica se o provedor aceitou a entrega nesta tentativa. |
| `erro` | `text` | Sim | Detalhe do erro retornado pelo provedor quando sucesso é falso. |
| `ocorrido_em` | `timestamp with time zone` | Sim | Momento exato da execução da tentativa de entrega. |
| `notificacao_id` | `bigint` | Sim | Notificação à qual esta tentativa de entrega pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão da notificação (para isolamento RLS direto). |

### `termos_lgpd_versoes`

Versões publicadas do termo de consentimento LGPD por órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da versão do termo de consentimento LGPD. |
| `versao` | `character varying(20)` | Sim | Identificador da versão do termo (ex.: v1.0). |
| `texto` | `text` | Sim | Texto integral da versão do termo apresentado ao cidadão. |
| `publicado_em` | `timestamp with time zone` | Sim | Data e hora de publicação desta versão do termo. |
| `ativo` | `boolean` | Sim | Indica se esta é a versão vigente para novos aceites. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão titular do termo LGPD. |

### `tokens_redefinicao_senha`

Tokens de uso único para redefinição de senha com validade máxima de 1 hora.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do token de redefinição de senha. |
| `token_hash` | `character varying(128)` | Sim | Hash SHA-256 do token enviado ao e-mail validado do usuário. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de emissão do token de redefinição. |
| `expira_em` | `timestamp with time zone` | Sim | Data e hora limite de validade do token (máximo de 1 hora após criação). |
| `usado_em` | `timestamp with time zone` | Não | Data e hora em que o token foi consumido; impede reutilização. |
| `user_id` | `integer` | Sim | Identificador do usuário solicitante da redefinição de senha. |

### `tramites`

Histórico imutável (somente inclusão) de eventos de cada manifestação.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do evento na linha do tempo da manifestação. |
| `evento` | `character varying(35)` | Sim | Tipo de evento ocorrido na linha do tempo da manifestação. |
| `texto` | `text` | Sim | Descrição ou despacho registrado no trâmite. |
| `visivel_cidadao` | `boolean` | Sim | Indica se este trâmite pode ser exibido ao cidadão na consulta pública. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora exatas em que o trâmite foi registrado. |
| `autor_pessoa_id` | `bigint` | Não | Pessoa da equipe autora do trâmite (nulo quando ação do cidadão). |
| `manifestacao_id` | `bigint` | Sim | Identificador da manifestação à qual o trâmite pertence. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento direto por RLS. |
| `encaminhamento_id` | `bigint` | Não | Encaminhamento específico associado ao evento na cadeia de tramitação (E3). |

### `ufs`

Unidades federativas do Brasil em terceira forma normal.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `sigla` | `character varying(2)` | Sim | Sigla oficial da Unidade Federativa (ex.: SP, DF). |
| `nome` | `character varying(60)` | Sim | Nome oficial por extenso da Unidade Federativa. |

### `unidades`

Árvore de unidades internas e entes externos de cada órgão.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da unidade organizacional ou ente externo. |
| `nome` | `character varying(200)` | Sim | Nome completo da secretaria, setor interno ou ente externo. |
| `sigla` | `character varying(30)` | Sim | Sigla abreviada da unidade exibida em filas e relatórios. |
| `tipo` | `character varying(10)` | Sim | Classificação da unidade como interna ao órgão ou ente externo. |
| `natureza` | `character varying(80)` | Sim | Descrição da natureza institucional (ex.: secretaria, concessionária, conselho). |
| `email` | `character varying(254)` | Sim | E-mail institucional da unidade para recebimento de avisos e links. |
| `ativo` | `boolean` | Sim | Indica se a unidade está ativa para receber novos encaminhamentos. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão ao qual a unidade pertence. |
| `unidade_pai_id` | `bigint` | Não | Referência hierárquica para a unidade superior na árvore organizacional. |

### `uploads_assinados`

Solicitações temporárias de upload assinado de anexos.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da solicitação de upload assinado. |
| `token_hash` | `character varying(128)` | Sim | Hash SHA-256 do token assinado de uso único para envio do anexo. |
| `storage_path` | `character varying(500)` | Sim | Caminho reservado no bucket privado para gravação do arquivo. |
| `nome_original` | `character varying(255)` | Sim | Nome original declarado para o arquivo. |
| `mime_esperado` | `character varying(100)` | Sim | Tipo MIME permitido declarado para o upload. |
| `tamanho_max_bytes` | `integer` | Sim | Limite máximo de tamanho autorizado para este upload em bytes. |
| `expira_em` | `timestamp with time zone` | Sim | Prazo curto de validade da URL assinada de upload. |
| `usado_em` | `timestamp with time zone` | Não | Data e hora em que o upload assinado foi concluído. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de emissão da autorização de upload. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão associado ao upload. |

### `valor_campo`

Valores tipados em 3FN dos campos extras configurados por manifestação.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do valor preenchido em campo extra do formulário. |
| `valor_texto` | `text` | Sim | Valor preenchido quando o campo é do tipo texto. |
| `valor_data` | `date` | Não | Valor preenchido quando o campo é do tipo data. |
| `campo_id` | `bigint` | Sim | Definição do campo do formulário respondido. |
| `manifestacao_id` | `bigint` | Sim | Identificador da manifestação à qual o valor pertence. |
| `opcao_id` | `bigint` | Não | Opção selecionada quando o campo é do tipo lista. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento direto por RLS. |

### `versoes_pseudonimizadas`

Versão pseudonimizada do relato entregue a entes externos e áreas sem expor o titular.

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único da versão pseudonimizada. |
| `texto_editado` | `text` | Sim | Texto do relato com nomes, documentos e contatos do solicitante suprimidos. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação da versão pseudonimizada. |
| `atualizado_em` | `timestamp with time zone` | Sim | Data e hora da última atualização da versão pseudonimizada. |
| `autor_pessoa_id` | `bigint` | Não | Pessoa da ouvidoria responsável pela revisão pseudonimizada. |
| `manifestacao_id` | `bigint` | Sim | Manifestação original protegida por esta versão pseudonimizada. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |

### `vinculos`

Relacionamentos entre manifestações do mesmo órgão (base do grafo de vínculos).

| Coluna | Tipo | Obrigatório | Definição |
| --- | --- | --- | --- |
| `id` | `bigint` | Sim | Identificador único do vínculo entre manifestações. |
| `tipo` | `character varying(25)` | Sim | Classificação do vínculo (mesmo_fato, mesmo_manifestante, duplicada etc.). |
| `justificativa` | `text` | Sim | Justificativa do ouvidor ao criar o vínculo entre as manifestações. |
| `origem_vinculo` | `character varying(15)` | Sim | Indica se o vínculo foi criado manualmente ou aceito de sugestão. |
| `criado_em` | `timestamp with time zone` | Sim | Data e hora de criação do vínculo. |
| `criado_por_id` | `bigint` | Sim | Pessoa da equipe que criou ou confirmou o vínculo. |
| `destino_id` | `bigint` | Sim | Manifestação vinculada como destino do relacionamento. |
| `orgao_id` | `bigint` | Sim | Identificador do órgão para isolamento multi-órgão por RLS. |
| `origem_id` | `bigint` | Sim | Manifestação de origem do relacionamento. |

## Views

### `analitico.dim_assunto`

Visão isolada por app.orgao_id da dimensão de assuntos.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `assunto_id` | `bigint` | Identificador único do assunto. |
| `orgao_id` | `bigint` | Identificador do órgão dono do assunto. |
| `rotulo_assunto` | `character varying(150)` | Título do assunto para agrupamentos gerenciais. |
| `assunto_ativo` | `boolean` | Indica se o assunto está ativo. |

### `analitico.dim_bairro`

Visão isolada por app.orgao_id da dimensão de bairros.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `orgao_id` | `bigint` | Identificador do órgão relacionado aos registros do bairro. |
| `bairro_id` | `bigint` | Identificador único do bairro normalizado. |
| `rotulo_bairro` | `character varying(120)` | Designação do bairro para agregação territorial. |
| `municipio_ibge` | `character varying(7)` | Código IBGE do município do bairro. |

### `analitico.dim_orgao`

Visão isolada por app.orgao_id da dimensão de órgãos.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `orgao_id` | `bigint` | Identificador único do órgão público. |
| `slug_orgao` | `character varying(80)` | Identificador amigável de URL do órgão. |
| `tipo_orgao` | `character varying(20)` | Categoria institucional do órgão. |
| `orgao_ativo` | `boolean` | Indica se o órgão está ativo. |
| `municipio_ibge` | `character varying(7)` | Código IBGE do município sede do órgão. |

### `analitico.dim_tempo`

Visão somente leitura da dimensão de tempo analítica.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `data_dia` | `date` | Data civil do calendário analítico. |
| `ano` | `integer` | Ano calendário de 4 dígitos. |
| `mes` | `integer` | Número do mês de 1 a 12. |
| `ano_mes` | `text` | Competência mensal no formato AAAA-MM. |
| `trimestre` | `integer` | Trimestre civil de 1 a 4. |

### `analitico.dim_unidade`

Visão isolada por app.orgao_id da dimensão de unidades.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `unidade_id` | `bigint` | Identificador único da unidade organizacional. |
| `orgao_id` | `bigint` | Identificador do órgão dono da unidade. |
| `sigla_unidade` | `character varying(30)` | Sigla resumida da unidade organizacional. |
| `rotulo_unidade` | `character varying(200)` | Designação institucional da unidade. |
| `tipo_unidade` | `character varying(10)` | Indica se a unidade é interna ou ente externo. |
| `unidade_ativa` | `boolean` | Indica se a unidade está ativa. |

### `analitico.fato_avaliacoes`

Visão analítica isolada por órgão das avaliações sem comentários livres.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `pesquisa_id` | `bigint` | Identificador técnico da avaliação respondida. |
| `orgao_id` | `bigint` | Identificador do órgão avaliado. |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação avaliada. |
| `data_resposta` | `date` | Data da resposta na pesquisa em UTC. |
| `ano_resposta` | `integer` | Ano civil da resposta na pesquisa. |
| `nota` | `smallint` | Nota atribuída de 1 a 5. |
| `resolvido` | `boolean` | Indica se o cidadão avaliou a demanda como resolvida. |

### `analitico.fato_encaminhamentos`

Visão analítica isolada por órgão dos encaminhamentos por unidade.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `encaminhamento_id` | `bigint` | Identificador técnico do encaminhamento. |
| `orgao_id` | `bigint` | Identificador do órgão proprietário. |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação vinculada. |
| `data_criacao` | `date` | Data do encaminhamento em UTC. |
| `unidade_id` | `bigint` | Identificador da unidade destinatária. |
| `rotulo_unidade` | `character varying(200)` | Designação da unidade destinatária. |
| `sigla_unidade` | `character varying(30)` | Sigla da unidade destinatária. |
| `situacao` | `character varying(20)` | Situação do encaminhamento. |
| `parecer_resultado` | `character varying(30)` | Resultado estruturado do parecer técnico. |
| `dias_retorno` | `integer` | Dias corridos até o retorno da unidade destinatária. |

### `analitico.fato_manifestacoes`

Visão analítica isolada por órgão e livre de dados pessoais das manifestações.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação. |
| `orgao_id` | `bigint` | Identificador do órgão proprietário. |
| `data_criacao` | `date` | Data do registro em UTC. |
| `ano_criacao` | `integer` | Ano civil do registro. |
| `ano_mes` | `text` | Competência mensal AAAA-MM do registro. |
| `fluxo` | `character varying(15)` | Regime legal aplicável (ouvidoria ou lai). |
| `tipo` | `character varying(25)` | Tipo legal da manifestação. |
| `canal` | `character varying(20)` | Canal de entrada da manifestação. |
| `status` | `character varying(30)` | Estado interno vigente da manifestação. |
| `identificacao` | `character varying(15)` | Modo de identificação escolhido no registro. |
| `perfil_manifestante` | `character varying(20)` | Perfil do manifestante em relação ao órgão. |
| `assunto_id` | `bigint` | Identificador do assunto temático. |
| `rotulo_assunto` | `character varying(150)` | Título do assunto temático. |
| `unidade_atual_id` | `bigint` | Identificador da unidade destinatária do último encaminhamento. |
| `rotulo_unidade_atual` | `character varying` | Designação da unidade atual ou Ouvidoria. |
| `rotulo_bairro` | `character varying` | Designação do bairro agregado da ocorrência. |
| `prazo_final` | `date` | Data limite legal de resposta. |
| `data_resposta` | `date` | Data da resposta conclusiva em UTC, quando respondida. |
| `data_encerramento` | `date` | Data do encerramento definitivo em UTC, quando encerrada. |
| `dias_ate_resposta` | `integer` | Dias corridos entre registro e resposta conclusiva. |
| `no_prazo` | `boolean` | Indica se a demanda foi atendida ou segue dentro do prazo legal. |
| `alerta_prazo` | `character varying(15)` | Último nível de semáforo do prazo. |
| `prorrogada` | `boolean` | Indica se houve prorrogação única do prazo. |
| `eh_denuncia` | `boolean` | Indica se o registro é denúncia para indicadores de integridade. |

### `analitico.mv_dim_assunto`

Dimensão materializada de assuntos por órgão.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `assunto_id` | `bigint` | Identificador único do assunto. |
| `orgao_id` | `bigint` | Identificador do órgão dono do assunto. |
| `rotulo_assunto` | `character varying(150)` | Título do assunto para agrupamentos gerenciais. |
| `assunto_ativo` | `boolean` | Indica se o assunto está ativo. |

### `analitico.mv_dim_bairro`

Dimensão materializada agregada de bairros das ocorrências.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `orgao_id` | `bigint` | Identificador do órgão relacionado aos registros do bairro. |
| `bairro_id` | `bigint` | Identificador único do bairro normalizado. |
| `rotulo_bairro` | `character varying(120)` | Designação do bairro para agregação territorial. |
| `municipio_ibge` | `character varying(7)` | Código IBGE do município do bairro. |

### `analitico.mv_dim_orgao`

Dimensão materializada institucional dos órgãos sem dados pessoais.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `orgao_id` | `bigint` | Identificador único do órgão público. |
| `slug_orgao` | `character varying(80)` | Identificador amigável de URL do órgão. |
| `tipo_orgao` | `character varying(20)` | Categoria institucional do órgão. |
| `orgao_ativo` | `boolean` | Indica se o órgão está ativo. |
| `municipio_ibge` | `character varying(7)` | Código IBGE do município sede do órgão. |

### `analitico.mv_dim_tempo`

Dimensão materializada de calendário analítico.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `data_dia` | `date` | Data civil do calendário analítico. |
| `ano` | `integer` | Ano calendário de 4 dígitos. |
| `mes` | `integer` | Número do mês de 1 a 12. |
| `ano_mes` | `text` | Competência mensal no formato AAAA-MM. |
| `trimestre` | `integer` | Trimestre civil de 1 a 4. |

### `analitico.mv_dim_unidade`

Dimensão materializada de unidades e secretarias.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `unidade_id` | `bigint` | Identificador único da unidade organizacional. |
| `orgao_id` | `bigint` | Identificador do órgão dono da unidade. |
| `sigla_unidade` | `character varying(30)` | Sigla resumida da unidade organizacional. |
| `rotulo_unidade` | `character varying(200)` | Designação institucional da unidade. |
| `tipo_unidade` | `character varying(10)` | Indica se a unidade é interna ou ente externo. |
| `unidade_ativa` | `boolean` | Indica se a unidade está ativa. |

### `analitico.mv_fato_avaliacoes`

Fato materializado de avaliações respondidas sem texto livre.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `pesquisa_id` | `bigint` | Identificador técnico da avaliação respondida. |
| `orgao_id` | `bigint` | Identificador do órgão avaliado. |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação avaliada. |
| `data_resposta` | `date` | Data da resposta na pesquisa em UTC. |
| `ano_resposta` | `integer` | Ano civil da resposta na pesquisa. |
| `nota` | `smallint` | Nota atribuída de 1 a 5. |
| `resolvido` | `boolean` | Indica se o cidadão avaliou a demanda como resolvida. |

### `analitico.mv_fato_encaminhamentos`

Fato materializado agregado de encaminhamentos por unidade.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `encaminhamento_id` | `bigint` | Identificador técnico do encaminhamento. |
| `orgao_id` | `bigint` | Identificador do órgão proprietário. |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação vinculada. |
| `data_criacao` | `date` | Data do encaminhamento em UTC. |
| `unidade_id` | `bigint` | Identificador da unidade destinatária. |
| `rotulo_unidade` | `character varying(200)` | Designação da unidade destinatária. |
| `sigla_unidade` | `character varying(30)` | Sigla da unidade destinatária. |
| `situacao` | `character varying(20)` | Situação do encaminhamento. |
| `parecer_resultado` | `character varying(30)` | Resultado estruturado do parecer técnico. |
| `dias_retorno` | `integer` | Dias corridos até o retorno da unidade destinatária. |

### `analitico.mv_fato_manifestacoes`

Fato materializado agregado de manifestações sem dado pessoal.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `manifestacao_id` | `bigint` | Identificador técnico da manifestação. |
| `orgao_id` | `bigint` | Identificador do órgão proprietário. |
| `data_criacao` | `date` | Data do registro em UTC. |
| `ano_criacao` | `integer` | Ano civil do registro. |
| `ano_mes` | `text` | Competência mensal AAAA-MM do registro. |
| `fluxo` | `character varying(15)` | Regime legal aplicável (ouvidoria ou lai). |
| `tipo` | `character varying(25)` | Tipo legal da manifestação. |
| `canal` | `character varying(20)` | Canal de entrada da manifestação. |
| `status` | `character varying(30)` | Estado interno vigente da manifestação. |
| `identificacao` | `character varying(15)` | Modo de identificação escolhido no registro. |
| `perfil_manifestante` | `character varying(20)` | Perfil do manifestante em relação ao órgão. |
| `assunto_id` | `bigint` | Identificador do assunto temático. |
| `rotulo_assunto` | `character varying(150)` | Título do assunto temático. |
| `unidade_atual_id` | `bigint` | Identificador da unidade destinatária do último encaminhamento. |
| `rotulo_unidade_atual` | `character varying` | Designação da unidade atual ou Ouvidoria. |
| `rotulo_bairro` | `character varying` | Designação do bairro agregado da ocorrência. |
| `prazo_final` | `date` | Data limite legal de resposta. |
| `data_resposta` | `date` | Data da resposta conclusiva em UTC, quando respondida. |
| `data_encerramento` | `date` | Data do encerramento definitivo em UTC, quando encerrada. |
| `dias_ate_resposta` | `integer` | Dias corridos entre registro e resposta conclusiva. |
| `no_prazo` | `boolean` | Indica se a demanda foi atendida ou segue dentro do prazo legal. |
| `alerta_prazo` | `character varying(15)` | Último nível de semáforo do prazo. |
| `prorrogada` | `boolean` | Indica se houve prorrogação única do prazo. |
| `eh_denuncia` | `boolean` | Indica se o registro é denúncia para indicadores de integridade. |

### `vw_solicitantes_mascarados`

Visão mascarada de solicitantes que oculta identidade em manifestações sigilosas ou anônimas para setores.

| Coluna | Tipo | Definição |
| --- | --- | --- |
| `manifestacao_id` | `bigint` | Identificador da manifestação associada. |
| `orgao_id` | `bigint` | Identificador do órgão dono da manifestação para respeito ao RLS. |
| `identificacao` | `character varying(15)` | Modo de identificação da manifestação (identificada, sigilosa ou anonima). |
| `nome_exibido` | `character varying` | Nome visível ao setor: oculta o solicitante como manifestante sigiloso quando sigilosa. |
| `tipo_pessoa` | `character varying` | Natureza jurídica visível apenas quando a manifestação é identificada. |

## Funções

| Função | Argumentos | Definição |
| --- | --- | --- |
| `analitico.atualizar_camada_analitica` | `` | Atualiza de forma concorrente todas as views materializadas da camada analítica sem dado pessoal. |
| `manifestacoes_gerar_protocolo` | `p_orgao_id bigint, p_ano smallint` | Gera protocolo único atômico no formato AAAA + 6 dígitos por órgão e ano (RF-POR-01). |
| `manifestacoes_impedir_alteracao_acessos_dp` | `` | Impede qualquer alteração ou exclusão na trilha de revelação sob demanda de dados pessoais (RN-ATE-12). |
| `manifestacoes_impedir_alteracao_tramites` | `` | Impede alteração ou exclusão comum em tramites; libera DELETE apenas em exclusão contratual comprovada (RNF-CON-04, RN-MIG-03). |
| `manifestacoes_proteger_campos_imutaveis` | `` | Impede alterar relato original, protocolo, fluxo ou identificação após o registro da manifestação (RN-CFG-03). |
| `migracao_excluir_dados_orgao` | `p_orgao_id bigint, p_protocolo_id bigint` | Executa exclusão definitiva e comprovada dos dados operacionais do órgão mediante protocolo com exportação confirmada (RN-MIG-03). |
| `nucleo_auditar_alteracao` | `` | Trigger de auditoria que grava usuário, IP, antes e depois de toda alteração de cadastro. |
| `nucleo_impedir_alteracao_auditoria` | `` | Impede qualquer alteração ou exclusão na tabela imutável de auditoria. |
| `nucleo_impedir_edicao_registro_imutavel` | `` | Bloqueia alteração direta de conteúdo original após o registro formal (RN-CFG-03). |
| `nucleo_registrar_tentativa_cruzada` | `p_orgao_id bigint, p_user_id integer, p_entidade text, p_entidade_id text, p_ip inet` | Registra tentativa de acesso cruzado entre órgãos como ACESSO_NEGADO na auditoria. |
