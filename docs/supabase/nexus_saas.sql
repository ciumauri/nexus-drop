-- Nexus Drop SaaS — executar no SQL Editor do Supabase (projeto novo ou schema dedicado).
-- Depois: ativar Auth, copiar URL + anon key para NEXT_PUBLIC_* no front.

create extension if not exists "uuid-ossp";

-- Perfis (vendedores)
create table if not exists public.profiles (
  id uuid references auth.users on delete cascade primary key,
  email text unique,
  biz_name text,
  plan_tier text default 'free' check (plan_tier in ('free', 'pro', 'ultra')),
  created_at timestamptz default now()
);

-- Credenciais de marketplace (preferir Vault / cifrado; jsonb é placeholder de evolução)
create table if not exists public.integrations (
  id uuid default uuid_generate_v4() primary key,
  user_id uuid references auth.users on delete cascade not null,
  platform text not null check (platform in ('meli', 'amazon', 'shopee')),
  settings jsonb default '{}'::jsonb,
  is_active boolean default true,
  updated_at timestamptz default now(),
  unique (user_id, platform)
);

-- Campanhas (IA + cópias)
create table if not exists public.campaigns (
  id uuid default uuid_generate_v4() primary key,
  user_id uuid references auth.users on delete cascade not null,
  product_url text not null,
  product_name text,
  selected_sin text,
  copies jsonb,
  prices jsonb,
  status text default 'draft' check (status in ('draft', 'processing', 'published')),
  created_at timestamptz default now()
);

alter table public.profiles enable row level security;
alter table public.integrations enable row level security;
alter table public.campaigns enable row level security;

-- Políticas: cada vendedor só vê o seu
create policy "profiles_select_own" on public.profiles
  for select using (auth.uid() = id);

create policy "profiles_update_own" on public.profiles
  for update using (auth.uid() = id);

create policy "profiles_insert_own" on public.profiles
  for insert with check (auth.uid() = id);

create policy "integrations_all_own" on public.integrations
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "campaigns_all_own" on public.campaigns
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- Opcional: perfil automático ao registar (ajustar conforme fluxo Auth)
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email)
  values (new.id, new.email)
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();
