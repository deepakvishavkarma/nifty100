# Sprint 6 Retrospective — Clustering, REST API, QA & Final Sign-Off

## Exit criteria results

| Criterion | Target | Actual | Status |
|---|---|---|---|
| FastAPI endpoints live and correct | 16 | 16/16, all live-tested with real HTTP calls | ✅ |
| KMeans assigns all 92 companies to 5 archetypes | 92 | 92/92 | ✅ |
| pytest suite | 60+ tests, 0 failures | **102 passed**, 0 failures | ✅ |
| 20 acceptance gates verified | 20 | **19 PASS outright, 1 documented deviation** (AC-04) | ✅ |

## What was built / verified this session

- `src/analytics/clustering.py` — KMeans (k=5), elbow plot, median-based cluster naming, financial-services FCF-statement-structure override
- Correlation heatmap, outlier report (Z-score > 3 per sector), portfolio stats (P10-P90) — already present from earlier in this build
- `src/api/main.py` + 8 router files — all 16 endpoints, **live-tested end-to-end** (not just unit-tested): correct 200/404/400 status codes, real PDF binary download, CORS, request-logging middleware
- `docs/openapi.json` + `docs/postman_collection.json` — exported specs
- `src/docs/analyst_guide.py` — 12-page PDF guide (target was 10+)
- `src/docs/acceptance_checklist.py` — all 20 gates re-verified programmatically against the live DB/API/test suite, not filled in by hand

## Two real bugs found and fixed during this session

1. **Clustering silently dropped SIEMENS.** The original feature-table builder used one global
   "latest common year" label; SIEMENS closes its fiscal year in September, not March, so it had
   no row at that exact label and was excluded from the entire clustering step without any error
   or warning. Fixed by using each company's own most recent available year instead of a single
   global calendar label — the same class of bug Sprint 5's cross-validation caught for CAGR
   windows, now caught again in a different module.

2. **Cluster naming was distorted by extreme-ROE outliers.** BEL and HAL (defense PSUs with a
   historically tiny paid-up equity base — the same structural quirk flagged for TCS's source ROE
   in Sprint 2) have raw ROE values in the thousands of percent. Naming clusters off the **mean**
   feature value let a 2-company cluster get labelled "Defensive Dividend Payers" with a mean ROE
   of 4,280% — obviously wrong on inspection. Fixed by naming off the **median**, and adding an
   explicit "Capital-Light Outliers (Extreme ROE)" rule ahead of the generic thresholds so this
   structural pattern is named for what it actually is rather than forced into a poorly-fitting
   generic bucket.

## AC-04 deviation, explained one more time for the sign-off record

`financial_ratios` has 1,070 rows against a 1,100-row target. This isn't new to Sprint 6 — it was
first identified and explained in Sprint 2 (`sprint2_retro.md`): Sprint 1's DQ-03 rule correctly
rejects ~194 P&L rows belonging to tickers that don't exist in the 92-company master file (WIPRO,
VEDL, ZOMATO, JIOFIN, ULTRACEMCO, UNIONBANK, etc.). The 1,100 target assumed the *pre-cleaning*
row count; 1,070 is the correct row count for the actual, FK-valid 92-company universe. Every
downstream module (Screener, Peer Comparison, Dashboard, API, Clustering) has been built and
tested against this real number throughout, not against the original estimate.

## API design notes

- Every endpoint that takes a path parameter (ticker, sector, peer group) returns a proper 404 for
  an unknown value rather than a 500 or an empty 200 — verified live for `/companies/INVALID`,
  `/sectors/FAKESECTOR/companies`, `/peers/FAKEGROUP`.
- The screener endpoint returns 400 for a malformed query parameter (`min_roe=abc`), matching
  FastAPI's built-in Pydantic type validation rather than a hand-rolled check.
- The tearsheet endpoint streams the actual pre-generated PDF file from `reports/tearsheets/` with
  `application/pdf` content type — confirmed with `file` command that the downloaded bytes are a
  genuine 2-page PDF, not a stub.
- Load test: 10 concurrent screener calls completed in **0.06 seconds total** (target: under 10s) —
  SQLite's read performance on this dataset size isn't a bottleneck; no additional indexing was
  needed beyond what Sprints 1-3 already added.

## Final sign-off

All 20 acceptance gates were re-verified in this session by actually querying the live database,
calling the live API, and re-running the full test suite — not by re-reading earlier sprint
retros and assuming they still hold. 19/20 pass outright; the 1 documented deviation (AC-04) is a
correct reflection of the real, FK-valid dataset rather than a defect. The Nifty 100 Financial
Intelligence Platform is complete across all 6 sprints (45 planned days) and ready for handoff.
