-- Trilha de auditoria / feed de atividade (Nexus automação)
-- Executar no SQL Editor do Supabase após rever RLS e Realtime.
-- Ver docs/ROADMAP_AUTOMATION.md (fase AL-*).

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
create policy "activity_logs_select_own"
  on public.activity_logs
  for select
  using (auth.uid() = user_id);

-- Inserção: o backend Nexus usa SUPABASE_SERVICE_ROLE_KEY (bypass RLS).
-- (AL-2) Se precisares de insert a partir do Edge com JWT do utilizador:
-- create policy "activity_logs_insert_own" on public.activity_logs
--   for insert with check (auth.uid() = user_id);

comment on table public.activity_logs is 'Eventos de automação Nexus (bulk publish, margin guard, IA) para feed Realtime.';

-- Realtime (Dashboard): Supabase Studio → Database → Publications → replica public.activity_logs
-- ou SQL: alter publication supabase_realtime add table public.activity_logs;
