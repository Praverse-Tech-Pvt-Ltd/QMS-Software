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

## Part 3 — Review API, consolidated on `feature/wp2-aigovernance-seams`

Per instruction, the rest of WP2 was built on this one branch instead of a third PR branch. Nothing was merged or pushed. Spec sources: `docs/codebase-guide/10_CODING_STANDARDS_AND_KNOWN_ISSUES.md` (Seven Golden Rules), `07_AI_ARCHITECTURE.md` (AI output storage), and blueprint section 6 (AI governance). No separate WP2 spec file exists in the repo, so the gap list below is derived from those.

### Gaps found and closed
| Requirement | Source | Status |
|---|---|---|
| AI output stored as a record (prompt version, model, sources, output, reviewer action) | Blueprint 6, Rule 7 | Done in PR 1/2 |
| "No source found" shown, never invented | Blueprint 6, Rule 7 | Done (seams; remark log) |
| Human decision recorded with e-signature and audit trail | Blueprint 6, Rules 4/5 | **New**: review endpoint |
| Draft vs signed text diff kept | Blueprint 6 (ALCOA+) | Done (PR 1); now reachable via API |
| Server sets "who" and site | Rules 5/6 | **New**: reviewer, created_by, site never read from the client |
| Site isolation on every ViewSet | Rule 6 | **New**: `SiteScopedQuerysetMixin` on both viewsets |
| Nothing bypasses human review | Rule 7 | **New**: every output exposes `review_status` (`pending` until a QA reviewer decides); no endpoint lets AI write a decision |

### Endpoints (`/api/v1/aigov/`, all require login)
| Method and path | Purpose | Notes |
|---|---|---|
| `GET outputs/` | List AI output records | Filters `feature`, `outcome`, `site` (admin). QA staff: whole site. Others: own outputs only. |
| `GET outputs/{id}/` | One record | Adds `review_status`, `review_count`. Other site or other user's: 404. |
| `POST outputs/{id}/review/` | Record a decision | Body: `decision` (accept/edit/reject), `final_text` (required for edit), `esig_password`. 201 on success, 400 bad input or wrong password, 403 non-QA, 404 not visible. Writes an `AuditLog` entry. |
| `GET outputs/{id}/reviews/` | Reviews for one output | |
| `GET reviews/`, `GET reviews/{id}/` | Review list and detail | Read-only. |

PUT, PATCH, DELETE and POST on the collections return 405. Output records are immutable; reviews can only be created through the review action. `extend_schema` annotations are in place; schema generation itself comes from WP0 (`drf_spectacular` is not enabled on this branch), so the OpenAPI output was not generated or checked here.

### Files
New: `aigov/serializers.py`, `views.py`, `urls.py`, `test_api.py`. Modified: `config/urls.py` (one route), this file.
No new migration (models unchanged). `makemigrations --check`: no changes.

### Decisions and assumptions (please confirm)
1. **E-signature on every review decision**, from blueprint 6 ("E-sign + audit trail on every human decision"). Uses `verify_esignature`; the existing `transition()` flow is not involved because a review is not a status change. No `ESignature` row is created (nothing else in the code creates one); the `AuditLog` entry records who, what and when.
2. **Who may review: QA staff** (`QA_STAFF_ROLES`, same list `action-items` uses). The spec does not name the roles. Not enforced: the reviewer being a different person from the output's requester.
3. **Several reviews per output are allowed**; `review_status` is the latest decision.
4. **Visibility:** non-QA users see only outputs they triggered, and reviews of those.
5. Output records with `site = NULL` (user without a site) are visible only to Admins, as with every other site-scoped model.
6. Reviews are not soft-deletable through the API (no destroy). Rule 1 says use soft delete; no requirement for it was found, so none was built.

### Open questions: resolved
1. **Remark model label / hard-coded model:** decided to leave the helper untouched. Known limitation: if the local LLM fails and the helper silently falls through, the log still names the first configured tier; `generate_remark` still hard-codes `claude-sonnet-4-6`.
2. **`SOP-QA-000` fallback citation:** removed from what the user sees. For a module not in `MODULE_SOP_MAP`, `/ai/remark/` now returns `sop_citations: []` (same keys and types). Done in the view, not the helper, so the generated `remark_draft` text still mentions "QMS General Procedure (SOP-QA-000)". That text lives inside the helper's template; cleaning it needs a helper edit.
3. **Rule-based features** (`questionnaire`, `extract_actions`) keep outcome `shown`.
4. **`X-AI-Output-Id` header** added to every successful response of the three wrapped endpoints (body unchanged), exposed to browsers via `CORS_EXPOSE_HEADERS`. The frontend can use it to open `GET /api/v1/aigov/outputs/{id}/` and post a review.

### Still open
- Rule 7's example names an `AIInteraction` model; `AiOutputRecord` plays that role here.
- Frontend not built (backend only).
- Decisions 1 to 6 above (e-sign on every decision, QA-only reviewers, multiple reviews, visibility) still need your confirmation.

### Tests (this part)
`aigov/test_api.py`, 22 tests: authentication, site isolation (list and detail), per-user visibility, admin site filter, 405 on write or delete, review created with server-side reviewer/site/diff (client-sent values ignored), accept/edit/reject, latest-decision status, e-sign missing/wrong, validation errors, non-QA 403, cross-site 404, audit log entries, output unchanged, review history row, end-to-end from `/ai/remark/` to pending review.
Header, empty-citation and header-to-review tests added (3 more): 277 passed in the full suite. Coverage `aigov` + `seams.py`: 100% (gate 80%). flake8 (max 100) clean on `aigov` and seams; only warning in touched files is the missing newline at the end of `config/urls.py`, which was already missing.
