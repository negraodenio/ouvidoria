# unidades-pessoas Specification

## Purpose

Cadastra as unidades internas e os entes externos que recebem demandas, e as pessoas que atuam em cada um.

## Requirements

### Requirement: RF-UNI-01 Unidades internas e externas
O órgão SHALL cadastrar unidades em árvore, marcando cada uma como interna (secretaria, setor) ou externa (concessionária, outro órgão, conselho).

#### Scenario: Ente externo
- **GIVEN** o admin do órgão
- **WHEN** ele cadastra a companhia de energia como unidade externa
- **THEN** ela passa a aparecer como destino de encaminhamento

### Requirement: RF-UNI-02 Pessoas vinculadas às unidades
Cada unidade SHALL ter pessoas vinculadas, com papel e período; uma pessoa MAY estar em mais de uma unidade.

#### Scenario: Equipe do ente
- **GIVEN** a companhia de energia cadastrada
- **WHEN** o admin vincula três técnicos a ela
- **THEN** o ouvidor pode encaminhar para a companhia ou para um dos técnicos

### Requirement: RN-UNI-03 Desligamento sem perda de histórico
Uma pessoa desligada MUST perder o acesso e deixar de receber encaminhamentos, mas o histórico do que fez MUST continuar visível.

#### Scenario: Técnico desligado
- **GIVEN** um técnico com encaminhamentos respondidos
- **WHEN** o vínculo dele é encerrado
- **THEN** ele não entra mais e o nome dele continua na linha do tempo
