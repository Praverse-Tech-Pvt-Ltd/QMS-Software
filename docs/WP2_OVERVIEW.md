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

## PR 2 — Seams and logging (`feature/wp2-aigovernance-seams`)

Stacked on PR 1: PR 1 was not on `main` when this started and the push to origin was refused (403), so this branch is cut from `feature/wp2-aigovernance-models`. Rebase onto `main` once PR 1 is merged.

### Seams (`backend/shared/ai/seams.py`)
`AiResult` dataclass: `text`, `sources` (list of dicts), `outcome`, `prompt_version`, `meta`. Every stub returns `prompt_version='stub-0.1'`, `sources=[]`, `outcome='no source found'` and `meta={'seam', 'stub': True, 'model'}`. Model name comes from `settings.AI_STUB_MODEL`.

| Seam | Input -> output |
|---|---|
| `precedent_search(query, filters)` | query + filters -> similar past records |
| `sop_answer(question, user)` | question + user -> cited answer from SOPs |
| `draft_remark(record, role)` | record + approver role -> remark draft |
| `draft_document(kind, inputs)` | document kind + inputs -> document draft |
| `readiness_narrative(snapshot)` | readiness snapshot -> narrative summary |

No endpoints were added for the seams. Callers come in WP3/6/8.

### Every user-visible stub text
Constants in `seams.py`. `{...}` are filled from the caller's own input; nothing is invented.
1. `precedent_search`: "No source found. Precedent search is not connected yet, so no similar records can be shown."
2. `sop_answer`: "No source found. SOP answering is not connected yet, so no cited answer is available."
3. `draft_remark`: "TEMPLATE, not an AI-written remark. Remark for {role} on record {ref}: the reviewer must write this remark."
4. `draft_document`: "TEMPLATE, not an AI-written draft. Document kind: {kind}. Inputs provided: {provided}. An author must write the content." (`provided` = sorted input key names, or "none")
5. `readiness_narrative`: "TEMPLATE, not an AI-written narrative. Snapshot sections received: {sections}. A reviewer must write the readiness summary." (`sections` = sorted snapshot key names, or "none")

Already existing, not touched: the template remark in `remark_generator._stub_remark` and its fallback `SOP-QA-000` citation (see open questions).

### Logging helper (`backend/aigov/services.py`)
- `log_ai_output(...)` writes exactly one `AiOutputRecord`; outcome defaults to `shown` if sources exist, else `no source found`.
- `log_ai_result(user, feature, input, result)` logs an `AiResult` from a seam.
- `remark_model_label()` picks the model label for `/remark/` from settings.
- Synchronous. No Celery task added, so nothing passes model objects; any future task must take plain JSON ids.
- New settings: `AI_ANTHROPIC_MODEL`, `AI_LOCAL_LLM_MODEL`, `AI_STUB_MODEL`, `AI_RULE_BASED_MODEL`.

### What was wrapped (`backend/shared/views.py`, helpers untouched)
| Endpoint | feature | model label | sources |
|---|---|---|---|
| `POST /api/v1/ai/questionnaire/` | `questionnaire` | `rule-based` | the question tree used |
| `POST /api/v1/ai/remark/` | `remark` | local / anthropic / stub per config | the SOP citation, only if `module` is in `MODULE_SOP_MAP`; otherwise none, outcome `no source found` |
| `POST /api/v1/ai/extract-actions/` | `extract_actions` | `rule-based` | one entry per input remark text |

Response bodies are unchanged. A call that fails validation (400) or raises logs nothing. The log write is not wrapped in try/except: if it fails, the request fails (fail closed).
Also created: empty `backend/shared/ai/eval/questions.json` (`[]`).

### Open questions
1. Remark model label is the first configured tier. If the local LLM fails and the helper silently falls through, the log still says local. Fixing that needs a change inside `generate_remark` (you said wrap only).
2. `remark_generator.py` hard-codes `claude-sonnet-4-6`; the setting default matches but the helper does not read it yet.
3. The helper's fallback citation `SOP-QA-000 QMS General Procedure` for unknown modules is returned to the user unchanged. It is logged as no source, but the user still sees it.
4. `prompt_version` is `unversioned` (remark) and `n/a (rule-based)` for the other two; real versions are for PR 3 or later.
5. Questionnaire/extract-actions are deterministic, so "sources" there is the rule file or the input text, not a citation. Say if you would rather log them as `no source found`.
6. Do you want endpoints for any seam now? None were added.

### How it was tested
- Full suite: 252 tests green (229 before, 23 new). `makemigrations --check`: no changes.
- `aigov/test_wrappers.py`: one record per call for each endpoint, response body equal to the helper's own output (contract check, key sets and types), 400 paths log nothing, unknown-module outcome, model-label priority, helper outcome rules.
- `shared/ai/test_seams.py`: all five seams return a valid `AiResult`, never invent sources, templates say TEMPLATE, model name from settings. No exact AI wording asserted.
- Coverage (`aigov` + `seams.py`): 100%, gate 80%. flake8 clean on new files; the remaining warnings in `shared/views.py` are on lines that were already there.
