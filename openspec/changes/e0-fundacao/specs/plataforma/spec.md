## Purpose

Garante que a aplicação está publicada, observável e portável entre provedores, com verificação automática a cada mudança.

## ADDED Requirements

### Requirement: RF-PLA-01 Verificação de saúde
O sistema SHALL expor `/health` respondendo com a versão publicada e o estado da conexão com o banco.

#### Scenario: Banco disponível
- **GIVEN** a aplicação publicada e o banco acessível
- **WHEN** alguém acessa `/health`
- **THEN** a resposta é 200 com a versão e o banco com status `ok`

#### Scenario: Banco indisponível
- **GIVEN** o banco fora do ar
- **WHEN** alguém acessa `/health`
- **THEN** a resposta é 503 com status `erro`, sem expor credenciais nem endereço do banco

### Requirement: RF-PLA-02 Integração contínua obrigatória
Toda mudança na `main` MUST passar por lint, testes contra Postgres, checagem de migrações pendentes, checagem de produção, auditoria de dependências e busca de segredos antes de ser publicada.

#### Scenario: Teste quebrado bloqueia deploy
- **GIVEN** um PR com um teste falhando
- **WHEN** o CI roda
- **THEN** o PR não pode ser mesclado e nada é publicado

#### Scenario: Segredo no código
- **GIVEN** um commit contendo uma chave de API
- **WHEN** o CI roda
- **THEN** a busca de segredos falha e aponta o arquivo

### Requirement: RNF-PLA-03 Portabilidade de provedor
A aplicação web e o serviço de IA SHALL ser empacotados em contêiner, de modo que trocar de provedor de hospedagem exija só mudança de deploy, sem mudança de código.

#### Scenario: Troca de provedor
- **GIVEN** a imagem do web construída pelo CI
- **WHEN** ela roda num provedor com região em São Paulo usando só variáveis de ambiente
- **THEN** a aplicação sobe e `/health` responde OK

### Requirement: RNF-PLA-04 Dados armazenados no Brasil
Banco de dados e anexos MUST ficar em região no Brasil; a camada de aplicação MUST NOT gravar dados de manifestações em disco local.

#### Scenario: Upload de anexo
- **GIVEN** um cidadão envia um anexo
- **WHEN** o arquivo é salvo
- **THEN** ele fica no armazenamento da região São Paulo e não no disco do servidor web
