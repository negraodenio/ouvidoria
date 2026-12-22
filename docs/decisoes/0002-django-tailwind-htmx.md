# 0002 – Django + Tailwind + HTMX no lugar de Next.js

**Data:** 2026-12-10 · **Status:** aceita (substitui a parte de aplicação da 0001)

## Contexto
O time já trabalha com Django e Tailwind. O serviço de IA é Python. O produto é, na maior parte, formulários,
filas e relatórios, com exigência forte de acessibilidade.

## Decisão
- Aplicação em **Django 5.2 LTS** (suporte até 2028), Python 3.12, dependências com **uv**.
- Front renderizado no servidor com **Tailwind 4**; **HTMX** para atualizar partes da página e **Alpine.js** para
  detalhes de interface, servidos pelo próprio projeto (sem CDN).
- **Supabase** como Postgres gerenciado (São Paulo) e, a partir da E2, Storage para anexos (API S3).
  Login dos servidores pelo Django; migrações só pelo Django.
- Isolamento entre órgãos em duas camadas: filtro por órgão em todos os managers + RLS no Postgres com o órgão
  da requisição em variável de sessão.

## Consequências
- Django Admin cobre os cadastros da E1 com pouco código.
- Uma linguagem só (Python) entre web e IA.
- Supabase Auth e a CLI de migrações do Supabase não são usados.
- PWA continua possível (manifest + service worker simples) para o portal do cidadão.
