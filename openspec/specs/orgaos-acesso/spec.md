# orgaos-acesso Specification

## Purpose

Define como órgãos, usuários e papéis são isolados, autenticados e auditados.

## Requirements

### Requirement: RN-ACE-01 Isolamento entre órgãos
Um usuário MUST NOT ler nem gravar dados de outro órgão, em nenhuma tabela, mesmo que a aplicação tenha um defeito de filtro.

#### Scenario: Leitura cruzada
- **GIVEN** um ouvidor do órgão A autenticado
- **WHEN** ele consulta qualquer registro do órgão B, pela tela ou direto no banco com a sessão do órgão A
- **THEN** nenhum registro do órgão B é retornado

#### Scenario: Gravação cruzada
- **GIVEN** um ouvidor do órgão A autenticado
- **WHEN** ele tenta alterar um setor do órgão B
- **THEN** a operação é recusada e registrada em auditoria

### Requirement: RN-ACE-02 Papéis do órgão
O sistema SHALL oferecer os papéis cidadão, ouvidor, respondente, autoridade de recurso, gestor e admin do órgão, e cada ação MUST ser autorizada pelo papel do usuário naquele órgão.

#### Scenario: Respondente tenta prorrogar
- **GIVEN** um respondente com uma manifestação na fila
- **WHEN** ele tenta prorrogar o prazo
- **THEN** a ação é recusada; ele só pode pedir prorrogação ao ouvidor

### Requirement: RN-ACE-03 Auditoria de cadastros
Toda inclusão, alteração ou exclusão de cadastro MUST gerar registro de auditoria com usuário, data, IP, valor anterior e valor novo.

#### Scenario: Alteração de prazo
- **GIVEN** um admin do órgão
- **WHEN** ele muda o prazo padrão da LAI
- **THEN** a auditoria mostra quem, quando, de onde e os valores antes e depois

### Requirement: RF-ACE-04 Login em dois fatores
O login MUST exigir segundo fator por aplicativo autenticador (TOTP) para admin e ouvidor, opcional para os demais, com códigos de recuperação.

#### Scenario: Ouvidor sem segundo fator
- **GIVEN** um ouvidor com senha correta e sem TOTP configurado
- **WHEN** ele entra pela primeira vez
- **THEN** o sistema obriga a configurar o TOTP antes de abrir o painel

#### Scenario: Código de recuperação
- **GIVEN** um admin que perdeu o celular
- **WHEN** ele usa um código de recuperação válido
- **THEN** ele entra e o código usado deixa de valer

### Requirement: RF-ACE-05 Bloqueio por tentativas
Após 5 tentativas de login erradas seguidas, a conta MUST ficar bloqueada por 15 minutos.

#### Scenario: Sexta tentativa
- **GIVEN** 5 tentativas erradas em sequência
- **WHEN** o usuário tenta de novo com a senha certa
- **THEN** o acesso é negado até passarem 15 minutos

### Requirement: RF-ACE-06 Sessão expira por inatividade
A sessão do painel MUST expirar após o tempo de inatividade configurado pelo órgão (padrão 30 minutos).

#### Scenario: Inatividade
- **GIVEN** um usuário parado além do tempo configurado
- **WHEN** ele executa qualquer ação
- **THEN** ele é levado ao login e a ação não é executada

### Requirement: RF-ACE-07 Redefinição de senha
O usuário SHALL redefinir a própria senha por link enviado ao e-mail validado, válido uma vez e por no máximo 1 hora.

#### Scenario: Link reutilizado
- **GIVEN** um link de redefinição já usado
- **WHEN** alguém abre o link de novo
- **THEN** o sistema recusa e pede um novo link
