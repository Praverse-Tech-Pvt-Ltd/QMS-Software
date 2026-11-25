# WP2 — AI Governance Backbone

Branch per PR, each cut from `main`. PR 1 of 3 is models + migration only.

## PR 1 — Models and migration (`feature/wp2-aigovernance-models`)

### What was built
New Django app `aigov` (same shape as `recall/`: apps, models, admin, tests, migrations). No views, serializers, urls, prompts, AI logic or model calls.

- **`AiOutputRecord`** (extends `BaseModel`, so `site` + `created_by`): `user`, `feature`, `model`, `prompt_version`, `input`, `sources` (JSON list), `output`, `outcome` (`shown` | `no source found`), created time (`created_at`). Fully immutable:
  - `save()` raises `ImmutableRecordError` on any existing row (including `update_fields`).
  - `delete()` and `soft_delete()` raise `ImmutableRecordError`.
  - Custom queryset manager blocks `update()`, `bulk_update()`, `delete()` and `update_or_create()`.
  - Admin is read-only (no add, change or delete).
  - `site` defaults to the user's site when not given.
- **`AiReview`** (extends `BaseModel`, with `HistoricalRecords`): FK to `AiOutputRecord` (PROTECT), `decision` (accept / edit / reject), `final_text`, `diff`, `reviewer`. `diff` is computed in `save()` as a unified diff of AI output vs `final_text`; a caller-supplied value is overwritten. Accept fills `final_text` from the output; reject clears it; edit requires it. `site` is copied from the output record; `created_by` mirrors `reviewer`.
- Registered `aigov` in `INSTALLED_APPS` (`config/settings.py`).

### Files touched
- `backend/aigov/__init__.py`, `apps.py`, `models.py`, `admin.py`, `tests.py`
- `backend/aigov/migrations/__init__.py`, `0001_initial.py`
- `backend/config/settings.py` (one line plus comment in `INSTALLED_APPS`)
- `docs/WP2_OVERVIEW.md` (this file)

### Decisions made
- **Placement:** new top-level app `aigov`, not `shared/`. Every module is its own app; `shared/ai` holds algorithms only, no models. (Confirmed with you.)
- **Golden-rule clash resolved as "immutable overrides BaseModel"** (confirmed with you). `BaseModel` offers `soft_delete()`, `is_active` and `modified_by`; `AiOutputRecord` keeps those columns but they are inert and `soft_delete()` is blocked. No `HistoricalRecords` on it, since nothing can change.
- `AiReview` keeps the normal BaseModel behaviour (soft-delete, history) because only `AiOutputRecord` was specified as immutable.
- `outcome` stored values are exactly `shown` and `no source found` (with spaces, as specified).
- `input` and `output` are `TextField`; `sources` is a JSON list.
- Reviewer is set by server code only. There is no API in this PR, so the rule is enforced later: PR 2 serializers must make `reviewer` (and `created_by`) read-only and set them from `request.user`.
- Migration contains only `CreateModel` operations (no RunPython/RunSQL), so it is sqlite-safe. Depends on `accounts.0004_user_site`.
- Branch cut from `main`, not `feature/wp0-foundations` or `demo/company-ai`. `main` has no flake8 config or CI, so flake8 ran with `--max-line-length=100` on `aigov` only.

### Open questions
1. Should a user be allowed several `AiReview`s on one output (current: yes, FK not OneToOne)?
2. `bulk_create` is not blocked (inserts are legal for an append-only table). Raw SQL and direct DB access can still bypass all of this; a DB trigger could be added for production Postgres if auditors want that.
3. `AiReview` has no immutability yet. Should reviews also be append-only?
4. `AiOutputRecord.input` as plain text: should structured inputs be stored as JSON instead?
5. `coverage` is not in `requirements.txt` on `main` (it is on the WP0 branch); I installed it into the local venv only.

### How it was tested
- `python manage.py test`: 206 tests green before the change (on `main`-based branch); 229 green after (23 new).
- New tests in `aigov/tests.py`: cannot edit (save, `update_fields`), cannot delete or soft-delete (instance, queryset, filtered queryset, `update_or_create`, `bulk_update`), admin read-only for both models, `site` set (from user, explicit, null), all fields stored, `no source found` outcome, review stores diff, accept/reject/edit rules, forged diff overwritten.
- `makemigrations --check --dry-run`: no changes detected.
- `coverage report --fail-under=80` for `aigov`: 100% (migrations omitted).
- `flake8 aigov`: clean.
- Not run: Postgres (sqlite only).
