# 0001 – Stack do MVP

**Data:** 2026-12-10 · **Status:** aceita, com a parte de aplicação substituída pela 0002

## Contexto
SaaS multi-órgão de ouvidoria e e-SIC vendido a prefeituras e câmaras. Editais pedem LGPD, acessibilidade,
SLA ≥ 99%, prova de conceito e, em cerca de um terço dos casos, dados hospedados no Brasil.

## Decisão
- Banco, autenticação e arquivos: **Supabase** na região **São Paulo**, com regras de acesso (RLS) no Postgres.
- Aplicação: **Next.js 15 + TypeScript** e serviço de IA em **FastAPI**, rodando no **Render** em Docker.
- Regras de negócio críticas (estado, prazo, auditoria) em **funções SQL e triggers**.
- Tudo empacotado em **Docker** desde a E0.

## Consequências
- Os dados ficam no Brasil; a aplicação no Render roda fora do país (o Render não tem região no Brasil).
  Se um edital exigir a solução inteira no Brasil, troca-se o provedor da aplicação sem reescrever código.
- Supabase é código aberto: é possível migrar para Postgres autogerenciado em nuvem nacional (soberania).
- Chamadas de IA a provedores estrangeiros são transferência internacional de dados (LGPD): mascarar dados
  pessoais antes do envio e manter o provedor trocável por configuração.
