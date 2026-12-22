# Tasks — E10: Denúncias, comissão de apuração e grafo de vínculos

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes ATDD (`web/denuncias/tests/test_rls_e_schema_e10.py` e `web/denuncias/tests/test_aceite_e10_denuncias_vinculos.py`) cobrindo `RN-DEN-01` (bloqueio + auditoria para fora da comissão), `RN-DEN-02` (pseudonimização e ocultação de anexos para área/ente externo), `RF-DEN-03` (parecer, anexo, devolução e decisão `procedente`), `RF-DEN-04` (ativação do canal de assédio), `RF-REL-05` (indicadores de integridade), `RF-VIN-01` (grafo até 2 níveis + lista acessível), `RF-VIN-02` (sugestão em 90 dias + confirmação humana) e `RF-BPM-01` (diagrama BPMN reflete mudança de prazo), confirmando fase vermelha inicial.

## 2. App `denuncias`, migrações e RLS

- [x] 2.1 Criar app `web/denuncias`, registrar em `INSTALLED_APPS`, criar models 3FN (`ComissaoApuracao`, `MembroComissao`, `ApuracaoDenuncia`, `AnexoApuracao`) com 100% de `db_comment` (`denuncias/migrations/0001_initial.py`) e aplicar RLS, `CHECK` constraints e triggers (`denuncias/migrations/0002_rls_triggers_denuncias.py`); atualizar `docs/glossario-dados.md` e validar `test_rls_e_schema_e10.py`.

## 3. Serviços de denúncias, vínculos e BPMN

- [x] 3.1 Implementar `web/denuncias/servicos.py` (comissão, controle de acesso + auditoria de negação, pseudonimização com ocultação de anexos, parecer/devolução/decisão, ativação do canal de assédio e indicadores de integridade).
- [x] 3.2 Implementar `web/manifestacoes/servicos_vinculos.py` (grafo até 2 níveis + sugestão em 90 dias por manifestante/endereço/assunto com confirmação por servidor) e `web/denuncias/servicos_bpmn.py` (gerador de XML BPMN 2.0 dinâmico somente leitura).

## 4. Views, templates, menu e verificação completa

- [x] 4.1 Implementar views e templates do kit (`/painel/denuncias`, `/painel/fluxo`, seção de grafo + sugestões no detalhe da manifestação usando `cytoscape.min.js` + lista textual), rotas em `config/urls.py`, atalhos no menu e `web/denuncias/admin.py`.
- [x] 4.2 Executar verificação completa (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `gerar_glossario_dados`, `pytest -q denuncias/tests/`, `openspec validate --all --strict`).
