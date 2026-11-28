# Frontend Contract Fixes — WP4 handoff for Phase C

Source of truth: the Django backend (`backend/`), verified by the contract tests in
`laboratory/tests.py::LabSampleContractTests` and
`reports/tests.py::{ReportsUrlContractTests, ManagementReviewContractTests}`.
All lists below return **plain arrays** (no DRF pagination is configured).

WP4 changed **no frontend files**. Everything under "Pending for Phase C" is still to do.

---

## 1. Backend fixes already completed (do NOT ask the backend for these again)

| # | Area | Fix |
|---|------|-----|
| B1 | Management Review | `GET /api/v1/reports/management-review/` now returns `period_start`, `period_end` and the 7 nested sections the page needs (`deviations`, `capas`, `audits`, `complaints`, `risks`, `training`, `suppliers`). The legacy `kpis` block is unchanged (the PDF reads it). Accepts `?period_start=YYYY-MM-DD&period_end=YYYY-MM-DD` (400 on bad/inverted dates). |
| B2 | Management Review PDF | `?format=pdf` previously returned **404** (DRF treated `format` as a renderer override). It now returns the PDF. |
| B3 | Lab results | `POST /v1/laboratory/samples/:id/results/` previously **400'd** with `entered_by: required`. `entered_by` is now set server-side. Result objects now also contain `test_request` (id) and `parameter` (the test name). |
| B4 | Lab samples | `POST /v1/laboratory/samples/` no longer requires `received_by`; it defaults to the logged-in user. |

---

## 2. Pending for Phase C (frontend changes)

### 2.1 Reports — missing `/v1/` prefix  (`src/services/reports.service.ts`)

Backend mount: `config/urls.py` → `api/v1/reports/`. There is **no** `/api/reports/...` route (tested → 404).
`api` already prefixes `/api`; only `getSPC` is correct today.

| Method | Current path | Correct path |
|---|---|---|
| `getManagementReview` | `/reports/management-review/` | `/v1/reports/management-review/` |
| `exportManagementReview` | `/reports/management-review/` | `/v1/reports/management-review/` (`format=pdf`; works now, see B2) |
| `getAPQR` | `/reports/apqr/${id}/` | `/v1/reports/apqr/${id}/` |
| `exportAPQR` | `/reports/apqr/${id}/export/` | `/v1/reports/apqr/${id}/export/` |
| `generateAPQR` | `/reports/apqr/generate/` | `/v1/reports/apqr/generate/` |
| `listAPQR` | `/reports/apqr/` | **no backend route exists** (see 2.2 / Remaining Issues) |
| `exportAuditTrail` | `/audit-trail/` | `/v1/audit-trail/` (mounted at `api/v1/audit-trail/`; not under reports but same bug) |

Also remove the "left untouched / out of scope" comment above `getSPC` once fixed.

### 2.2 APQR shape (`reports.service.ts`, `APQRDetailPage.tsx`)

Backend `APQRReportSerializer` returns:
`id, product, period_start, period_end, status, status_display, generated_at, approved_by, content`.

* `APQRReport` interface: rename `product_name` → `product`; drop `report_number`, `product_code`,
  `batch_count`, `oos_count`, `created_at` (no such fields) — use `generated_at`, `status_display`,
  and read counts from `content` (`content.deviations.total`, `content.capas.total/closed`,
  `content.oos.total`, `content.complaints.total`, `content.product_summary`, `content.recommendations[]`).
* `generateAPQR` payload must be `{ product: string, year: number }` (backend derives Jan 1–Dec 31).
  Today it sends `product_name, product_code, period_start, period_end` → 400. Requires role Admin / QA Head / QA Manager (else 403 `{error}`).

### 2.3 Management Review KPIs (`reports.service.ts`, `ManagementReviewPage.tsx`)

**Old frontend expectation == new backend response for the nested sections**, so the interface
`ManagementReviewKPIs` only needs these edits:

* `deviations.overdue` → `number | null` (Deviation has no due date; backend returns `null`, not a fake 0). Render "—" for null.
* `training.compliance_rate` → `number | null` (percent 0–100, 1 dp; `null` when there are no assignments in the period).
* Add the legacy block if useful: `kpis: { open_capas, overdue_complaints, open_oos, open_findings, expiring_suppliers, open_ncs }` (all `number`).
* `suppliers` section is returned but the page renders no card for it yet (optional).
* Pass `period_start` / `period_end` to `getManagementReview()` if a period picker is added; defaults are Jan 1 → today.

Semantics (so labels are honest):
* `*.total` = created/received (training: due) **within the period**.
* `open`, `overdue`, `critical`, `high`, `expiring_soon` = **current snapshot as of today**, not period-limited.
* `complaints.critical` / `.overdue` count only non-closed complaints; `risks.critical/high` count non-closed risks by RPN band (≥75 Critical, 50–74 High).
* `suppliers.expiring_soon` = qualified suppliers whose expiry is ≤ today+30d (already-expired included).

Old vs new (abridged):
```jsonc
// OLD backend (what the page actually received → every kpis.deviations.total threw)
{ "kpis": { "open_capas": 2, "overdue_complaints": 1, "open_oos": 0,
            "open_findings": 2, "expiring_suppliers": 1, "open_ncs": 0 } }

// NEW backend
{ "kpis": { …same… },
  "period_start": "2026-01-01", "period_end": "2026-11-28",
  "deviations": { "total": 2, "open": 1, "overdue": null },
  "capas":      { "total": 3, "open": 2, "overdue": 1 },
  "audits":     { "total": 1, "open_findings": 2, "critical_findings": 1 },
  "complaints": { "total": 2, "critical": 1, "overdue": 1 },
  "risks":      { "total": 3, "critical": 1, "high": 1 },
  "training":   { "total_assignments": 2, "overdue": 1, "compliance_rate": 50.0 },
  "suppliers":  { "total": 2, "expiring_soon": 1 } }
```

### 2.4 Laboratory (`src/services/laboratory.service.ts`, `LaboratoryListPage.tsx`, `SampleDetailPage.tsx`)

Paths already use `/v1/laboratory/...` — no URL change. The **field names** are wrong.
Backend names are canonical (they match the model, the COA PDF and OOS flow); rename on the frontend.

**Sample** (`GET/POST /v1/laboratory/samples/`)
```jsonc
{ "id": "uuid", "sample_number": "…", "product": "…", "batch_lot": "…",
  "sample_type": "raw_material|finished|…", "sample_type_display": "…",
  "received_date": "YYYY-MM-DD", "received_by": 1, "status": "…", "status_display": "…",
  "created_at": "…", "updated_at": "…", "test_requests": [ TestRequest ] }
```
| Frontend today | Backend | Action |
|---|---|---|
| `product_name` | `product` | rename (interface, list column `field`, detail page ×3) |
| `batch_number` | `batch_lot` | rename (interface, list column, detail page) |
| `expiry_date` | — does not exist | remove the field and the "Expiry Date" row (no model field; not invented) |
| — | `sample_type_display`, `status_display`, `received_by`, `test_requests` | add to interface; show `status_display` in chips |

`createSample` must POST `product`, `batch_lot`, `sample_type`, `received_date` (the old names → 400). `received_by` optional.

**TestRequest** (`/v1/laboratory/test-requests/`)
```jsonc
{ "id": "uuid", "sample": "<sample uuid>", "test_name": "Assay", "method": "HPLC-01",
  "assigned_analyst": 1, "due_date": "YYYY-MM-DD|null", "status": "pending|in_progress|completed",
  "status_display": "…", "result": TestResult | null }
```
| Frontend today | Backend | Action |
|---|---|---|
| `request_number` | — does not exist | remove; list column "Request #" → use `test_name` (or show a short id) |
| `assigned_to` | `assigned_analyst` (user id) | rename |
| `sample_detail` | — does not exist | remove; join client-side from the sample list if needed |
| `results?: TestResult[]` | `result: TestResult \| null` (one-to-one) | drop `results`; keep `result`. Simplify `SampleDetailPage` lines using `t.results \|\| …` to `t.result ? [t.result] : []`, and `pendingTests` to `!t.result` |
| `method`, `status_display` | present | add `method` to interface |

**TestResult** (nested in `result`, and returned by `POST …/samples/:id/results/`)
```jsonc
{ "id": "uuid", "test_request": "<uuid>", "parameter": "Assay", "result_value": "101.5000",
  "unit": "%", "specification_lower": "95.0000|null", "specification_upper": "105.0000|null",
  "pass_fail": "pass|fail", "entered_by": 1, "entered_at": "ISO datetime" }
```
* `result_value`, `specification_*` are **decimal strings**, not numbers.
* `parameter` is now supplied by the backend (= test name) — the table column works as-is.
* `specification` (string) does **not** exist: compose it as ``${specification_lower} – ${specification_upper} ${unit}`` (null-safe) in `SampleDetailPage`.
* `oos_triggered` is **not** a field on the result — it lives on the *enter-result response* only. Remove it from `TestResult`.
* `pass_fail` is `"pass" | "fail"` only (remove `"inconclusive"`).

**enterResult** response — already matches `EnterResultResponse`:
`{ result, pass_fail, oos_triggered: boolean, oos_id: string|null }` (201). Request body may also carry
`specification_lower` / `specification_upper` (optional decimals).

---

## 3. Verification
Run `python manage.py test laboratory reports` (34 tests, all pass). Full suite: 299 tests, OK.
