# tramitacao Specification

## Purpose

Define o encaminhamento de uma manifestação a unidades internas, entes externos e pessoas, com reencaminhamento, devolução e retorno, além da comunicação interna e dos vínculos manuais.

## Requirements

### Requirement: RF-TRA-01 Destinos de encaminhamento
A ouvidoria SHALL encaminhar para um ou mais destinos ao mesmo tempo: unidade interna, ente externo ou uma pessoa específica de qualquer um deles.

#### Scenario: Três destinos
- **GIVEN** uma manifestação em análise
- **WHEN** o ouvidor encaminha para Obras, para a servidora Ana e para a companhia de energia
- **THEN** três encaminhamentos abertos aparecem na linha do tempo

### Requirement: RN-TRA-02 Prazo e responsável por encaminhamento
Cada encaminhamento MUST ter prazo próprio, unidade de destino, pessoa responsável (quando indicada) e registro de retorno.

#### Scenario: Prazo próprio
- **GIVEN** um encaminhamento com prazo de 10 dias
- **WHEN** o prazo vence sem resposta
- **THEN** o encaminhamento fica vencido e a ouvidoria é avisada, sem mudar o prazo da manifestação

### Requirement: RN-TRA-03 Acesso do ente externo
A pessoa de um ente externo SHALL responder entrando com login, se cadastrada com acesso, ou por link seguro que MUST expirar no prazo e após o uso. Nos dois casos MUST ver só a versão pseudonimizada e só os encaminhamentos da sua unidade.

#### Scenario: Login externo
- **GIVEN** um técnico da companhia de energia com login
- **WHEN** ele entra no sistema
- **THEN** vê só os encaminhamentos da companhia de energia, sem dados do manifestante sigiloso

#### Scenario: Link expirado
- **GIVEN** um link usado ou vencido
- **WHEN** o ente tenta abrir
- **THEN** o acesso é negado e a ouvidoria pode gerar outro

### Requirement: RF-TRA-04 Mensagens internas
Unidades e pessoas SHALL trocar mensagens dentro da manifestação, com aviso e marcação de lida, MUST NOT visíveis ao cidadão.

#### Scenario: Invisível ao cidadão
- **GIVEN** uma mensagem interna enviada
- **WHEN** o cidadão consulta o protocolo
- **THEN** a mensagem não aparece

### Requirement: RF-TRA-05 Vínculo manual
O ouvidor SHALL vincular manifestações entre si com um tipo de vínculo.

#### Scenario: Vínculo
- **GIVEN** duas manifestações relacionadas
- **WHEN** o ouvidor as vincula como "mesmo fato"
- **THEN** o vínculo aparece nas duas

### Requirement: RF-TRA-06 Reencaminhamento
A unidade que recebe SHALL reencaminhar para outra unidade ou pessoa, quando a ouvidoria permitir; o novo encaminhamento MUST apontar para o anterior, formando a cadeia de ida e volta.

#### Scenario: Cadeia
- **GIVEN** um encaminhamento da ouvidoria para a Secretaria de Obras
- **WHEN** Obras reencaminha para a companhia de energia
- **THEN** a linha do tempo mostra ouvidoria → Obras → companhia de energia, cada passo com prazo e responsável

### Requirement: RN-TRA-07 Retorno pela cadeia
A resposta de um encaminhamento MUST voltar a quem encaminhou; só a ouvidoria responde ao cidadão.

#### Scenario: Volta
- **GIVEN** a companhia de energia responde o reencaminhamento
- **WHEN** a resposta é enviada
- **THEN** ela chega a Obras, que complementa e devolve à ouvidoria

#### Scenario: Devolução
- **GIVEN** um encaminhamento para a unidade errada
- **WHEN** a unidade devolve com justificativa
- **THEN** ele volta a quem encaminhou, que redistribui

### Requirement: RF-TRA-08 Situação de cada encaminhamento
Cada encaminhamento SHALL ter situação própria: pendente, em tratamento, respondido, devolvido, reencaminhado ou vencido.

#### Scenario: Fila da unidade
- **GIVEN** uma unidade com encaminhamentos em várias situações
- **WHEN** o respondente filtra "pendente"
- **THEN** vê só os que ainda não começou a tratar

### Requirement: RN-TRA-09 Despacho obrigatório
Todo encaminhamento, reencaminhamento e devolução MUST ter despacho escrito.

#### Scenario: Sem despacho
- **GIVEN** um ouvidor encaminhando
- **WHEN** ele tenta gravar sem despacho
- **THEN** o sistema recusa

### Requirement: RF-TRA-10 Parecer estruturado
A unidade SHALL concluir o seu encaminhamento com parecer: um resultado (resolvido, precisa de outra unidade, fora da atribuição, aguardando terceiro) e o texto.

#### Scenario: Fora da atribuição
- **GIVEN** um encaminhamento recebido por engano
- **WHEN** a unidade registra parecer "fora da atribuição"
- **THEN** o encaminhamento volta para a triagem com o resultado registrado
