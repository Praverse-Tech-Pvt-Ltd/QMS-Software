# Project Progress

## Phase A (backend only) - frontend baseline notes

Recorded on branch `feature/wp0-foundations`. Frontend files were intentionally left untouched in Phase A.

| Item | Status |
|---|---|
| Frontend lint (`npm run lint`) | Baseline: 141 problems (118 errors, 23 warnings). Pre-existing, untouched. |
| `npm audit` | 7 moderate findings. Untouched (no `npm audit fix`). |
| `npm run build` (`tsc -b && vite build`) | Passes despite the lint errors. Only warning: a chunk larger than 500 kB. |
| `package.json` / `package-lock.json` | Unmodified. A stray lockfile refresh was reverted with `git checkout`. |
| CI | Covers backend tests and flake8 only. `npm run lint` is not in the GitHub Actions workflow. |


## Prompt 2 - WP0 foundations (backend only)

Branch: `feature/wp0-foundations` (branched from `main` at 2a424fc; 6 commits, 96 insertions / 2 deletions, well under the 400-line budget). Not pushed, no PR opened yet.

**Test count:** 206 tests green before WP0, 208 after (2 new tests for `/api/schema/` and `/api/docs/`). Also 208 green with `DATABASE_URL=sqlite:///...`, which is what CI uses.

**Files changed**
- `backend/.env.example`: added `SECRET_KEY=` and `DEBUG=` (names only, no values).
- `backend/.gitignore`, `backend/.coverage`: `.env` already ignored; `.coverage` untracked with `git rm --cached` and ignored.
- `backend/requirements.txt`: added `drf-spectacular`, `flake8` (UTF-8, CRLF kept).
- `backend/config/settings.py`: `drf_spectacular` app, `DEFAULT_SCHEMA_CLASS`, `SPECTACULAR_SETTINGS`. `SECRET_KEY` and `DEBUG` not touched.
- `backend/config/urls.py`: `/api/schema/` and `/api/docs/` declared before the `include()` routes.
- `backend/core/tests.py`: 2 tests for the docs endpoints.
- `backend/.flake8`: new flake8 config (see below).
- `.github/workflows/backend-ci.yml`: new workflow, backend only, no npm.

**Commands run and results**
- `python manage.py test`: 206 OK (start), 208 OK (end).
- `python manage.py makemigrations --check`: No changes detected.
- `flake8 .`: exit 0 with the new `.flake8`.
- `flake8` with defaults (venv and migrations excluded): 1258 violations, 1038 of them E501 at 79 columns.
- `python manage.py spectacular`: about 54 warnings from schema inference on undocumented views (not fixed).

**flake8 choice:** no mass-fix. `max-line-length = 175` (longest existing line is 172), excludes venv/migrations/caches/media, and ignores legacy whitespace and blank-line codes plus F401/F811/F841. Everything else stays enforced.

**Problems found**
- Real bug: `quality/views.py:131` uses `CapaActionSerializer` without importing it, so `POST .../add-action/` on CAPA raises `NameError`. Not fixed in WP0. Suppressed with a per-file `F821` ignore and a TODO in `.flake8`.
- `DATABASES` depends on `DATABASE_URL` and there is no `.env` in CI. The workflow sets `DATABASE_URL=sqlite:///ci.sqlite3` (migrations skip pgvector on non-PostgreSQL).
- `SECRET_KEY` is hardcoded and `DEBUG = True` is hardcoded in `settings.py` (left alone as instructed).
- The workflow has not run on GitHub yet. CI uses Python 3.12 and local is 3.14, so the first CI run is the real check.

**Open questions for Pratham sir**
1. `/api/schema/` and `/api/docs/` are public (`AllowAny`) so the page opens in a browser. Keep that, or require login or `DEBUG` only?
2. Fix the CAPA `add-action` import bug in a small separate PR before WP1?
3. Should CI run against PostgreSQL with pgvector instead of SQLite?

**Next prompt:** WP1.
