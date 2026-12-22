# denuncias Specification

## Purpose

Define a apuração de denúncias por comissão, com sigilo e pseudonimização.

## Requirements

### Requirement: RN-DEN-01 Acesso restrito à comissão
Só membros da comissão atribuída e a ouvidoria MUST acessar a apuração.

#### Scenario: Fora da comissão
- **GIVEN** um gestor que não é da comissão
- **WHEN** ele tenta abrir a apuração
- **THEN** o acesso é negado e registrado

### Requirement: RN-DEN-02 Pseudonimização
A ouvidoria SHALL gerar versão pseudonimizada do texto e ocultar anexos; o original MUST ficar visível só para ela.

#### Scenario: Área vê só a versão editada
- **GIVEN** uma denúncia pseudonimizada
- **WHEN** a área ou o ente abre
- **THEN** vê só a versão editada

### Requirement: RF-DEN-03 Parecer e decisão
A comissão SHALL registrar parecer, anexos e decisão final parametrizável, e devolver para esclarecimentos.

#### Scenario: Decisão
- **GIVEN** uma apuração concluída
- **WHEN** a comissão registra "procedente"
- **THEN** a decisão entra nos indicadores de integridade

### Requirement: RF-DEN-04 Canal de assédio pronto
O órgão SHALL ativar o modelo de canal de denúncias de assédio e discriminação (categorias, formulário, fluxo e textos de proteção).

#### Scenario: Ativação
- **GIVEN** um conselho profissional sem ouvidoria completa
- **WHEN** o admin ativa o modelo
- **THEN** o canal fica publicado com as categorias e o fluxo da comissão

### Requirement: RF-REL-05 Indicadores de integridade
O painel SHALL mostrar denúncias por categoria, procedentes, improcedentes, em apuração e tempo médio de apuração.

#### Scenario: Integridade
- **GIVEN** denúncias em vários estados
- **WHEN** o gestor abre o painel de integridade
- **THEN** os números batem com a consulta de referência
