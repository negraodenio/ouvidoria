# Design — E9: Preparação para a prova de conceito, migração e encerramento

## Context

Com as entregas E0 a E6 concluídas e arquivadas, o MVP já dispõe de núcleo multi-órgão com RLS e TOTP, portal público acessível, tramitação ampla, motor de prazos e recursos LAI, fila de notificações com pesquisa única e camada analítica isolada com relatórios e exportações. Para fechar a etapa do MVP de 5 semanas conforme [proposal.md](proposal.md), [specs/migracao-dados/spec.md](specs/migracao-dados/spec.md), [docs/SPEC.md](../../../docs/SPEC.md) (Entregas › E9) e [docs/aceite/poc-urbam.md](../../../docs/aceite/poc-urbam.md), restam os fluxos de transição contratual/migração (`RF-MIG-01`, `RF-MIG-02`, `RN-MIG-03`), conformidade LGPD (`RNF-CON-01`, `RNF-CON-02`), o seed completo da **Prefeitura de Vila Esperança** (12 setores, 40 assuntos, 300 manifestações distribuídas em 6 meses de histórico em todos os estados) e o ensaio completo da demonstração.

## Goals / Non-Goals

**Goals:**
- Permitir que o administrador do órgão importe manifestações de sistemas anteriores via CSV (`RF-MIG-01`), gravando os registros válidos com data original e gerando relatório detalhado (em banco, tela e CSV) de todas as linhas recusadas com seu motivo.
- Entregar o ciclo de devolução e encerramento contratual: exportação completa estruturada confirmada (`RF-MIG-02`) seguida de exclusão comprovada dos dados do órgão com emissão de **Termo de Exclusão Comprovada** em PDF (`RN-MIG-03`).
- Atender aos requisitos transversais de LGPD ligados ao ciclo de vida dos dados: exportação dos dados pessoais de um titular sob demanda (`RNF-CON-01`) e rotina de retenção/anonimização configurável por órgão preservando as estatísticas analíticas (`RNF-CON-02`).
- Disponibilizar o seed idempotente `seed_vila_esperanca` (12 setores, 40 assuntos, 300 manifestações em 6 meses em todos os estados), roteiro de demo de 60 minutos, checklist de conformidade e atualização auditada de [docs/aceite/poc-urbam.md](../../../docs/aceite/poc-urbam.md), acompanhados de ensaio automatizado E2E e validação de desempenho de fila/detalhe (`RNF-CON-05`).

**Non-Goals:**
- Execução ou atendimento de edital real em produção nesta entrega (apenas ensaio técnico em ambiente local/teste).
- Funcionalidades pós-MVP previstas para E7 (WhatsApp), E8 (IA), E10 (Comissão/BPMN) e E11 (Automação em lote).

## Decisions

### 1. App dedicado `web/migracao` e tabelas normalizadas em 3FN

- **Alternativa escolhida:** criar o app Django `web/migracao` com 3 tabelas 3FN (sem `JSONField`), todas com `orgao` FK, `OrgaoManager`, `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, triggers de auditoria e 100% de `db_comment`:
  - `LoteImportacao` (`db_table = "lotes_importacao"`): `id`, `orgao`, `criado_por` (`Pessoa`), `arquivo_nome`, `total_linhas`, `importadas`, `recusadas`, `criado_em`.
  - `LinhaImportacaoRecusada` (`db_table = "linhas_importacao_recusadas"`): `id`, `orgao`, `lote` (`LoteImportacao`), `numero_linha`, `conteudo_resumido`, `motivo`.
  - `ProtocoloDevolucaoExclusao` (`db_table = "protocolos_devolucao_exclusao"`): `id`, `orgao`, `executado_por` (`Pessoa`), `exportacao_sha256`, `exportacao_confirmada_em`, `exclusao_executada_em`, `total_manifestacoes_excluidas`, `total_solicitantes_excluidos`, `termo_texto`.
- Em `OrgaoConfiguracao` (`nucleo/migrations/0006_configuracao_e9_retencao.py`): adicionar `retencao_dados_meses` (`PositiveSmallIntegerField`, default `60`) para governar a rotina de retenção LGPD (`RNF-CON-02`).

### 2. Preservação de data histórica na criação sem enfraquecer a imutabilidade (`UPDATE`)

- `Manifestacao.criado_em` usa atualmente `auto_now_add=True`, o que impede informar datas anteriores durante um `INSERT` de migração ou do histórico de 6 meses de Vila Esperança.
- **Solução escolhida:** alterar `Manifestacao.criado_em` para `default=timezone.now` (`manifestacoes/migrations/0007_criado_em_default_now.py`). O comportamento padrão de novos registros continua idêntico (`timezone.now()`), o trigger de banco `manifestacoes_proteger_campos_imutaveis()` continua bloqueando 100% qualquer `UPDATE` em `criado_em`, e a importação CSV + seed de 6 meses conseguem gravar `criado_em` histórico com integridade referencial.

### 3. Importação em lote CSV (`RF-MIG-01`)

- **`web/migracao/servicos_importacao.py`:**
  - `importar_manifestacoes_csv(orgao, pessoa, conteudo_bytes, arquivo_nome)` decodifica UTF-8 (com BOM opcional) ou Latin-1, detecta delimitador `;` ou `,`, exige cabeçalho mínimo (`data`, `tipo`, `assunto`, `descricao`, opcionais `protocolo_origem`, `fluxo`, `canal`, `status`, `nome_solicitante`, `email_solicitante`, `cpf_solicitante`, `prazo_final`, `respondida_em`).
  - Processa cada linha dentro de um `savepoint` (`transaction.atomic()`):
    - Valida data (`YYYY-MM-DD` ou `DD/MM/YYYY`), tipo válido (`TipoManifestacao`), fluxo compatível (`ouvidoria`/`lai`), descrição não vazia; resolve ou cria `Assunto` no órgão (se configurado) ou valida assunto válido; gera/preserva protocolo sequencial único no órgão e registra `Tramite` de importação.
    - Qualquer falha de validação/integridade na linha é capturada sem abortar o lote, gravando `LinhaImportacaoRecusada` com número da linha e motivo claro.
  - Exporta relatório CSV das linhas recusadas via `exportar_relatorio_recusadas_csv(lote)`.
  - Exposto também por comando CLI `python manage.py importar_csv_legado <slug> <arquivo.csv>`.

### 4. LGPD (`RNF-CON-01`, `RNF-CON-02`) e encerramento contratual (`RF-MIG-02`, `RN-MIG-03`)

- **`web/migracao/servicos_lgpd.py`:**
  - `exportar_dados_titular(orgao, cpf_ou_email)`: identifica `Solicitante` no órgão por `cpf_hash` (via `gerar_hash_cpf`) ou `email__iexact`, coleta apenas manifestações daquele titular (`protocolo`, `tipo`, `fluxo`, `status`, `descricao`, `criado_em`), contatos e metadados de consentimento LGPD (`termo_lgpd_versao`, `consentimento_em`), devolvendo JSON estruturado + CSV sem nenhum dado de terceiros (`RNF-CON-01`).
  - `anonimizar_dados_retencao(orgao=None, referencia=None)`: seleciona solicitantes cuja última manifestação no órgão tenha ultrapassado `retencao_dados_meses` meses e anonimiza seus campos pessoais (`nome = "Titular anonimizado"`, `cpf_cifrado = ""`, `cpf_hash = ""`, `cnpj = ""`, `email = ""`, removendo `SolicitanteContato`), preservando integralmente as linhas em `manifestacoes` e os agregados em `analitico.*` (`RNF-CON-02`). Exposto também via `python manage.py anonimizar_dados_retencao`.
- **`web/migracao/servicos_encerramento.py`:**
  - `confirmar_exportacao_orgao(orgao, pessoa)`: gera pacote completo via `exportar_base_completa_zip(orgao)` (incluindo manifestações, trâmites, encaminhamentos, inventário de anexos e auditoria), calcula SHA-256 e registra `ProtocoloDevolucaoExclusao` (`exportacao_confirmada_em`) (`RF-MIG-02`).
  - `executar_exclusao_comprovada_orgao(orgao, pessoa, protocolo_id)`: exige protocolo com exportação confirmada no mesmo órgão, remove em transação todos os dados operacionais do órgão (`PesquisaSatisfacao`, `Notificacao`, `PainelSalvo`, `RecursoLai`, `AlertaPrazo`, `Anexo`, `Tramite`, `Encaminhamento`, `Manifestacao`, `Solicitante`, `LoteImportacao`), mantém o registro imutável de auditoria/`ProtocoloDevolucaoExclusao` marcado como concluído, inativa o órgão (`ativo=False`), atualiza `analitico` e gera **Termo de Exclusão Comprovada** em PDF (`exportar_pdf`) (`RN-MIG-03`).

### 5. Seed Vila Esperança, Painel `/painel/migracao` e Ensaio PoC

- **Painel `/painel/migracao` (`ADMIN_ORGAO`):** usa `base_painel.html` e exclusivamente componentes do kit (`campo.html`, `botao.html`, `alerta.html`, `tabela.html`, `estado_vazio.html`) para upload de lote CSV (com download do relatório de recusadas), exportação LGPD de titular (`cpf_ou_email`), rotina de retenção, geração/confirmação de devolução contratual e exclusão comprovada com download do Termo PDF.
- **`python manage.py seed_vila_esperanca`:** cria de forma 100% idempotente o órgão `"Prefeitura de Vila Esperança"` (`slug="vila-esperanca"`), `12` unidades/setores, `40` assuntos roteados, equipe completa (`ouvidor`, `gestor`, `admin`, `autoridade`, `respondentes`), e `300` manifestações distribuídas ao longo dos últimos 6 meses cobrindo todos os fluxos, canais, tipos, estados (`aberta`, `em_analise`, `em_andamento`, `pendente`, `respondida`, `encerrada`, `em_recurso`), avaliações de satisfação e atualização final da camada `analitico`.
- **Artefatos de aceite e ensaio:**
  - `docs/aceite/roteiro-demo-vila-esperanca.md` (roteiro passo a passo <= 60 min cobrindo Portal -> Triagem/Tramitação -> Prazos/LAI -> Notificações/Pesquisa -> Relatórios/Anual -> Migração/LGPD).
  - `docs/aceite/checklist-conformidade-mvp.md` (consolidação LGPD, WCAG/eMAG, RLS, auditoria, SLA, backup).
  - Atualização de `docs/aceite/poc-urbam.md` marcando como `Implementado` (ou `Ensaiado` após bateria automatizada) apenas os itens efetivamente cobertos pelo MVP (mantendo E7/E8/E10 como `Pendente` com honestidade).
  - Testes automatizados de ensaio E2E (`test_ensaio_poc_vila_esperanca.py`) e checagem de latência/índice de `/painel/fila` e `/painel/manifestacoes/<id>` com massa de 300 registros + análise de plano (`EXPLAIN`) garantindo índices de performance (`RNF-CON-05`).

## Risks / Trade-offs

- **Proteção contra exclusão acidental de órgão (`RN-MIG-03`):** executar exclusão irreversível sem dupla trava causaria perda grave. Mitigação: exigir primeiro um registro `ProtocoloDevolucaoExclusao` com `exportacao_confirmada_em` preenchido (gerado após download/geração do ZIP) e confirmação explícita do `ADMIN_ORGAO` na view/serviço; sem exportação confirmada, o serviço lança `ValidationError`.
- **Desempenho do seed de 300 manifestações no CI/testes:** criar 300 manifestações chamando `registrar_manifestacao()` repetidamente com hashing PBKDF2 de senha pode levar vários segundos em testes. Mitigação: usar bulk/serviço otimizado ou prefixo rápido no `seed_vila_esperanca`, mantendo protocolos, hashes válidos (`make_password` só quando necessário ou hash compartilhado em massa sintética de seed), trâmites, prazos reais e `atualizar_camada_analitica()` em < 10 segundos.

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação do novo app Django `web/migracao` e seu registro em `INSTALLED_APPS` em `web/config/settings.py`.
2. Criação das migrações:
   - `manifestacoes/0007_criado_em_default_now.py` (`Manifestacao.criado_em` passando de `auto_now_add=True` para `default=timezone.now`, mantendo trigger de imutabilidade no `UPDATE`);
   - `nucleo/0006_configuracao_e9_retencao.py` (`retencao_dados_meses` em `OrgaoConfiguracao`);
   - `migracao/0001_initial.py` (`LoteImportacao`, `LinhaImportacaoRecusada`, `ProtocoloDevolucaoExclusao`);
   - `migracao/0002_rls_triggers_migracao.py` (RLS para `ouvidoria_app`, constraints e triggers de auditoria nas 3 tabelas).
3. Atualização da coluna `Situação` em `docs/aceite/poc-urbam.md` para refletir o status real das entregas E0–E6 e E9, além da criação de `docs/aceite/roteiro-demo-vila-esperanca.md` e `docs/aceite/checklist-conformidade-mvp.md`.
