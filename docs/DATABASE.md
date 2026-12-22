# Database (optional)

ColdGuard's core job, turning a temperature log into USE / INVESTIGATE / DISCARD, needs **no database**: the CLI, web app, API and mobile app all work offline. The database exists for features that need to keep or share results across devices:

- offline analysis history with sync on the phone ([#73](https://github.com/Santhosh-zeta/ColdGuard/issues/73))
- the district wastage dashboard ([#75](https://github.com/Santhosh-zeta/ColdGuard/issues/75))

Those issues are open for contributors; the schema below is ready for them.

## Where it lives

A Supabase (Postgres) project that is **shared with other apps**. ColdGuard owns one schema, `coldguard`, and nothing else:

- every table, function and trigger is in `coldguard` and schema-qualified; nothing goes in `public`
- never read or change another app's schema, users or auth triggers
- sign-in (`auth.users`) is shared, so ColdGuard keeps its own `coldguard.profiles` and creates them lazily (below) instead of adding a trigger on `auth.users`
- the Auth Site URL and redirect URLs are shared too: ask the maintainer to **add** a redirect URL; never replace the list

Migrations are in [`supabase/migrations/`](../supabase/migrations/). Add a new, timestamped file for every change; do not edit an applied migration.

## Tables

| Table | What it holds | Who can do what (RLS) |
|---|---|---|
| `coldguard.profiles` | one row per ColdGuard user: display name, preferred language, role (`health_worker`, `cold_chain_officer`, `admin`) | read and update **own** row; only `display_name` and `preferred_language` are user-editable, `role` only by `service_role` |
| `coldguard.analyses` | the summary of one analysis: vaccine, decision, potency %, 90% interval, P(potency ≥ threshold), MKT, reading count, log start/end, seed, audit hash, engine version, source (`web`/`mobile`/`api`/`cli`) and a device-generated `client_id` | read, insert and delete **own** rows; no update (it is an audit trail) |

`client_id` is unique per user, so an offline record can be uploaded more than once without duplicates (`upsert` with `onConflict: 'user_id,client_id'`, `ignoreDuplicates: true`).

**Privacy rule:** never store patient data, facility names, org units, free-text labels or the raw temperature log in these tables. The summary fields above are enough for history and dashboards.

Grants: `anon` gets schema usage only (no table rights); `authenticated` gets the rights in the table; `service_role` gets all. `coldguard.ensure_profile()` is `security definer` with `search_path = ''`.

## Using it from a client

```js
import { createClient } from '@supabase/supabase-js';

const supabase = createClient(process.env.EXPO_PUBLIC_SUPABASE_URL,
                              process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
                              { db: { schema: 'coldguard' } });

// After sign-in, create the profile if this user is new to ColdGuard.
// When signing up from ColdGuard, tag the user: options: { data: { app: 'coldguard' } }
await supabase.rpc('ensure_profile');

await supabase.from('analyses').upsert(
  { client_id, source: 'mobile', vaccine: 'DPT', decision: 'USE', potency_pct: 93.4 /* ... */ },
  { onConflict: 'user_id,client_id', ignoreDuplicates: true },
);
```

```python
from supabase import create_client, ClientOptions
client = create_client(url, publishable_key, options=ClientOptions(schema="coldguard"))
```

Realtime subscriptions use the same schema: `.channel(...).on('postgres_changes', { schema: 'coldguard', table: 'analyses', ... })`.

Environment variables are listed in [`.env.example`](../.env.example). Only the **publishable** key ever goes into an app; never commit keys or passwords.

## Exposing the schema (maintainers)

The schema must be in PostgREST's exposed list. Add to it, never replace it:

```sql
-- read the current list first
select c from pg_db_role_setting s join pg_roles r on r.oid = s.setrole, unnest(s.setconfig) c
where r.rolname = 'authenticator' and c like 'pgrst.db_schemas=%';
-- then set it back with coldguard appended
alter role authenticator set pgrst.db_schemas = '<old list>, coldguard';
notify pgrst, 'reload config';
```
