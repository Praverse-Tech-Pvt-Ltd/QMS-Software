# OCR quality findings and the knowledge-build plan (Pratham lane)

Status: findings from the probe run of 29 Nov 2026. Numbers come from a sample, not the whole corpus, and the
quality score is a proxy (see "How we measured"). Nothing here has been run against the existing database yet.

## 1. What we found

Sample: 130 documents, 427 pages, stratified by collection (483, warning letters, guidance, devices).

| Question | Result |
|---|---|
| Are scanned 483 pages (no text layer) OCR'd well by Tesseract 5.4? | Mostly yes. Mean confidence ~90%, vocabulary-hit proxy ~0.88. 22 of 166 scanned pages scored below 0.8. |
| Do image clean-up steps (deskew, denoise, adaptive threshold, 400 dpi) help? | No. They did not beat plain 300 dpi, `--psm 6`. Do not add them. |
| Is the text that already sits inside the PDFs reliable? | **No, for a specific set of files.** 18 of 197 native-text 483 pages scored below 0.7. |
| Does a fresh Tesseract pass fix those pages? | **Yes.** On the 52 weakest native pages, re-OCR scored better on 41, about equal on 10, worse on 1. Median gain +0.08. The worst case went from 0.18 to 0.83 (McNeil Healthcare, 2010, 10 pages). |
| What is still bad after re-OCR? | 10 of 52 pages stay below 0.7 (for example Novast 2023 p2, SCA 2018 p7, Zicam 2005 p22). These need a different method. |

Reading the failures: the bad text is an old OCR layer baked into the PDF by whoever scanned it, with garbage such as
`n~r"Nnll~"'1' Ol>�Illi,\l�rt!` where the page says "DEPARTMENT OF HEALTH AND HUMAN SERVICES". The existing database
used the PyMuPDF text layer for 6,428 documents, so it inherited that garbage. That is the most likely source of
"the OCR quality is very bad". It is not Tesseract being weak; it is trusting a bad layer.

## 2. Decision: how the pipeline reads a page

1. Extract the text layer. Score it (vocabulary hit rate, share of non-letters, word-length distribution).
2. If the score is at least 0.85, keep the layer. `text_status = ok`.
3. Otherwise render at 300 dpi and run Tesseract `--psm 6` (and `--psm 3` for pages that look like forms).
   Keep whichever scores higher. `text_status = ocr`.
4. If the best score is still below 0.70, mark the page `poor_scan`. Those pages are:
   - excluded from every statistic (counted and shown as "not readable", never as zero);
   - queued for a vision-model read plus a human spot-check on a sample.
5. The per-page score and the method used are written to `quality_flags.jsonl` in the bundle (contract 1 already has
   `poor_scan` and `ocr_used`).

The score is a proxy, so before trusting the 0.85 and 0.70 thresholds we need R1: a person reads about 40 pages
across the score range and tells us where "good enough to extract an observation from" really starts.

## 3. Build knowledge without depending on OCR

Most of the knowledge the product needs does not have to come out of scanned 483s. Ordered by reliability:

| Tier | Source | What it gives us | OCR risk |
|---|---|---|---|
| A | CFR text, FDA guidance, checklist and Top-20 documents (digital) | Requirement text, system mapping, citation wording | None |
| A | FOI inspection and citation CSV/XLSX, FY frequency workbooks, PACA workbooks | Firm, FEI, date, CFR cited per inspection; counts by CFR and fiscal year | None (structured) |
| B | 483 and Warning Letter PDFs with a good text layer | Observation wording, firm context | Low |
| C | 483 PDFs re-OCR'd by us | Same, for the weak pages | Medium, gated by section 2 |
| D | Pages still `poor_scan` | Nothing until a person or vision model reads them | High |

How the tiers combine:

- **Cross-validation.** FOI citation rows tell us which CFR sections were cited at a given inspection. When our OCR
  of a 483 extracts a CFR reference, we check it against the FOI row for the same firm and date. Agreement raises
  confidence; disagreement flags the document for review. This gives a measured CFR-extraction accuracy that
  does not depend on a hand-labelled sample alone.
- **Knowledge packs (K1 to K8)** are drafted from tier A only, then reviewed by an expert (R-sessions). 483 text is
  used as an example source, never as the authority.
- **Retrieval** (A2) indexes tier A and B first. Tier C is added once it passes the gate.

## 4. A finding that changes one Part 2 rule

The FOI inspection file lists all inspections, with a 483-issued Y/N flag, not just cited ones. For roughly
2018 to 2025 it gives a denominator (about 43.7k drug inspections in one file, around 36% with a 483).

Part 2 currently says the corpus is cited-only and nothing may present a probability. That is still true for the
483 and Warning Letter PDF corpus. It is **not** true for the FOI data, so the rule needs a narrower wording:

- A rate such as "share of inspections ending in a 483" is allowed from FOI data, only with `basis` stating the
  years, the product centre, and that it is FOI-reported inspections.
- It must never be shown as a prediction for a given site. It is a base rate for the period.
- Years outside the FOI coverage are "not held", not zero.

2016 and 2017 coverage and the inspection-to-citation linkage are not yet checked.

## 5. Next steps

| # | Step | Needs |
|---|---|---|
| 1 | Run the section 2 pipeline on the whole raw folder, writing per-page scores | Local compute only. Duration not measured yet; run it in the background and report. |
| 2 | R1: person reads ~40 pages to set thresholds | A reviewer, about 2 hours |
| 3 | Reconcile raw files against the database by SHA-256 (D1) | Database access (below) |
| 4 | Load FOI inspections and citations into a staging table, check 2016 to 2017 and the linkage | Local compute only |
| 5 | Build the CFR cross-validation report | Steps 1 and 4 |
| 6 | Amend Part 2 (section 4 above, OCR rule, risks) and rebuild the PDF | Your go-ahead |

## 6. Database access

Wanted, read-only, and only for step 3 and for pulling what is already extracted. Two ways, either is fine:

- **Preferred:** a restored copy of the database on a machine we control, a `nexgen_ro` login with SELECT only
  (SQL is in the inventory file, section 6.2), and the connection string supplied through the environment variable
  `NEXGEN_INVENTORY_DB_URL`. No password is pasted into chat or committed.
- **Minimum:** an export of `source_documents` with `relative_path`, `sha256`, `source_type`, `parse_status`.

## How we measured

Vocabulary-hit proxy: the share of tokens of three or more letters that appear in a vocabulary built from clean
native text in the same corpus. It rewards ordinary pharma English and punishes garbage, but it also penalises pages
full of product names, numbers or tables, so it can understate quality on those. Tesseract mean word confidence was
recorded alongside. Probe code: `tools/corpus/ocr_probe.py`. Outputs live outside the repository in
`D:\icretegy - docs\ipharma ai\corpus-releases\ocr-probe\` (`pages.jsonl`, `native_reocr.json`, `thumbs/`).
