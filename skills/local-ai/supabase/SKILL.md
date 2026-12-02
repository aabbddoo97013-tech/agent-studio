---
name: supabase
description: Read and write the user's Supabase (Postgres) database from Agent Studio with supabase_query / supabase_insert — discover tables, filter rows, page results, and insert data; covers keys, RLS and local development with the Supabase CLI. Use when the user mentions Supabase, PostgREST, a hosted Postgres, or asks to query/insert database rows.
---

# Supabase — Postgres backend as a service

Supabase (supabase/supabase, Apache-2.0) = Postgres + auth + storage + edge functions + realtime.
Tables are exposed through **PostgREST** at `<SUPABASE_URL>/rest/v1/<table>`, which is what the
Agent Studio tools use.

## Configure Agent Studio

`.env` (or sidebar «مفاتيح إضافية»):

```
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_KEY=<anon public key>        # respects RLS — preferred
SUPABASE_ALLOW_WRITE=0                # set 1 to allow supabase_insert
```

Project → Settings → API shows the URL and keys. For a local stack (`supabase start`) use
`http://127.0.0.1:54321` and the printed `anon` key. Prefer the **anon** key: it obeys Row Level
Security, so the agent only sees what a signed-out user may see. The `service_role` key bypasses
RLS — only for private scripts.

## Tool usage

1. `supabase_query(table="")` → lists tables, columns, types (`*` = required).
2. `supabase_query(table="contacts", select="id,name,city", eq={"city": "Tizi Ouzou"}, order="created_at.desc", limit=20, offset=0)`.
   - `select` accepts PostgREST syntax, including relations: `name,orders(id,total)`.
   - `eq` values: strings/numbers/booleans; `null` → `IS NULL`.
   - Empty result with no filters → table is empty or hidden by RLS.
3. `supabase_insert(table="leads", rows=[{"name": "Sara", "city": "Tizi Ouzou"}])` — only when
   `SUPABASE_ALLOW_WRITE=1`; 500 rows max; returns the inserted rows.
4. Updates/deletes are intentionally **not** exposed; give the user the SQL/`curl` instead.

## Local development (optional)

```bash
npm i -g supabase && supabase init && supabase start      # Docker required
supabase db diff / supabase db push                        # migrations
```
