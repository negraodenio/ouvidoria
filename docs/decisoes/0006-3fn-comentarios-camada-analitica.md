# 0006 – Banco transacional em 3FN e comentado; camada analítica no mesmo banco

**Data:** 2026-12-16 · **Status:** aceita

## Contexto
O Carlos quer o transacional em terceira forma normal e todos os objetos do banco comentados, para ter um
glossário coerente. Também quer BI simples e camada analítica como diferencial (fase 3), sem aumentar o custo
do Supabase agora; se der certo, a empresa monta a própria estrutura de armazenamento depois.

## Decisão
- **3FN no transacional.** Exceções permitidas, e só estas:
  1. `auditoria.antes` e `auditoria.depois` em JSONB: são fotografias do registro, não dado vivo.
  2. Carga bruta recebida de integrações (webhook do WhatsApp, Fala.BR) guardada como veio, para prova.
  3. Estado da conversa do WhatsApp (`contexto`): temporário, apagado ao fim do atendimento.
  Configuração do órgão vira tabela com colunas tipadas (não JSON). Campos extras do formulário viram
  tabelas `campo_formulario` (definição) e `valor_campo` (valor tipado por manifestação).
- **Comentário em todo objeto:** `db_table_comment` e `db_comment` nos models (o Django gera o `COMMENT ON`);
  views e funções comentadas na própria migração. Teste no CI falha se faltar comentário.
  `docs/glossario-dados.md` é gerado dos comentários por comando de gerenciamento.
- **Camada analítica no mesmo projeto Supabase,** no schema `analitico`: views materializadas em modelo estrela
  (fatos e dimensões), sem dado pessoal, atualizadas por job na madrugada. Papel de banco próprio, só leitura,
  com tempo máximo por consulta. Painel e relatórios da E6 já leem dela, então o BI da fase 3 cresce sem
  retrabalho.
- **BI simples dentro do próprio sistema** (telas Django com gráficos), sem Metabase ou Superset no MVP:
  zero infraestrutura nova.

## Consequências
- Custo extra no Supabase só de processamento na atualização noturna; nenhum projeto ou réplica a mais.
- Gatilho para separar: atualização das views passar de 15 minutos ou consulta analítica afetar o tempo da fila
  (RNF-CON-05). Aí vem a réplica de leitura ou a estrutura própria, e o schema `analitico` muda de lugar sem
  mudar as telas.
- Consulta em linguagem natural (fase 3) e inteligência de políticas públicas (fase 4) usam só o schema
  `analitico` e os comentários como dicionário.
