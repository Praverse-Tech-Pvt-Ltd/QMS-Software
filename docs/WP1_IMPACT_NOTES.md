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

## Deployment notes / risks
- Migration `batch_records/0003` is schema-only. Existing data already satisfies the new constraints (the old one was stricter). Tested forward, rollback, row counts (`test_migration_0003.py`).
- Legacy rows keep no invented history. Existing `MBRStep` / `BPRStep` / `BatchRelease` rows have **no** history rows; history starts from the first change after deployment. Older history rows with an empty user remain "unknown" (never guessed).
- The middleware change also fills `AuditLog.user` for API calls (previously empty). Adds one extra JWT decode per API request.
- Behaviour changes visible to the frontend: batch records can no longer be created from draft/obsolete MBRs; `status` cannot be written through PUT/PATCH/POST; DELETE on MBR/BPR now soft-deletes or returns 409.
- All docstudio templates and trigger rules remain `expert_reviewed=False` (draft, pending NexGen expert review).

## Test evidence
- Full backend suite: 257 tests, all passing (SQLite). Touched suites (batch_records, docstudio, shared report) also pass on a PostgreSQL test database.
- flake8 clean on touched files (one pre-existing unused import in `batch_records/models.py`).
- Each fix has a test that fails without the change (see commit messages).

## Open items needing a decision (not implemented)
See the questions raised in the session: role matrix and author≠approver (#1), durable ESignature record in `transition()`, expert-review gate on regulated use (#3), "effective" status and revisions/locked content (#5), excursion/hold/correction workflow (#2), regulatory-trigger decision record (#13), PR / push target (#9).
