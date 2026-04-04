-- Trilha de auditoria / feed de atividade (Nexus automação)
-- Executar no SQL Editor do Supabase após rever RLS e Realtime.
-- Ver docs/ROADMAP_AUTOMATION.md (fase AL-*) e docs/supabase/README.md (ordem de apply).

create table if not exists public.activity_logs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  level text not null check (level in ('info', 'success', 'warning', 'error')),
  message text not null,
  metadata jsonb,
  created_at timestamptz not null default now()
);

create index if not exists activity_logs_user_id_created_at_idx
  on public.activity_logs (user_id, created_at desc);

alter table public.activity_logs enable row level security;

-- Leitura: só o próprio utilizador
drop policy if exists "activity_logs_select_own" on public.activity_logs;
create policy "activity_logs_select_own"
  on public.activity_logs
  for select
  using (auth.uid() = user_id);

-- Inserção: o backend Nexus usa SUPABASE_SERVICE_ROLE_KEY (bypass RLS).
-- (AL-2) Se precisares de insert a partir do Edge com JWT do utilizador:
-- create policy "activity_logs_insert_own" on public.activity_logs
--   for insert with check (auth.uid() = user_id);

comment on table public.activity_logs is 'Eventos de automação Nexus (bulk publish, margin guard, IA) para feed Realtime.';

-- AL-3: Realtime — incluir a tabela na publication supabase_realtime (idempotente no PG 15+)
do $al3$
begin
  if not exists (
    select 1
    from pg_catalog.pg_publication_tables
    where pubname = 'supabase_realtime'
      and schemaname = 'public'
      and tablename = 'activity_logs'
  ) then
    alter publication supabase_realtime add table public.activity_logs;
  end if;
end
$al3$;

-- Alternativa (Studio): Database → Publications → supabase_realtime → add table activity_logs
