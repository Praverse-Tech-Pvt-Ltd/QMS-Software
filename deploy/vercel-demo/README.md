# Review deployment of the real NexGen QMS

This folder builds the Vercel link used for expert reviews. It deploys **the real product**: Hetal's React frontend
and Django backend, in her design, with a database of invented data for a fictional plant ("Demo Pharma Ltd.").
Nothing in `frontend/` or `backend/` is modified; everything specific to the review lives here.

## What gets deployed

| Piece | Where it comes from |
|---|---|
| Frontend | `frontend/` built with `VITE_API_BASE_URL=/api` (same origin, so the refresh cookie works) |
| Backend | tracked files of `backend/`, run as a Python function (`api/index.py`) with the product's own models and views |
| Data | `seed_demo.py` creates the fictional plant, nine users and records in every module through the real models |
| Overlay | `overlay/demo-overlay.js`: one-click demo sign-in and a link to the vision pages |
| Vision pages | the standalone `demo/` app, built under `/vision/` (vision, built so far, roadmap, planned experience) |

## Rebuild and deploy

```
cd backend
DATABASE_URL=sqlite:///<abs>/deploy/vercel-demo/.work/demo.sqlite3 python manage.py migrate
DEMO_PASSWORD=<choose one> DATABASE_URL=...same... python ../deploy/vercel-demo/seed_demo.py
cd ..
DEMO_PASSWORD=<same one> python deploy/vercel-demo/build_package.py
cd deploy/vercel-demo/app && npx vercel deploy --prod --yes
```

`build_package.py` keeps the Vercel project link (`app/.vercel`) across rebuilds. `run_local.py` serves the packaged
function on port 8000 for local testing (it needs a venv with `app/requirements.txt`).
`app/` and `.work/` are gitignored because the package contains the demo password.

## Limits to tell reviewers

- The database is a SQLite file copied to the function's temp disk at cold start. Anything a reviewer creates or
  changes lives only as long as that instance, and a cold start returns to the seeded state. It is a walkthrough,
  not a place to enter real work.
- AI features use the product's own fallbacks (no model key is configured), so they return template text or an honest
  "no source found". That matches the current build; the real AI arrives with the planned work.
- Email, Redis and background workers are not available; tasks run inline.

## Integration gaps found while building this (for the product, not just the demo)

The deployment bridges these so every screen loads. Each should be fixed at the source:

1. **Paths.** The frontend calls `/api/audits/`, `/api/complaints/`, `/api/nc/`, `/api/risks/`, `/api/suppliers/` and
   `/api/knowledge/...`; the backend serves them under `/api/v1/`. Result in the product today: those screens show
   "Failed to load". Bridged in `templates/index.py`.
2. **Field names.** The frontend types for audits, complaints, non-conformance, risks and suppliers read fields the API
   does not send (`product_name`, `title`, `audit_type`, `risk_number`, `qualification_expiry`, ...). Result: blank
   columns. Bridged by `templates/contract_adapter.py`, which adds the names without removing any.
3. **Severity values.** The complaints screen expects `low/medium/high/critical`; the API sends `minor/major/critical`.
4. **Missing endpoints.** `/api/v1/oos/stats/` (the OOS page calls it), `/api/dashboard/kpis/` and
   `/api/dashboard/distribution/` do not exist. The OOS endpoint is added in `templates/demo_urls.py`; the dashboard
   calls fall back to mock data in the frontend.
5. **`SeverityBadge`** was painting every badge the same dark colour in the Obsidian theme (theme chip override beat the
   component's own colours). Fixed in `frontend/src/components/common/SeverityBadge.tsx` (one line, not committed yet).
6. **Create buttons** on the audits, complaints, non-conformance, risks and suppliers screens have no create form yet.
