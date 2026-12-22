# notificacoes Specification

## Purpose

Define os avisos ao cidadão e aos servidores e a pesquisa de satisfação após a resposta.

## Requirements

### Requirement: RF-NOT-01 Aviso por evento
Cada evento visível ao cidadão (registro, andamento, pedido de complementação, resposta, recurso) MUST gerar e-mail com o modelo do órgão.

#### Scenario: Resposta
- **GIVEN** um cidadão com e-mail
- **WHEN** a ouvidoria envia a resposta conclusiva
- **THEN** ele recebe o e-mail com o link do protocolo

### Requirement: RNF-NOT-02 Envio com retentativa
Falha de envio MUST ser registrada e retentada até 3 vezes.

#### Scenario: Provedor fora
- **GIVEN** o provedor de e-mail indisponível
- **WHEN** um aviso é enviado
- **THEN** o sistema tenta mais 3 vezes e registra cada falha

### Requirement: RF-NOT-04 Pesquisa de satisfação
Após a resposta conclusiva, o cidadão SHALL receber link único para avaliar (nota 1 a 5, foi resolvido, comentário), respondível uma só vez.

#### Scenario: Segunda resposta
- **GIVEN** uma pesquisa já respondida
- **WHEN** o cidadão abre o link de novo
- **THEN** vê a avaliação já registrada, sem poder repetir
