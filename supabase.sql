-- Tablas de "Total de compras". Pegar entero en Supabase → SQL Editor → Run.
-- Cada persona solo puede leer y escribir lo suyo (Row Level Security).

create table if not exists public.compras_estado (
  user_id    uuid primary key default auth.uid() references auth.users on delete cascade,
  items      jsonb  not null default '[]'::jsonb,   -- ticket abierto
  budget     numeric not null default 0,
  ts         bigint  not null default 0,
  productos  jsonb  not null default '{}'::jsonb,   -- nombres y último precio por EAN
  updated_at timestamptz not null default now()
);

create table if not exists public.compras_cerradas (
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  id      text not null,
  d       date not null,                            -- fecha de compra
  l       text,                                     -- lugar
  items   jsonb not null,
  ts      bigint,
  primary key (user_id, id)
);

alter table public.compras_estado   enable row level security;
alter table public.compras_cerradas enable row level security;

drop policy if exists "propio" on public.compras_estado;
create policy "propio" on public.compras_estado
  for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);

drop policy if exists "propio" on public.compras_cerradas;
create policy "propio" on public.compras_cerradas
  for all to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- Permiso para que la app acceda a las tablas (necesario si el proyecto no expone tablas nuevas automáticamente).
-- Solo usuarios con sesión (incluida la anónima); las políticas de arriba limitan a cada uno a lo suyo.
grant select, insert, update, delete on public.compras_estado, public.compras_cerradas to authenticated;

-- Lista de compras (módulo "Mi lista")
alter table public.compras_estado add column if not exists lista jsonb;
