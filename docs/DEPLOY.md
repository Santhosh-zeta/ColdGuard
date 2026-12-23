# Hosted web app (Vercel)

Live: **https://coldguard-alpha.vercel.app**

`vercel_app.py` is a small, public front door to the engine for Vercel's Python runtime (FastAPI). It serves:

| Path | What |
|---|---|
| `/` | the web app in `site/` (plain HTML, CSS and JS, no build step) |
| `POST /api/analyse` | one log as CSV text → decision, potency, 90% interval, MKT. Bounded: 1 MB CSV, 20,000 readings, 2,000 Monte Carlo samples |
| `GET /api/vaccines`, `/api/health`, `/api/config` | metadata; `config` returns only the Supabase URL and **publishable** key |
| `/samples/*.csv` | the scenario logs from `data/raw/` |
| `/api/docs` | OpenAPI docs for the endpoints above |

The full REST API in `api/main.py` (batch, async jobs, DHIS2) is **not** exposed here: it has no authentication and accepts very large requests ([#76](https://github.com/Santhosh-zeta/ColdGuard/issues/76)). The Streamlit app (`web_app/`) needs a long-running server and is not deployed on Vercel.

Nothing about an uploaded log is stored or logged by the server. Signed-in users can save the analysis *summary* to their own history in Supabase from the browser; see [DATABASE.md](DATABASE.md).

## How Vercel builds it

- `pyproject.toml` → `[tool.vercel] entrypoint = "vercel_app:app"`.
- Vercel installs the core dependencies plus the `vercel` dependency group (FastAPI, Pydantic).
- `.vercelignore` drops `requirements.txt` (it pulls every extra, including Streamlit and Jupyter) and the folders the site doesn't need.

## Environment variables (Vercel project settings)

| Name | Value |
|---|---|
| `SUPABASE_URL` | the shared project's URL |
| `SUPABASE_PUBLISHABLE_KEY` | publishable key only, never the secret / service_role key |
| `SUPABASE_SCHEMA` | `coldguard` |

Sign-in links redirect to `https://<domain>/auth/callback`. That URL must be in the Supabase project's redirect allow list (added by the maintainer; the list is shared with other apps, so add to it, never replace it).

## Run it locally

```bash
pip install -e ".[api]"
uvicorn vercel_app:app --reload
```
