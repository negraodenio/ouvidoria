# Design — E8: IA de apoio (serviço `services/ia` e integração no painel)

## Context

Com `e7-whatsapp` concluída e arquivada, avançamos para a entrega **`e8-ia-apoio`**, conforme [proposal.md](proposal.md), [specs/ia-apoio/spec.md](specs/ia-apoio/spec.md) e [docs/SPEC.md](../../../docs/SPEC.md) (Entregas › E8).

O esqueleto do serviço FastAPI já existe em `services/ia/app/main.py` com `/health`, autenticação via `X-Chave-Interna` e o endpoint stub `POST /sugestoes`.

## Goals / Non-Goals

**Goals:**
- Implementar o mascaramento obrigatório de dados pessoais (CPF, CNPJ, e-mail, telefone) **antes** de qualquer envio a provedor/modelo externo (`RNF-IA-03`).
- Implementar classificação sugerida (tipo, assunto, unidade/setor, urgência) em `services/ia` e `web/ia` com meta de acerto ≥ 80% (assunto) e ≥ 75% (setor) em menos de 5 s num lote de 100 manifestações (`RF-IA-02`).
- Gerar resumo de até 3 linhas do relato e pareceres (`RF-IA-06`), sugestão de resposta consolidada a partir dos pareceres e modelos do órgão (`RF-IA-07`), sugestão de destino quando não houver unidade padrão ou em parecer "fora da atribuição" (`RF-IA-08`) e transcrição de áudio revisável preservando o anexo original (`RF-IA-04`).
- Garantir que **nenhuma sugestão da IA chegue ao cidadão sem revisão humana**, registrando toda decisão como `aceita`, `editada` ou `rejeitada` em `ia_sugestoes` (`RN-IA-01`).

**Non-Goals:**
- Envio automático de respostas ao cidadão sem intervenção humana.
- Acoplamento obrigatório a uma API paga específica em testes/dev (provedor e modelo vêm de variáveis de ambiente, com provedor determinístico local padrão em desenvolvimento/testes).

## Decisions

### 1. Novo app Django `web/ia` e tabela 3FN `ia_sugestoes`

- `IaSugestao` (`db_table = "ia_sugestoes"`): `id`, `orgao`, `manifestacao`, `tipo_sugestao` (`classificacao`, `resumo`, `resposta`, `destino`, `transcricao`), `conteudo_sugerido` (TextField), `texto_enviado_mascarado` (TextField — auditoria de mascaramento `RNF-IA-03`), `assunto_sugerido` (FK opcional `Assunto`), `unidade_sugerida` (FK opcional `Unidade`), `urgencia_sugerida` (`baixa`, `media`, `alta`), `decisao` (`pendente`, `aceita`, `editada`, `rejeitada`), `texto_final` (TextField), `revisado_por` (FK opcional `Pessoa`), `revisado_em` (DateTimeField null), `provedor`, `tempo_ms`, `criado_em`.
- Zero `JSONField`, `OrgaoManager`, `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, trigger de auditoria e 100% de `db_comment`.

### 2. Microsserviço `services/ia` (FastAPI)

- **`services/ia/app/mascaramento.py`:** `mascarar_dados_pessoais(texto)` substituindo CPF (`[CPF]`), CNPJ (`[CNPJ]`), e-mail (`[EMAIL]`) e telefone (`[TELEFONE]`) antes de qualquer chamada externa (`RNF-IA-03`).
- **`services/ia/app/motor.py`:** provedor configurável via `IA_PROVEDOR` (`local` por padrão em dev/testes, adaptável para HTTP externo), oferecendo:
  - `classificar(texto, assuntos, unidades)` -> `{tipo, assunto, unidade, urgencia}`
  - `resumir(relato, pareceres)` -> texto com no máximo 3 linhas (`RF-IA-06`)
  - `sugerir_resposta(relato, pareceres, modelos)` -> consolidação no tom dos modelos (`RF-IA-07`)
  - `sugerir_destino(relato, unidades, unidade_excluida)` -> unidade sugerida + justificativa curta (`RF-IA-08`)
  - `transcrever_audio(nome_arquivo, texto_mock="")` -> transcrição revisável (`RF-IA-04`)
- Endpoint `POST /sugestoes` em `services/ia/app/main.py` validado por `X-Chave-Interna`.

### 3. Cliente Django e tela de revisão humana (`RN-IA-01`)

- **`web/ia/servicos.py`:** mascara dados pessoais antes de enviar ao serviço de IA, grava `IaSugestao(decisao="pendente")`, expõe `registrar_decisao_sugestao(orgao, sugestao, pessoa, decisao, texto_final="")` e, quando o ouvidor aprovar ou editar uma sugestão de resposta, dispara `executar_acao(..., "responder_conclusiva", ...)` garantindo que o cidadão receba o texto revisado e a sugestão fique marcada como `aceita` ou `editada`.
- Painel `/painel/ia` (ou bloco de revisão no detalhe/painel) para solicitar classificação/resumo/resposta/destino e aceitar/editar/rejeitar sugestões com acessibilidade WCAG 2.1 AA (`axe-core` limpo).

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação do novo app `web/ia` e seu registro em `INSTALLED_APPS` em `web/config/settings.py`.
2. Criação das migrações `ia/migrations/0001_initial.py` e `ia/migrations/0002_rls_triggers_ia.py`.
3. Aplicação de políticas RLS para `ouvidoria_app` e triggers de auditoria em `ia_sugestoes`.
4. Implementação do endpoint `POST /sugestoes` e módulos em `services/ia/app/`.
