# WP1 – DocStudio review fixes: impact notes and test evidence

Branch: `fix/wp1-docstudio-review` (local; not pushed, no PR yet). Basis: approved development decisions (18 Nov 2026) and the seven golden rules.
Merge gate (decision #9): PR, technical review by Pratham / designated reviewer, green checks, no direct push to `main`.

## What changed

| # | Change | Rule / approval | Files |
|---|---|---|---|
| 1 | MBR create sets `site` from the server; duplicate check is per site | Rule 6, #4 | `docstudio/views.py`, `docstudio/mbr_generator.py` |
| 2 | Bad input returns 400/422 (not 500): yield, parameters, excluded stages, unknown stage keys, non-object bodies | – | `docstudio/*` |
| 3 | Trigger response carries a `basis` (facts supplied / not supplied / ignored); empty result is not an all-clear | Not held ≠ 0, #13 | `docstudio/regulatory_triggers.py` |
| 4 | MBR unique on (product, version, site) + conditional rule for site-less MBRs | #4 | `batch_records/models.py`, migration 0003 |
| 5 | History on `MBRStep`, `BPRStep`, `BatchRelease` | Rule 2, #8 | `batch_records/models.py`, migration 0003 |
| 6 | History / audit user resolved from the JWT user | Rule 2, #8 | `core/middleware.py` |
| 7 | `status` read-only on MBR and BPR serializers | Rule 3 | `batch_records/serializers.py` |
| 8 | BPR create sets site; MBR must be visible to the user's site | Rules 5, 6 | `batch_records/views.py` |
| 9 | DELETE soft-deletes (draft MBR with no batches / issued BPR only), no more 500 | Rule 1 | `batch_records/views.py` |
| 10 | `BPRStep` deviation link recorded in history | Rule 2 | `batch_records/models.py` |
| 11 | BPR only from an **approved** MBR; source MBR cannot be changed | #6 | `batch_records/views.py`, `serializers.py` |
| 12 | Dispensing stage added to API and sterile templates (approved field list) | #3 | `docstudio/stage_library.py` |
| 13 | Read-only report of approvals with no signature record | #7 | `shared/management/commands/report_unsigned_approvals.py` |
| 14 | `transition()` now stores a durable `ESignature` record (all modules), in one transaction with the status change | Rule 4, #1 | `shared/workflow.py` |
| 15 | Role permissions: Production + QA (QA, QA Executive, QA Manager, QA Head) create/edit; QA roles alone approve/obsolete/release; author (creator or editor) cannot approve the same MBR; Viewer/QC/Warehouse/Admin read-only | #1 | `accounts/permissions.py`, `batch_records/views.py`, `docstudio/views.py` |
| 16 | MBRs made from a docstudio template record the template + version; approval refused until that template version is expert-reviewed | #3 | `batch_records/models.py`, migration 0004, `batch_records/views.py` |
| 17 | Approved/obsolete MBR content and steps locked (model + API 409) | #5 | `batch_records/models.py`, `views.py` |
| 18 | Controlled revisions: `POST /mbr/{id}/revise/` (new draft version linked to the old one, with reason, documented impact assessment, change control); revision needs a change control in Implementation/Closed and QA e-signature to approve; approval obsoletes the replaced version in the same transaction; `GET /mbr/{id}/revisions/` lists every version with its batch records | #5 | `batch_records/*`, migration 0005 |
| 19 | Step editing for draft MBRs and revisions: `GET/POST /mbr/{id}/steps/`, `GET/PUT/PATCH/DELETE /mbr/{id}/steps/{step_id}/`. Draft only (409 once approved/obsolete), Production/QA only, site-scoped, validated (unique step number, non-empty description, critical step requires e-signature); every change is in step history and stamps the MBR (modified_by + history) | #5 | `batch_records/views.py`, `serializers.py` |
| 20 | **Excursions, stage 1 of 3 (#2).** Step-recording API `PATCH /bpr/{id}/steps/{mbr_step_id}/` (in-progress batches only; who/when stamped by the server; a recorded value is never overwritten); numeric `lower_limit`/`upper_limit` on MBR steps (docstudio takes them only from user parameters); automatic `Excursion` record (original value + limits snapshotted and immutable); an open excursion on a **critical** step holds the batch (no further steps, no complete/release); QA (not the recorder) assesses with rationale + e-signature, which clears the hold. The old auto-deviation (never worked, default Major) is removed. | #2 | `batch_records/*`, migration 0006, `docstudio/mbr_generator.py` |
| 21 | **Excursions, stage 2 of 3 (#2).** QA assessment now records QA's own decision: `deviation_required` (true/false, no default) and, when true, a severity Minor/Major/Critical chosen by QA (no default); answers to configurable risk criteria (yes/no/cannot_determine, wording snapshotted per assessment); a DRAFT `quality.Deviation` is raised and linked when required (fixes the old missing `occurrence_date`). Criteria: per-site, maintained by QA Head only (history + soft delete), none ship with the system, flagged `expert_reviewed=False`; if none are configured the assessment is stored as `none_configured`. An assessed excursion cannot be rewritten. | #2 | `batch_records/*`, `accounts/permissions.py`, migration 0007 |
| 22 | **Excursions, stage 3 of 3 (#2).** Documented corrections: `POST /bpr/{id}/steps/{step}/correct/` (new value + reason). `BPRStep.original_value` keeps the first entry for ever and `actual_value` can change only through an applied correction. **Consequential** (QA approval + e-signature mandatory, by someone other than the requester) when the step is critical, records actual manufacturing data (default for every step), changes the limit-check result, or has a recorded excursion; otherwise applied at once with reason, before/after, time and user in the audit trail. QA approves/rejects at `/corrections/{id}/approve|reject/`; approval re-checks the limits and raises a new Excursion if the corrected value is out of limits. Pending corrections block completing/releasing the batch. | #2 | `batch_records/*`, migration 0008 |
| 23 | **Regulatory Affairs role** added to `User.Role` (migration `accounts/0005`, choices only - no table change). `REGULATORY_ROLES` / `is_regulatory()` in `accounts/permissions.py`. It is deliberately outside the authoring, QA and criteria-maintenance role lists: it reads like any signed-in user, cannot author/approve/assess/correct/release, and is still site-scoped. Not self-assignable (registration forces Viewer; roles are set in the Django admin). Its actual powers (confirm/override trigger assessments, #13) are not built yet. | #13 | `accounts/*` |
| 24 | **Regulatory Affairs confirm/override (#13), backend only.** `RegulatoryAssessment` (docstudio migration 0001): `POST /api/v1/docstudio/regulatory-assessments/` runs the draft trigger rules and retains what the engine said (facts, ruleset version, triggers or "no rule matched" with its warning) as an unchangeable snapshot; `/confirm/` and `/override/` are Regulatory Affairs only, need a reason (override also needs the final determination) and an e-signature (ESignature stored, audit entry via `transition()`), and the decision is fixed afterwards. Production/QA/RA may submit; everyone signed in may read; site-scoped; no edit/delete through the API. The stateless `/regulatory-triggers/` endpoint is unchanged and stores nothing. | #13 | `docstudio/*`, migration docstudio/0001 |
| 25 | **Variant identifier (#4).** `MasterBatchRecord.variant` (blank default). Uniqueness is now (product, version, variant, site) with the site-less rule per variant; revisions keep the variant; generic and docstudio create accept it. | #4 | `batch_records/models.py`, migration 0009 |
| 26 | **MBR lifecycle: draft > approved > effective > superseded (#5/#6).** `approved` = QA approval (e-signature, not the author); `effective` = QA Head final approval (e-signature, not the author), server sets `effective_at`; making a revision effective supersedes the version it replaces in the same transaction (audited); at most one effective version per product + variant + site (database constraint); no withdrawal; `superseded` cannot be set by hand. New batches only from the currently **effective** MBR; batches already in progress keep their original MBR and can finish. Existing `approved` MBRs are NOT promoted and cannot start new batches until the QA Head makes them effective; existing `obsolete` MBRs stay obsolete (readable, locked, unusable, no transitions in or out). | #5, #6 | `batch_records/*`, `accounts/permissions.py`, migration 0009 |
| 27 | **E-signature when recording steps.** A step marked `esig_required` needs the recorder's password; the value, the stored `ESignature` (linked to the step, in history) and any excursion are created together, and a wrong or missing password records nothing. | #2, rule 4 | `batch_records/views.py`, `shared/workflow.py` |
| 28 | **No-site users cannot create site records (rule 6).** MBR (generic + docstudio), batch record, risk criterion and regulatory assessment creation return 400 "no site assigned" when the account has no site, via `require_site()` in `shared/site_scoping.py`. Reading is unaffected. | rule 6 | `shared/site_scoping.py`, `batch_records/views.py`, `docstudio/*` |

## Deployment notes / risks
- Migration `batch_records/0003` is schema-only. Existing data already satisfies the new constraints (the old one was stricter). Tested forward, rollback, row counts (`test_migration_0003.py`).
- Legacy rows keep no invented history. Existing `MBRStep` / `BPRStep` / `BatchRelease` rows have **no** history rows; history starts from the first change after deployment. Older history rows with an empty user remain "unknown" (never guessed).
- The middleware change also fills `AuditLog.user` for API calls (previously empty). Adds one extra JWT decode per API request.
- Behaviour changes visible to the frontend: batch records can no longer be created from draft/obsolete MBRs; `status` cannot be written through PUT/PATCH/POST; DELETE on MBR/BPR now soft-deletes or returns 409.
- All docstudio templates and trigger rules remain `expert_reviewed=False` (draft, pending NexGen expert review).

## Test evidence
- Full backend suite: 439 tests, all passing (SQLite). batch_records and docstudio suites (incl. migration forward/rollback) also pass on a PostgreSQL test database.
- flake8 clean on touched files (one pre-existing unused import in `batch_records/models.py`).
- Each fix has a test that fails without the change (see commit messages).

## Interpretation to confirm (item 15)
The approval says "Production and authorized QA create/edit; QA alone approves". The code treats all four QA roles as "authorized QA" and as approvers, and excludes Admin from authoring and approving. The role lists are constants in `accounts/permissions.py` (one-line change). Also applied: only QA roles may release a batch record.

## Notes for items 17-18
- Locks apply at model level (admin, shell, other code) and API level. `QuerySet.update()` / bulk operations bypass model save() and are not blocked.
- Minor edits: every content change to an approved MBR is a revision (confirmed). `ChangeControl` has no site field, so any site user may reference any change control.
- A revision inherits the template provenance of the MBR it replaces; the expert-review gate applies to the first (generated) version only.

- Steps: a draft step can be deleted (history keeps who/when/what it said). MBRStep is not a BaseModel, so rule 1 hard-delete protection does not apply to it; deletion is blocked once the MBR is approved.

## Notes for item 20 (excursions, stage 1)
- Steps without numeric limits are recorded as `not_checked` and reported with `in_range: null`, never as in range. Legacy BPR step rows keep `limit_check = ''` (unknown); no excursions are back-filled.
- The frontend already calls the step endpoint but expects other field names (e.g. `performed_by`); frontend alignment is out of scope for this backend work.

## Notes for item 21 (excursions, stage 2)
- Risk criteria are per site (rule 6) so each plant's QA Head maintains its own; there is no organisation-wide set yet. Criteria never compute a severity.
- The raised Deviation is a draft in the quality module; its further handling (investigation, CAPA) follows that module's workflow. Assessing an excursion clears the batch hold even when a deviation is required (the approvals do not ask for the hold to wait for the deviation).
- Deviation `department` uses the assessor's department, or "Quality Assurance" if empty.

## Notes for item 22 (excursions, stage 3)
- **Interpretation to confirm:** the decision says any change to actual manufacturing data is consequential. Every step therefore defaults to `is_manufacturing_data = true` (consequential); a template author must untick it for a purely administrative step (e.g. operator initials) for its corrections to be non-consequential. Even then, a correction that changes the limit-check result, or touches a step with an excursion, stays consequential.
- Migration 0008 copies each existing step value into `original_value` (no corrections existed before, so the value on record is the original); rows with no value stay empty.
- A correction that brings an out-of-limit value back in range does NOT close the earlier excursion; QA must still assess it.
- Rejecting also needs a signed QA decision and a note. Corrections can be requested while the batch is in progress or completed, not after release.

## Notes for item 23 (Regulatory Affairs role)
- Frontend: role lists are hard-coded in `HeaderActions.tsx`, `PermissionMatrix.tsx` (and the sign-up page posts "Viewer"); they do not know the new role yet. Not changed (backend scope).
- Backend `Role` choices also cover Admin, QA Head, QA Manager, QA Executive, QA, QC, Production, Warehouse, Viewer. A user needs a site for site scoping; assign the new role together with a site.

## Notes for item 24 (regulatory assessments)
- Defaults chosen where the approval was silent (change if wrong): only Regulatory Affairs decides; Production/QA/RA can submit facts; an assessment must supply at least one fact the rules look at; the submitter may also be the decider (no four-eyes rule); an optional link to a change control (which has no site field).
- The ruleset itself is still `expert_reviewed=False` (draft). Every stored assessment carries that flag, so an auditor can see which ruleset version produced it.
- Frontend deliberately not touched.

## Notes for items 25-27 (variant, lifecycle, step signing)
- **Operational step after deploy:** every existing `approved` MBR must be made effective by the QA Head before new batches can start from it (decision: not auto-migrated). Until then `POST /bpr/` returns 400 for them.
- Frontend impact: new MBR statuses (`effective`, `superseded`), the `variant` and `effective_at` fields, and the `esig_password` the step endpoint now expects for e-signed steps. Not changed here.
- Approver separation: the QA Head who gives the final approval may also have given the first approval; only authors are excluded. Add a rule if two different people are wanted.
- A non-consequential correction of an e-signed step is not re-signed by the operator (the earlier signature covers the original value; QA signs consequential ones). Open point for review.
- The old `approved -> obsolete` transition no longer exists. `obsolete` remains only for records stored before.

## Notes for item 28
- Every account that creates MBRs, batch records, criteria or regulatory assessments must have a site assigned (Django admin) before this ships; the two current dev users have none.

## Behaviour changes to note for item 14
Every module using `transition()` now writes an `ESignature` row on e-signature actions. Existing approvals are NOT touched; run `report_unsigned_approvals` to list those with no signature record. `password_hash` holds a digest of the signature manifestation (never the password, nor anything derived from it), unlike the unsalted password SHA-256 some views use.

## Open items needing a decision (not implemented)
excursion/hold/correction workflow (#2); custom product-specific stages; upgrading OSD dispensing to the detailed field list; PR / push target (#9, currently: do not push).
