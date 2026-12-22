# reiteracao Specification

## Purpose

Registra quando o cidadão volta a cobrar a mesma demanda e escala as demandas reiteradas.

## Requirements

### Requirement: RF-REI-01 Reiteração pelo cidadão
O cidadão SHALL reiterar uma manifestação aberta pelo portal ou pelo WhatsApp, e o sistema MUST contar as reiterações.

#### Scenario: Um clique
- **GIVEN** uma manifestação pendente
- **WHEN** o cidadão clica em reiterar na consulta do protocolo
- **THEN** o contador sobe e a ouvidoria é avisada

### Requirement: RN-REI-02 Escalonamento por reiteração
A partir da quantidade de reiterações configurada (padrão 2), a manifestação MUST ser escalada para a chefia da ouvidoria.

#### Scenario: Segunda reiteração
- **GIVEN** uma manifestação com uma reiteração
- **WHEN** o cidadão reitera de novo
- **THEN** a chefia da ouvidoria recebe a manifestação com destaque
