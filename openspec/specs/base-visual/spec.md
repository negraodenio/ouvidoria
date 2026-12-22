# base-visual Specification

## Purpose

Garante que todas as telas usem o mesmo kit de componentes acessíveis, reduzindo erro e retrabalho.

## Requirements

### Requirement: RNF-VIS-01 Telas só com componentes do kit
Toda tela nova MUST ser composta pelos componentes do kit em `templates/componentes/`; o catálogo `/componentes` MUST mostrar cada componente.

#### Scenario: Catálogo acessível
- **GIVEN** o catálogo publicado
- **WHEN** o axe roda no CI sobre `/componentes`
- **THEN** não há violações
