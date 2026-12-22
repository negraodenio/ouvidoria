# relatorios Specification

## Purpose

Define indicadores, painéis, exportações e o relatório anual da ouvidoria.

## Requirements

### Requirement: RF-REL-01 Indicadores corretos
O painel SHALL mostrar volume por tipo, assunto, setor, canal e bairro, tempo médio, % no prazo, satisfação e resolutividade, e os números MUST bater com a consulta de referência.

#### Scenario: Conferência
- **GIVEN** o seed de Vila Esperança
- **WHEN** o painel é gerado para o semestre
- **THEN** cada número bate com a consulta SQL de referência

### Requirement: RF-REL-02 Exportação
Relatórios SHALL exportar em CSV, XLSX, PDF e DOCX.

#### Scenario: Exportar
- **GIVEN** um relatório filtrado
- **WHEN** o gestor exporta em XLSX
- **THEN** o arquivo traz os mesmos números da tela

### Requirement: RN-REL-03 Dados abertos sem dado pessoal
A exportação de dados abertos MUST NOT conter nenhum dado pessoal nem texto livre não revisado.

#### Scenario: Dados abertos
- **GIVEN** manifestações com nomes no relato
- **WHEN** o gestor gera dados abertos
- **THEN** o arquivo não traz relato nem dado pessoal

### Requirement: RF-REL-04 Relatório anual
O sistema SHALL gerar em um clique o relatório anual de gestão no formato da Lei 13.460, art. 15.

#### Scenario: Um clique
- **GIVEN** um ano de dados
- **WHEN** o gestor pede o relatório anual
- **THEN** o PDF sai com todas as seções da lei

### Requirement: RNF-REL-06 Relatórios só pela camada analítica
Painel, relatórios e exportações MUST ler apenas a camada analítica (schema `analitico`), que MUST NOT conter dado pessoal; o papel de banco usado nela MUST ser só de leitura e ter tempo máximo por consulta.

#### Scenario: Consulta pesada
- **GIVEN** uma consulta do painel acima do tempo máximo
- **WHEN** ela roda
- **THEN** o banco a interrompe e o atendimento transacional segue normal

#### Scenario: Sem dado pessoal
- **GIVEN** a camada analítica publicada
- **WHEN** alguém lista as colunas de todas as views
- **THEN** nenhuma contém nome, CPF, e-mail, telefone ou relato
