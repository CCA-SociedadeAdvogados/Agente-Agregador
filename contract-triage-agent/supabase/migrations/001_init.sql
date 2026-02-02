-- Enable required extensions (usually already enabled in Supabase)
create extension if not exists pgcrypto;

-- PLAYBOOK
create table if not exists public.playbook_clauses (
  id uuid primary key default gen_random_uuid(),
  contract_family text not null,
  clause_name text not null,
  sheet_name text,
  importance text,
  company_position text,
  standard_clause text,
  fallback_clause text,
  discussion_points text,
  negotiation_points text,
  redflags text,
  -- AI-only
  high_risk_clause text,
  base_clause text,
  updated_at timestamptz not null default now()
);

create unique index if not exists playbook_clauses_family_name_uniq
  on public.playbook_clauses (contract_family, clause_name);

create index if not exists playbook_clauses_family_idx
  on public.playbook_clauses (contract_family);

-- TRIAGE RUNS
create table if not exists public.triage_runs (
  id uuid primary key,
  created_at timestamptz not null default now(),
  user_id uuid references auth.users(id),
  contract_family text not null,
  contains_ai boolean not null default false,
  mode text not null,
  contract_sha256 text,
  meta jsonb not null default '{}'::jsonb,
  summary jsonb,
  contract_text text
);

create table if not exists public.triage_findings (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  triage_run_id uuid not null references public.triage_runs(id) on delete cascade,
  clause_id uuid references public.playbook_clauses(id),
  clause_name text,
  status text not null,
  risk_level int not null,
  excerpt text,
  recommendation text,
  rationale text
);

create index if not exists triage_runs_user_idx on public.triage_runs(user_id, created_at desc);
create index if not exists triage_findings_run_idx on public.triage_findings(triage_run_id);

-- RLS
alter table public.playbook_clauses enable row level security;
alter table public.triage_runs enable row level security;
alter table public.triage_findings enable row level security;

-- Allow authenticated users to read the playbook
do $$ begin
  create policy "playbook_select_authenticated"
  on public.playbook_clauses
  for select
  to authenticated
  using (true);
exception when duplicate_object then null;
end $$;

-- triage_runs: users can read/write only their own runs
do $$ begin
  create policy "triage_runs_select_own"
  on public.triage_runs
  for select
  to authenticated
  using (auth.uid() = user_id);

  create policy "triage_runs_insert_own"
  on public.triage_runs
  for insert
  to authenticated
  with check (auth.uid() = user_id);
exception when duplicate_object then null;
end $$;

-- triage_findings: allow select only if the parent run belongs to the user
do $$ begin
  create policy "triage_findings_select_own"
  on public.triage_findings
  for select
  to authenticated
  using (
    exists (
      select 1 from public.triage_runs r
      where r.id = triage_run_id and r.user_id = auth.uid()
    )
  );
exception when duplicate_object then null;
end $$;


-- triage_findings: allow insert only if the parent run belongs to the user
do $$ begin
  create policy "triage_findings_insert_own"
  on public.triage_findings
  for insert
  to authenticated
  with check (
    exists (
      select 1 from public.triage_runs r
      where r.id = triage_run_id and r.user_id = auth.uid()
    )
  );
exception when duplicate_object then null;
end $$;
