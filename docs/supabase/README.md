# Supabase — ordem de aplicação e verificação

Scripts SQL versionados para o mesmo projecto Supabase onde apontam `DATABASE_URL` (API) e `NEXT_PUBLIC_SUPABASE_URL` (web).

## Pré-requisitos

- Schema da aplicação já criado por **Alembic** (`alembic upgrade head`) — tabelas `products`, `campaigns`, etc.
- Acesso ao **SQL Editor** do Supabase (Dashboard → SQL).

## Ordem recomendada

| Passo | Ficheiro | Mapa roadmap |
|-------|----------|--------------|
| 1 | [`nexus_saas.sql`](./nexus_saas.sql) | **SEC-2** (RLS perfis/integrações + trigger signup) |
| 2 | [`activity_logs.sql`](./activity_logs.sql) | **AL-1**, **AL-3** (tabela + RLS + publication Realtime) |
| 3 | [`storage_campaign_images.sql`](./storage_campaign_images.sql) | **IMG-2** (bucket público; opcional se usares upload de imagens) |

Os scripts usam `drop policy if exists` / `create table if not exists` onde faz sentido para serem **reexecutáveis** em ambientes de staging.

## Verificação pós-apply

**Perfis e integrações (passo 1)**

```sql
select tablename, policyname from pg_policies
  where schemaname = 'public' and tablename in ('profiles', 'integrations')
order by tablename, policyname;
```

**Activity logs + Realtime (passo 2)**

```sql
select * from pg_publication_tables
  where pubname = 'supabase_realtime' and tablename = 'activity_logs';
```

Deve devolver uma linha. Se estiver vazio, em **Database → Publications → supabase_realtime** adiciona manualmente a tabela `activity_logs`.

```sql
select count(*) from public.activity_logs;
```

**Bucket de imagens (passo 3)**

```sql
select id, public from storage.buckets where id = 'nexus-campaign-images';
```

## Checklist SEC-2 / AL-2 (auditoria)

- [ ] `integrations.settings` não expõe **secrets** em políticas RLS nem em logs de cliente; considerar cofre ou cifra em repouso para produção.
- [ ] Inserções em `activity_logs` vêm da **API com service role** (ou policy `insert_own` ativada em `activity_logs.sql` se o cliente escrever direto).
- [ ] Em produção, rever **Auth** (redirect URLs, MFA se necessário) fora destes scripts.

## Ligação ao front

- `useNexusRealtime` subscreve alterações em `activity_logs` após **AL-3** estar aplicado.
- Sem o passo 2, o dashboard pode funcionar mas o **ActivityFeed** não recebe eventos novos da base.
