-- Nexus Drop — Supabase (Auth + tabelas SaaS auxiliares)
-- Execute no SQL Editor do Supabase NO MESMO projeto onde a API aponta DATABASE_URL.
--
-- ORDEM RECOMENDADA:
--   1) Defina DATABASE_URL no .env (connection string do Supabase).
--   2) Rode `alembic upgrade head` (API / CI) — cria public.products, public.campaigns,
--      public.publications, etc., no schema esperado pelo FastAPI.
--   3) Rode ESTE script — cria profiles, integrations e trigger de Auth.
--
-- NÃO recrie aqui uma tabela "campaigns": o modelo oficial é o do Alembic (integer id,
-- product_id, copies JSON, …). Uma segunda definição quebraria o banco.
--
-- SEC-2: pós-apply — checklist em docs/supabase/README.md (credenciais em integrations.settings, Vault ideal).

create extension if not exists "uuid-ossp";

-- Perfis (vendedores)
create table if not exists public.profiles (
  id uuid references auth.users on delete cascade primary key,
  email text unique,
  biz_name text,
  plan_tier text default 'free' check (plan_tier in ('free', 'pro', 'ultra')),
  is_platform_admin boolean not null default false,
  created_at timestamptz default now()
);

-- Credenciais de marketplace (evoluir para Vault / cifrado)
create table if not exists public.integrations (
  id uuid default uuid_generate_v4() primary key,
  user_id uuid references auth.users on delete cascade not null,
  platform text not null check (platform in ('meli', 'amazon', 'shopee')),
  settings jsonb default '{}'::jsonb,
  is_active boolean default true,
  updated_at timestamptz default now(),
  unique (user_id, platform)
);

alter table public.profiles
  add column if not exists is_platform_admin boolean not null default false;

alter table public.profiles enable row level security;
alter table public.integrations enable row level security;

drop policy if exists "profiles_select_own" on public.profiles;
drop policy if exists "profiles_update_own" on public.profiles;
drop policy if exists "profiles_insert_own" on public.profiles;
drop policy if exists "integrations_all_own" on public.integrations;

create policy "profiles_select_own" on public.profiles
  for select using (auth.uid() = id);

create policy "profiles_update_own" on public.profiles
  for update using (auth.uid() = id);

create policy "profiles_insert_own" on public.profiles
  for insert with check (auth.uid() = id);

create policy "integrations_all_own" on public.integrations
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- SEC-2: listagens por tenant (o par único user_id+platform já indexa; este acelera só por user_id)
create index if not exists integrations_user_id_idx on public.integrations (user_id);

create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, biz_name)
  values (
    new.id,
    new.email,
    nullif(trim(coalesce(new.raw_user_meta_data->>'biz_name', '')), '')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();
