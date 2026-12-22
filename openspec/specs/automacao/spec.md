# automacao Specification

## Purpose

Permite ao órgão cadastrar regras do tipo quando-se-então que executam ações do fluxo automaticamente, sem violar regras legais.

## Requirements

### Requirement: RF-AUT-01 Regras quando-se-então
O admin do órgão SHALL cadastrar regras com um gatilho (registro, reiteração, marco de prazo, parecer, conclusão), condições (tipo, assunto, canal, identificação, resultado do parecer) e uma ação (encaminhar, avisar, escalar, enviar à comissão, encerrar sem retorno).

#### Scenario: Poda de árvore
- **GIVEN** uma regra "registro + assunto Poda de árvore → encaminhar a Parques e Jardins, 10 dias"
- **WHEN** um cidadão registra pedido de poda
- **THEN** o encaminhamento é criado sozinho com prazo de 10 dias

### Requirement: RN-AUT-02 Regra não fura a lei
Uma regra MUST NOT alterar prazo legal, responder ao cidadão nem expor dado de manifestação sigilosa; a ação automática MUST passar pelas mesmas validações da ação manual.

#### Scenario: Resposta automática
- **GIVEN** um admin tentando criar regra que responde ao cidadão
- **WHEN** ele salva a regra
- **THEN** o sistema recusa a ação

### Requirement: RF-AUT-03 Ação automática rastreável
Toda ação executada por regra MUST aparecer na linha do tempo como automática, com o nome da regra.

#### Scenario: Linha do tempo
- **GIVEN** um encaminhamento feito por regra
- **WHEN** o ouvidor abre a manifestação
- **THEN** vê "automático (regra Poda de árvore)"
