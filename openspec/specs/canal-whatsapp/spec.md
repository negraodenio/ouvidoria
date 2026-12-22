# canal-whatsapp Specification

## Purpose

Define o registro e o acompanhamento de manifestações pelo WhatsApp oficial do órgão.

## Requirements

### Requirement: RNF-WPP-01 Webhook autenticado
Mensagens recebidas MUST ter assinatura válida do provedor; sem assinatura válida, MUST ser descartadas.

#### Scenario: Assinatura falsa
- **GIVEN** uma requisição sem assinatura válida
- **WHEN** ela chega ao webhook
- **THEN** é recusada e registrada

### Requirement: RF-WPP-02 Registro pela conversa
O cidadão SHALL registrar manifestação por atendimento guiado e receber o protocolo na conversa.

#### Scenario: Fluxo completo
- **GIVEN** um cidadão no WhatsApp do órgão
- **WHEN** ele conclui o fluxo de nova manifestação
- **THEN** recebe o protocolo e ela aparece na fila com canal WhatsApp

### Requirement: RF-WPP-03 Atendimento humano
O cidadão SHALL pedir atendente; a conversa MUST cair numa fila humana no painel.

#### Scenario: Falar com atendente
- **GIVEN** um cidadão no menu
- **WHEN** ele escolhe falar com atendente
- **THEN** a conversa aparece na fila de atendimento

### Requirement: RN-WPP-04 Modo só receptivo
Com avisos desligados pelo órgão, o sistema MUST NOT enviar mensagens de andamento pelo WhatsApp.

#### Scenario: Avisos desligados
- **GIVEN** um órgão no modo só receptivo
- **WHEN** uma manifestação muda de status
- **THEN** nenhuma mensagem sai pelo WhatsApp

### Requirement: RF-WPP-05 Controle de custo
O sistema SHALL contar conversas por órgão e mês.

#### Scenario: Contagem
- **GIVEN** conversas iniciadas no mês
- **WHEN** o admin consulta
- **THEN** vê o total por tipo de conversa

### Requirement: RF-NOT-03 SMS opcional
O órgão SHALL ligar avisos por SMS, com o custo de cada mensagem registrado.

#### Scenario: SMS ligado
- **GIVEN** um órgão com SMS ativo
- **WHEN** uma manifestação muda de status
- **THEN** o cidadão recebe SMS e o custo fica registrado

### Requirement: RF-IA-05 Dúvidas frequentes com transbordo
No WhatsApp, a IA SHALL responder dúvidas a partir da Carta de Serviços e MUST transferir para humano quando não souber.

#### Scenario: Fora da carta
- **GIVEN** uma pergunta sem resposta na carta
- **WHEN** o cidadão pergunta
- **THEN** a conversa vai para a fila humana
