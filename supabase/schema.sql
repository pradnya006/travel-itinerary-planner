-- Run this SQL in your Supabase SQL Editor to set up the itineraries table and RLS policies.

create table if not exists public.itineraries (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  title text not null,
  destination text not null,
  start_date date not null,
  end_date date not null,
  budget numeric not null,
  travel_style text not null,
  group_size integer not null default 1,
  itinerary_data jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.itineraries enable row level security;

create policy "Users can view their own itineraries"
  on public.itineraries for select
  using (auth.uid() = user_id);

create policy "Users can insert their own itineraries"
  on public.itineraries for insert
  with check (auth.uid() = user_id);

create policy "Users can update their own itineraries"
  on public.itineraries for update
  using (auth.uid() = user_id);

create policy "Users can delete their own itineraries"
  on public.itineraries for delete
  using (auth.uid() = user_id);
