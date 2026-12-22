# prazos Specification

## Purpose

Calcula e acompanha os prazos legais de ouvidoria, setor e LAI, com alertas e semáforo.

## Requirements

### Requirement: RN-PRZ-01 Prazos padrão legais
Os padrões MUST ser: ouvidoria 30 dias + 30 (Lei 13.460, art. 16); setor 20 + 20; LAI 20 + 10 (Lei 12.527, art. 11); complementação 20 dias. Todos configuráveis por órgão.

#### Scenario: Reclamação nova
- **GIVEN** uma reclamação registrada em 01/03 com dias corridos
- **WHEN** o prazo é calculado
- **THEN** o vencimento é 31/03

### Requirement: RN-PRZ-02 Cálculo do prazo final
O prazo final MUST ser registro + prazo do fluxo + dias prorrogados + dias suspensos, recalculado a cada prorrogação, suspensão ou retomada.

#### Scenario: Suspensão
- **GIVEN** uma manifestação suspensa 5 dias por complementação
- **WHEN** o cidadão complementa
- **THEN** o prazo final avança 5 dias

### Requirement: RN-PRZ-03 Dias úteis e feriados
Com dias úteis ligados, a contagem MUST pular fins de semana e feriados do órgão; prazo que vence em dia sem expediente MUST passar para o próximo dia útil.

#### Scenario: Vence no feriado
- **GIVEN** um prazo em dias corridos que cai num feriado municipal
- **WHEN** o prazo é calculado
- **THEN** o vencimento passa para o próximo dia útil

### Requirement: RN-PRZ-04 Prorrogação única
A prorrogação MUST ser feita só pelo ouvidor, uma única vez por manifestação, com justificativa visível ao cidadão.

#### Scenario: Segunda prorrogação
- **GIVEN** uma manifestação já prorrogada
- **WHEN** o ouvidor tenta prorrogar de novo
- **THEN** a ação é recusada

### Requirement: RN-PRZ-05 Arquivamento por falta de complemento
Se o cidadão não complementar em 20 dias, a manifestação MUST ser arquivada automaticamente com justificativa padrão.

#### Scenario: Sem complemento
- **GIVEN** um pedido de complementação de 20 dias
- **WHEN** o prazo vence sem resposta
- **THEN** a manifestação é arquivada e o cidadão vê o motivo

### Requirement: RF-PRZ-06 Alertas e semáforo
Um processo diário SHALL marcar e avisar setor e ouvidor 5 dias antes (amarelo), 1 dia antes (laranja) e no vencimento (vermelho).

#### Scenario: Um dia antes
- **GIVEN** uma tramitação que vence amanhã
- **WHEN** o processo diário roda
- **THEN** ela fica laranja na fila e setor e ouvidor são avisados
