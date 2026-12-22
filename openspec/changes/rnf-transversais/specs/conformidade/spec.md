## Purpose

Reúne LGPD, acessibilidade, auditoria, desempenho, disponibilidade e backup, válidos para todo o sistema.

## ADDED Requirements

### Requirement: RNF-CON-01 Dado pessoal protegido
CPF MUST ser gravado cifrado e o órgão SHALL exportar os dados de um titular a pedido.

#### Scenario: Pedido do titular
- **GIVEN** um cidadão com 3 manifestações
- **WHEN** o ouvidor exporta os dados dele
- **THEN** o arquivo traz as 3 e nada de outros titulares

### Requirement: RNF-CON-02 Retenção e anonimização
Após o prazo de retenção configurado, dados pessoais MUST ser anonimizados, mantendo a estatística.

#### Scenario: Fim da retenção
- **GIVEN** uma manifestação além do prazo de retenção
- **WHEN** a rotina roda
- **THEN** nome e contato somem e os indicadores continuam iguais

### Requirement: RNF-CON-03 Acessibilidade WCAG 2.1 AA
Todas as telas MUST atender WCAG 2.1 AA (eMAG), com VLibras, alto contraste e aumento de fonte; o axe no CI MUST ficar sem violações.

#### Scenario: CI
- **GIVEN** uma tela nova com campo sem rótulo
- **WHEN** o CI roda o axe
- **THEN** o build falha

### Requirement: RNF-CON-04 Trilha de auditoria imutável
Trâmites e auditoria MUST NOT ser alterados nem apagados por nenhum perfil.

#### Scenario: Apagar trâmite
- **GIVEN** um admin do órgão
- **WHEN** tenta excluir um trâmite
- **THEN** o sistema recusa

### Requirement: RNF-CON-05 Desempenho
Fila e detalhe MUST abrir em menos de 2 s (p95) com 100 mil manifestações no órgão.

#### Scenario: Carga
- **GIVEN** um órgão com 100 mil manifestações
- **WHEN** o teste de carga abre a fila
- **THEN** o p95 fica abaixo de 2 s

### Requirement: RNF-CON-06 Disponibilidade
O serviço MUST ter disponibilidade ≥ 99% ao mês, medida por monitor externo a cada minuto, com página de status.

#### Scenario: Queda
- **GIVEN** o portal fora do ar
- **WHEN** o monitor detecta
- **THEN** a página de status mostra o incidente e a equipe é avisada

### Requirement: RNF-CON-07 Backup restaurável
Backup MUST ser diário, e uma restauração de teste MUST ser feita e registrada ao menos uma vez por mês.

#### Scenario: Restauração
- **GIVEN** o backup da véspera
- **WHEN** a restauração de teste roda
- **THEN** o banco restaurado passa nos testes de integridade

### Requirement: RF-MIG-02 Exportação completa do órgão
O admin SHALL exportar todo o órgão (JSON, CSV e anexos) ao fim do contrato.

#### Scenario: Fim de contrato
- **GIVEN** um órgão com anexos
- **WHEN** o admin pede a exportação
- **THEN** recebe um pacote com todos os registros e anexos

### Requirement: RN-MIG-03 Exclusão comprovada
Após a entrega ao sucessor, os dados do órgão MUST ser excluídos, com termo de exclusão gerado.

#### Scenario: Exclusão
- **GIVEN** a exportação confirmada pelo órgão
- **WHEN** a exclusão é executada
- **THEN** nenhum dado do órgão resta e o termo é emitido
