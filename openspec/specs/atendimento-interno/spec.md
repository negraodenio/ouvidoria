# atendimento-interno Specification

## Purpose

Define a fila, a triagem, as ações e as respostas da ouvidoria e dos setores sobre uma manifestação.

## Requirements

### Requirement: RN-ATE-01 Transições controladas
Toda mudança de estado MUST passar pela mesma regra de transição, qualquer que seja o canal (painel, WhatsApp, IA), e gerar trâmite na mesma operação.

#### Scenario: Transição inválida
- **GIVEN** uma manifestação arquivada
- **WHEN** alguém tenta respondê-la sem reabrir
- **THEN** a ação é recusada e nada muda

### Requirement: RF-ATE-02 Fila com filtros
A fila SHALL filtrar por status, setor, tipo, assunto, prazo, canal e texto, com paginação.

#### Scenario: Filtro combinado
- **GIVEN** 300 manifestações no seed
- **WHEN** o ouvidor filtra assunto Saúde e prazo vencido
- **THEN** só as que atendem aos dois filtros aparecem

### Requirement: RF-ATE-03 Triagem com justificativa
A ouvidoria SHALL reclassificar, juntar duplicadas e arquivar fora de escopo, sempre com justificativa visível ao cidadão.

#### Scenario: Duplicada
- **GIVEN** duas manifestações sobre o mesmo buraco
- **WHEN** o ouvidor junta a segunda à primeira
- **THEN** a segunda aponta para a primeira e o cidadão vê o motivo

### Requirement: RN-ATE-04 Consolidação da resposta
Com vários setores envolvidos, a resposta conclusiva MUST ser emitida pela ouvidoria após consolidar os retornos.

#### Scenario: Dois setores
- **GIVEN** uma manifestação encaminhada a dois setores
- **WHEN** só um respondeu
- **THEN** a ouvidoria ainda não pode concluir sem justificar a falta do outro

### Requirement: RN-ATE-05 Resposta intermediária
Resposta intermediária SHALL informar providências sem encerrar a manifestação e MUST NOT parar a contagem de prazo.

#### Scenario: Intermediária
- **GIVEN** uma manifestação no dia 10 de 30
- **WHEN** o ouvidor envia resposta intermediária
- **THEN** o cidadão é informado e o prazo segue correndo

### Requirement: RN-ATE-06 Dados pessoais mascarados para o setor
O respondente MUST NOT ver CPF, e-mail ou telefone do manifestante; em manifestação sigilosa também MUST NOT ver o nome.

#### Scenario: Sigilosa no setor
- **GIVEN** uma manifestação sigilosa no setor de Obras
- **WHEN** o respondente abre o detalhe
- **THEN** vê "manifestante sigiloso" e nenhum dado de contato

### Requirement: RF-ATE-07 Atendimento presencial e telefônico
O servidor SHALL registrar manifestação recebida presencialmente ou por telefone, com o canal correspondente.

#### Scenario: Balcão
- **GIVEN** um cidadão no balcão
- **WHEN** o servidor registra por ele
- **THEN** a manifestação fica com canal presencial e o cidadão recebe o protocolo

### Requirement: RF-ATE-08 Modelos de resposta
O órgão SHALL manter modelos de resposta com variáveis (nome, protocolo, prazo) preenchidas automaticamente.

#### Scenario: Modelo aplicado
- **GIVEN** um modelo com {protocolo}
- **WHEN** o ouvidor o usa
- **THEN** o texto sai com o protocolo real

### Requirement: RN-ATE-09 Reabertura
O ouvidor SHALL reabrir uma manifestação encerrada em até 30 dias (configurável), com justificativa.

#### Scenario: Fora do limite
- **GIVEN** uma manifestação encerrada há 40 dias
- **WHEN** o ouvidor tenta reabrir
- **THEN** o sistema recusa e sugere novo registro vinculado

### Requirement: RN-ATE-10 Situações da manifestação
Toda manifestação MUST estar numa de cinco situações: Aberta, Em andamento, Pendente (aguardando unidade, ente ou cidadão), Respondida e Encerrada. O atraso MUST ser mostrado como semáforo de prazo, nunca como situação. Os nomes SHALL ser configuráveis por órgão.

#### Scenario: Aguardando ente
- **GIVEN** uma manifestação encaminhada à companhia de energia
- **WHEN** o ouvidor filtra a fila por Pendente
- **THEN** ela aparece com o destino e o prazo do encaminhamento

#### Scenario: Atrasada
- **GIVEN** uma manifestação Pendente com prazo vencido
- **WHEN** a fila é exibida
- **THEN** ela continua Pendente e o semáforo fica vermelho

### Requirement: RF-ATE-11 Registro de ciência
O sistema MUST registrar quando o responsável abre a manifestação pela primeira vez e SHALL destacar as ainda não vistas.

#### Scenario: Não vista
- **GIVEN** uma manifestação encaminhada à Ana
- **WHEN** Ana abre a fila
- **THEN** ela aparece destacada até Ana abrir; depois, a data da ciência fica registrada

### Requirement: RF-ATE-13 Encaminhamento automático por assunto
Cada assunto SHALL poder ter unidade padrão e prazo; o órgão SHALL escolher entre sugerir o encaminhamento (o ouvidor confirma) ou encaminhar direto. O encaminhamento automático MUST passar pelas mesmas validações do manual e aparecer como automático na linha do tempo.

#### Scenario: Modo sugerir
- **GIVEN** o assunto Iluminação com unidade padrão Obras e o órgão no modo sugerir
- **WHEN** uma manifestação de Iluminação chega à triagem
- **THEN** o ouvidor vê Obras pré-selecionada e confirma com um clique

#### Scenario: Modo direto
- **GIVEN** o mesmo assunto com o órgão no modo direto
- **WHEN** uma manifestação de Iluminação é registrada
- **THEN** o encaminhamento a Obras é criado na hora, marcado como automático

### Requirement: RN-ATE-12 Dado pessoal revelado sob demanda
Nome e contato do solicitante MUST ficar ocultos por padrão para quem tem permissão; revelar MUST exigir motivo e gerar registro de acesso.

#### Scenario: Revelar
- **GIVEN** um ouvidor com permissão
- **WHEN** ele clica em mostrar os dados e informa o motivo
- **THEN** os dados aparecem e o acesso fica registrado com usuário, data e motivo
