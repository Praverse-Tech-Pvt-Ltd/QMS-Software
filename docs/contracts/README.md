# Contracts between the data/AI lane (Pratham) and the platform lane (Hetal)

Frozen at M0 (Mon 30 Nov 2026). Summary in `BACKEND_BUILD_GUIDE_PART2.pdf`, section 10.

| # | Contract | Spec | Producer | Consumer |
|---|---|---|---|---|
| 1 | Corpus bundle v1.0 | `corpus_bundle_v1.schema.json` | Pratham | Hetal (`import_483_corpus`) |
| 2 | Content pack v1.0 | `content_pack_v1.schema.json` | Pratham | Hetal (pack loader, API `review_status`) |
| 3 | AI seams | `backend/shared/ai/seams.py` (Part 1, section 7) | both | both |

## How a contract changes

1. Open a PR that touches only `docs/contracts/` (and the schema), and bump the version.
2. Both owners approve (see `.github/CODEOWNERS`).
3. Each side updates its own code in its own PR. Nobody changes a contract inside a feature PR.

Versioning: a new optional field is a minor bump; anything else is a major bump.

## Contract 1 rules (corpus bundle)

- A bundle is a folder, never in git, moved on an encrypted drive. It is immutable once released.
- Files: `manifest.json`, `documents.jsonl`, `observations.jsonl`, `firms.jsonl`, `coverage.json`,
  `quality_flags.jsonl`, `CHANGELOG.md`. Each JSONL line is validated against the matching `$defs` entry.
- `manifest.json` lists the SHA-256 of every other file. The importer rejects a bundle whose checksum fails.
- `doc_id` is stable between releases, so a re-import updates instead of duplicating.
- `observations.cfr_refs` may be empty and `observations.system` may be `null` ("unclassified").
  The importer must accept both and must never invent a value.
- "Not held is not zero": `coverage.json` states `held`, `partial` or `not_held` per form type, product area and
  year. A `not_held` year has no count at all.
- The 483 / Warning Letter corpus is cited-only (it holds only inspections that ended in a citation). No field, API or
  screen may present a probability of an inspection outcome for a given company.
- One exception: a base rate for a period ("share of FOI-reported drug inspections that ended in a 483") may be shown
  only when it comes from FDA's FOI inspection file, carries `basis` (years, product centre, source), and says
  "not held" for years outside that file's coverage. It is never a per-site prediction.
- `quality_flags.jsonl` records, per document, whether OCR was used and whether pages were `poor_scan`. Poor-scan
  pages are excluded from every statistic and counted as "not readable", never as zero.

## Contract 2 rules (content pack)

- A YAML or JSON file in `backend/knowledge/content/` whose header validates against `content_pack_v1.schema.json`.
- `status` is `draft`, `expert_reviewed` or `approved`. It becomes anything but `draft` only after an expert
  session, which also fills `reviewed_by` and `reviewed_on`.
- The loader refuses a pack without a valid header. The API returns `review_status` with every value taken from a
  pack, and anything not `approved` is shown as "draft - pending expert review".
- A new version never silently replaces an `approved` one: it arrives as `draft` again.

## Contract 3 rules (AI seams)

- `AiResult(text, sources, outcome, prompt_version, meta)` and the five functions in `seams.py`.
- `meta` may carry `basis`, `retrieved_ids`, `latency_ms`, `cost_usd`. `outcome` is `shown` or `no source found`.
- Proposed sixth seam `suggest_root_causes(record) -> AiResult`, added by joint PR when A6 starts.
- Hetal's contract tests check the shape and that one `AiOutputRecord` is written, never the wording.
