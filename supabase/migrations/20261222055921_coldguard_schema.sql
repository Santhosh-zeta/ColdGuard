-- ColdGuard schema in the shared Supabase project.
-- Everything lives in the `coldguard` schema; nothing goes in `public`, and no
-- other app's schema is read or changed. Sign-in (auth.users) is shared with
-- other apps, so profiles are created lazily by coldguard.ensure_profile()
-- instead of a trigger on auth.users.
--
-- Privacy rule of the project: no patient or facility data. Rows hold only the
-- analysis summary (vaccine, decision, numbers, audit hash), never the raw log,
-- facility names, org units or free-text labels.

create schema if not exists coldguard;

grant usage on schema coldguard to anon, authenticated, service_role;

-- ---------------------------------------------------------------------------
-- Profiles: one row per user who has used ColdGuard
-- ---------------------------------------------------------------------------
create table coldguard.profiles (
    id           uuid primary key references auth.users (id) on delete cascade,
    display_name text check (char_length(display_name) <= 80),
    role         text not null default 'health_worker'
                 check (role in ('health_worker', 'cold_chain_officer', 'admin')),
    preferred_language text not null default 'en'
                 check (preferred_language in ('en', 'hi', 'ta', 'bn', 'te', 'kn', 'or')),
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now()
);

comment on table coldguard.profiles is
    'ColdGuard user profile. Created lazily by coldguard.ensure_profile(); role can only be changed by service_role.';

-- ---------------------------------------------------------------------------
-- Analyses: summary of one potency analysis, owned by the user who ran it
-- ---------------------------------------------------------------------------
create table coldguard.analyses (
    id              uuid primary key default gen_random_uuid(),
    user_id         uuid not null default auth.uid() references auth.users (id) on delete cascade,
    client_id       text check (char_length(client_id) <= 64),
    source          text not null check (source in ('web', 'mobile', 'api', 'cli')),
    vaccine         text not null check (char_length(vaccine) <= 64),
    decision        text not null check (decision in ('USE', 'INVESTIGATE', 'DISCARD')),
    potency_pct     numeric(6, 2) not null check (potency_pct between 0 and 100),
    ci90_low_pct    numeric(6, 2) check (ci90_low_pct between 0 and 100),
    ci90_high_pct   numeric(6, 2) check (ci90_high_pct between 0 and 100),
    prob_above_threshold numeric(5, 4) check (prob_above_threshold between 0 and 1),
    mkt_c           numeric(6, 2),
    n_readings      integer check (n_readings >= 0),
    log_start       timestamptz,
    log_end         timestamptz,
    seed            bigint,
    audit_hash      text check (char_length(audit_hash) <= 128),
    engine_version  text check (char_length(engine_version) <= 32),
    analysed_at     timestamptz not null default now(),
    created_at      timestamptz not null default now(),
    unique (user_id, client_id)
);

comment on table coldguard.analyses is
    'Analysis summaries for history and sync. Insert-only for users (audit trail); no raw logs or facility data.';
comment on column coldguard.analyses.client_id is
    'Id generated on the device so an offline record can be synced more than once without duplicates.';

create index analyses_user_analysed_at_idx
    on coldguard.analyses (user_id, analysed_at desc);

-- ---------------------------------------------------------------------------
-- updated_at trigger for profiles
-- ---------------------------------------------------------------------------
create function coldguard.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;

create trigger profiles_set_updated_at
    before update on coldguard.profiles
    for each row execute function coldguard.set_updated_at();

-- ---------------------------------------------------------------------------
-- Lazy profile creation (no trigger on the shared auth.users table)
-- ---------------------------------------------------------------------------
create function coldguard.ensure_profile()
returns coldguard.profiles
language plpgsql
security definer
set search_path = ''
as $$
declare
    uid uuid := auth.uid();
    result coldguard.profiles;
begin
    if uid is null then
        raise exception 'not signed in' using errcode = '42501';
    end if;
    insert into coldguard.profiles (id) values (uid)
    on conflict (id) do nothing;
    select * into result from coldguard.profiles where id = uid;
    return result;
end;
$$;

revoke all on function coldguard.ensure_profile() from public, anon;
grant execute on function coldguard.ensure_profile() to authenticated, service_role;
revoke all on function coldguard.set_updated_at() from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Grants: table rights for authenticated and service_role only
-- ---------------------------------------------------------------------------
revoke all on all tables in schema coldguard from anon, public;
grant select, update on coldguard.profiles to authenticated;
grant select, insert, delete on coldguard.analyses to authenticated;
grant all on all tables in schema coldguard to service_role;

-- users may change their own name and language, never their role
revoke update on coldguard.profiles from authenticated;
grant update (display_name, preferred_language) on coldguard.profiles to authenticated;

-- ---------------------------------------------------------------------------
-- Row level security
-- ---------------------------------------------------------------------------
alter table coldguard.profiles enable row level security;
alter table coldguard.analyses enable row level security;

create policy "profiles: read own"
    on coldguard.profiles for select to authenticated
    using ((select auth.uid()) = id);

create policy "profiles: update own"
    on coldguard.profiles for update to authenticated
    using ((select auth.uid()) = id)
    with check ((select auth.uid()) = id);

create policy "analyses: read own"
    on coldguard.analyses for select to authenticated
    using ((select auth.uid()) = user_id);

create policy "analyses: insert own"
    on coldguard.analyses for insert to authenticated
    with check ((select auth.uid()) = user_id);

create policy "analyses: delete own"
    on coldguard.analyses for delete to authenticated
    using ((select auth.uid()) = user_id);
