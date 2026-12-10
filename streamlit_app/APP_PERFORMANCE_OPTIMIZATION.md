# Executive Summary

The observatory spends substantially less time recomputing unchanged procurement
data when users open views or change filters. The largest verified improvement
comes from removing repeated supplier aggregation from every full application
rerun, not from simplifying the dashboard or changing its calculations.

- Median server-side route latency fell **80.9% for Montes de Oca** and **90.8%
  for San José**, measured across all 18 leaf views.
- San José's duration view fell from **14.459 to 1.533 seconds** on warm reruns.
- Observed warm browser navigation improved **28.9–54.4%** on the three repeated
  journeys tested.
- **128 tests passed.** Metrics, displayed table values, and complete Plotly
  specifications matched the baseline on **all 36 institution/view combinations**.
- **Fully rendered cold browser startup did not improve in the final trial:
  7.918 seconds before versus 10.633 seconds after.** This remains an unresolved
  performance limitation; the server-side gains must not be represented as an
  equivalent improvement in browser startup, FCP, or TTI.

Changes preserve pages, filters, navigation, exports, assistant scope, business
rules, date interpretation, and access behavior. No dependency, data snapshot,
authentication rule, or ingestion workflow was changed. The performance
measurements below are local results, **not production performance benchmarks**.

**Release update — November 7, 2026:** implementation commit
[`5626aa7`](https://github.com/muribe12/sicop-adjudicaciones-dashboard/commit/5626aa7d41f47f0a370d0a574fcda35042e419bf)
was pushed to `main`, triggering the documented Streamlit Cloud automatic
deployment. The [live dashboard](https://sicop-adjudicaciones-dashboard-v6gzykauvfgijxeucff2yd.streamlit.app/)
opened all 18 leaf views with initialized charts and without runtime/source
errors. Hosted institution switching was not confirmed: the automated check
could not operate the collapsed sidebar. CSV/drill-through release checks remain
pending manual confirmation. The hosting service's exact deployed commit was
not exposed by the public checks; no production performance improvement is claimed.

Primary evidence: [application](streamlit_app.py),
[timeline calculations](timeline_analysis.py),
[performance regressions](test_performance.py), and
[existing navigation/browser validator](validate_dashboard_layout.py).

# Performance Baseline

## Scope and execution path

The original source baseline is commit `b2806d2`, with 104 tracked files,
32 Python files, 12 test modules, and 64 data files. Analysis covered the
application, helper modules, extractors, tests, documentation, dependency
manifest, configuration, and snapshot schemas. The
[application playbook](APP_PLAYBOOK_GUIDE.md) provides the broader repository map.

This is a **Python/Streamlit application**, not a custom JavaScript SPA or a
Power BI semantic model. Plotly creates charts; Pandas/PyArrow read and transform
local snapshots. There is no application-defined database backend or
authentication initialization in the browsing path. Public-source HTTP extraction
runs separately.

```mermaid
flowchart TD
    A[Browser loads Streamlit frontend] --> B[WebSocket session and script execution]
    B --> C[Imports, page configuration, theme and shared UI setup]
    C --> D[Institution selection and local snapshot loading]
    D --> E[Procurement joins, supplier aggregation and classification]
    E --> F[CGR year coverage and shared filters]
    F --> G[Live filtered summaries and assistant context]
    G --> H[Active main tab and analytical subtab]
    H --> I[Tables, exports and Plotly chart specifications]
    I --> J[Browser mounts controls and initializes charts]
```

The cache improvements apply to D/E and deterministic duration calculations.
They do not eliminate frontend downloads, Python imports, live summaries,
serialization, or chart initialization.

| Area inspected | Confirmed behavior and evidence |
|---|---|
| Bootstrap/framework | One main Streamlit script with supporting modules; [application](streamlit_app.py), [requirements](requirements.txt) |
| Routing | Eight main tabs and 18 leaf routes. Existing native tab state already limits rendering to the active main/analytical view; [application](streamlit_app.py), [routes](validate_dashboard_layout.py) |
| State | Institution/shared filters and explicit local controls in `st.session_state`; page-local assistant publication; [application](streamlit_app.py), [assistant UI](dashboard_assistant_ui.py) |
| Browsing data access | Institution Parquet families, CGR aggregates/detail, and legal snapshots. Existing raw/CGR/legal loaders cache reads; [application](streamlit_app.py), [CGR view](cgr_budget_view.py), [presentation/data helper](dashboard_presentation.py) |
| Network/API/database | Streamlit frontend assets and session messages during browsing; no public-source query or SQL/database round-trip is required to open a dashboard view. Extraction is separate; [refresh utility](refresh_data.py), [workflow](.github/workflows/refresh-data.yml) |
| Shared initialization | Procurement preparation, coverage, filtering, supplier reconciliation, and executive summaries ran before selecting a view, including Glosario; [application](streamlit_app.py) |
| Assets/CSS/dependencies | Streamlit supplies the frontend bundle; no repository JS/TS build configuration was identified. Custom CSS and a 373-byte footer SVG are not demonstrated bottlenecks merely because the script is large; [theme](.streamlit/config.toml), [logo](assets/fa_logo.svg), [requirements](requirements.txt) |

## Measurement method

Measurements were collected on Windows using Python **3.14.4**, Streamlit
**1.58.0**, Pandas **3.0.3**, Plotly **6.8.0**, and Edge **156.0.4314.58**.
No packages were installed for this work.

**Server-side workload**

- Streamlit AppTest with the existing
  [native-tab event helper](test_dashboard_assistant_app.py).
- All 18 routes from the [browser validator](validate_dashboard_layout.py),
  for default Montes de Oca and the larger San José snapshot.
- A cache-cold initial application run for each institution, a first visit to
  each route, and three subsequent reruns per route.
- Default shared filters retained; no reduced dataset or removed chart was used.
- Worker-thread cProfile runs for Executive, Glosario, Proveedores, Duración,
  and Adjudicaciones. Profiling a caller thread alone would miss the script work.
- Before/after fingerprints cover metric labels/values/deltas, table shapes,
  columns and serialized values, complete sorted Plotly JSON, and chart byte sizes.

These timings measure **full server-side AppTest execution**, not browser paint
or interaction latency. Cache-cold does not mean a cold operating-system disk
cache. Imported benchmark dependencies are outside the initial AppTest timer.
Initial timings are single samples, unlike the three-sample warm medians.

**Browser workload**

- Local server on loopback, separate task-owned Edge window/profile; existing
  user tabs were not used.
- Final original-code baseline ran in an isolated worktree at `b2806d2`; the
  working application was not reverted. The temporary worktree was removed.
- Fresh server process and cleared HTTP browser cache for startup; identical
  desktop size of 1440 × 900.
- Startup required connected/idle Streamlit, the application header, and **all
  four executive Plotly charts with initialized layout/data**.
- Every leaf view opened; three warm Glosario-to-Executive/Awards/Duration
  journeys were timed. Nested route changes include the required tab transitions.
- Executive mobile smoke test at 390 × 844, plus desktop/mobile screenshots and
  geometry checks.

Preliminary startup samples were discarded because an earlier readiness guard
could accept an empty chart list. The final measurements below use the stricter
four-chart requirement. Browser paint entries were empty, so **FCP was not
measured**. There is no formal TTI or production Lighthouse result.

Raw timing/profile JSON and screenshots were retained outside Git as local
session evidence; the measured results are recorded below. Host scheduling,
Python import costs, frontend downloads, and browser rendering were not fully
isolated from one another. Do not infer a causal explanation for the cold-browser
regression from a single trial.

## Baseline observations

| Measurement | Montes de Oca | San José |
|---|---:|---:|
| Cache-cold initial AppTest | 6.088 s | 8.717 s |
| Median of the 18 warm route medians | 2.447 s | 7.290 s |
| Executive warm rerun | 2.429 s | 7.016 s |
| Duration warm rerun | 4.310 s | 14.459 s |
| Duration first visit | 4.284 s | 15.345 s |
| Glosario warm rerun | 2.274 s | 6.823 s |

Glosario's substantial baseline latency demonstrates that preparing procurement
data before every page was a cross-application issue, not simply a chart issue.

# Bottlenecks Identified

| Priority | Page/Area | Bottleneck | Root Cause | User Impact |
|----------|-----------|------------|------------|-------------|
| CRITICAL | Every full rerun | Shared supplier/preparation work repeated for unchanged snapshots | `prepare_data` was uncached. Four grouped text aggregations repeatedly performed `dropna`, `unique`, sorting, and joining. San José's contract aggregations invoked each supplier lambda 7,450 times per profiled rerun; those two lambdas accounted for about 7.65 s of cumulative profiled work in the Executive sample | Even Glosario took 6.823 s on San José; filters/navigation repeatedly paid the preparation cost |
| HIGH | Duración de Procesos | Repeated scalar date parsing and deterministic cycle/reference calculation | A San José profile recorded 35,033 calls to `parse_date`, 13.004 s cumulative; cycle calculation took 13.170 s. Row-wise reference-status evaluation also repeated for unchanged inputs | 14.459 s warm reruns; 15.345 s first route visit |
| HIGH | Cold browser startup | Platform/bootstrap/render path remains slow | Fully initialized startup still requires Python/script bootstrap and Streamlit/Plotly frontend resources. Final resource-timing sums were about 9.06 MB before and 9.15 MB after. Their separate causal contributions were not isolated | Final cold-browser sample regressed to 10.633 s; no verified browser startup improvement |
| MEDIUM | Chart-heavy views | Significant chart work and client/server readiness gap remain | Duration renders 18 charts for Montes de Oca and 17 for San José; San José's chart specifications total about 3,095 KiB. Existing styling/figure construction, transport and client initialization remain. Specification size is evidence of payload, not proof that all remaining delay is network time | Warm browser journeys remain materially slower than AppTest; charts are still a meaningful next profiling target |
| LOW | Duración de Procesos | Four raw Parquet files reread on every visit | The view loaded awards, contracts, orders and tender detail again despite their presence in cached `tables` | Unnecessary local I/O and allocations; not an external API N+1 problem |
| LOW | Gasto/CGR account comparison | Projected CGR-detail reread remains | The account-comparison path reads projected detail separately. Reusing a global frame blindly could change behavior when aggregates are missing but detail exists | Small remaining duplication; no measured high-impact delay assigned to this read |

Profile timings include instrumentation overhead and must not be added to
unprofiled wall-clock timings. Implementation priorities used both profiles and
the actual route measurements.

# Optimizations Implemented

| Page/Area | Optimization | Files Changed | Expected Impact |
|-----------|--------------|---------------|-----------------|
| All pages/shared preparation | Added `load_prepared_data`, a one-hour `st.cache_data` cache limited to three institution/version combinations | [application](streamlit_app.py) | Avoid repeated joins, supplier grouping, category/account assignment and institution-level anomaly preparation on warm navigation/filter changes |
| Cold institution preparation | Deduplicate and globally sort supplier text pairs before grouped joining; preserve lexical order, separators, empty groups, indexes and dtypes | [application](streamlit_app.py), [regressions](test_performance.py) | Reduce cold aggregation work without changing provider identities or attribution |
| Duration, first visit | Factorize repeated date values and call the existing scalar parser once per distinct non-null value | [timeline helper](timeline_analysis.py), [regressions](test_performance.py) | Reduce repeated parsing while retaining all current formats, date interpretation, nulls, index and dtype behavior |
| Duration, repeat visits | Added version-keyed, one-hour observed-cycle/reference-status cache, limited to three entries | [application](streamlit_app.py) | Avoid repeated date parsing, joins and row-wise status evaluation for unchanged institution snapshots |
| Duration data access | Reuse loaded raw frames; retain explicit errors for missing required snapshots | [application](streamlit_app.py) | Remove four repeated file reads without changing the institutional cycle scope |
| Duration completion | Wire live backlog evaluation to reused tender detail and add a regression for UI-caught processing errors | [application](streamlit_app.py), [regressions](test_performance.py) | Keep the final duration section operational; do not cache current-date backlog ages or alter the existing backlog business rule |
| Maintenance | Document cache dependencies, measurements and limitations | [README](README.md), [playbook](APP_PLAYBOOK_GUIDE.md), this report | Prevent future changes from silently invalidating performance or data-freshness assumptions |

## Cache correctness and memory

Prepared-cache keys include:

1. Institution identifier.
2. Matching institution snapshot filenames and modification nanoseconds.
3. CGR detail/catalog snapshot version.
4. Main application, account-classifier and procurement date-parser code versions.

Observed-cycle keys include institution, institution snapshot version, and
timeline-module modification nanoseconds. Streamlit also hashes the cached
function implementation.

The `_tables` arguments deliberately avoid hashing large already-loaded
DataFrames; **explicit file/code versions must cover every dependency**.
Future contributors must extend those keys whenever another input or external
rule becomes part of the cached calculation. Treat raw loader results as
read-only inputs before calling these functions.

`st.cache_data` returns independent copies. Tests prove that mutating a returned
frame does not contaminate later results, each dependency invalidates prepared
results, capacity eviction works, and preparation failures are not cached as
successful output.

Measured San José deep DataFrame sizes:

| Object group | Approximate size |
|---|---:|
| Five prepared frames combined | 30.76 MiB |
| Raw loaded tables | 31.24 MiB |
| Observed-cycle result | 10.88 MiB |

These are Pandas deep-memory estimates, **not process RSS or serialized-cache
size**; shared values can be counted more than once. The two new three-entry
limits bound retained result combinations, but other existing caches, copies,
figures and concurrent sessions still consume memory. A one-hour cache lifetime
is not the official data-refresh schedule.

# Page-by-Page Assessment

All rows below refer to actual routes in
[the validator](validate_dashboard_layout.py) and their implementation in
[the application](streamlit_app.py), with
[CGR-specific rendering](cgr_budget_view.py) where indicated.
Every route previously paid the uncached shared-preparation cost and now
benefits from the prepared cache. No route or visualization was removed.

| Page/view | What loads or computes | Changes implemented | Remaining opportunities |
|---|---|---|---|
| Resumen Ejecutivo (`executive`) | Filtered summary/rankings, live procurement-status counts, cached legal context, exports and four charts | Prepared cache and faster cold supplier grouping | Profile export construction and frontend bootstrap separately; do not claim cold-browser readiness improved |
| CGR Presupuesto: overview (`cgr-overview`) | Cached validated budget aggregates/detail, institution/fiscal-year/flow selections, two charts | Shared prepared cache; existing CGR loader retained | Avoid unnecessary additional cached-frame copies only after measuring them |
| CGR Presupuesto: accounts (`cgr-accounts`) | Account level/search/flow detail, table and one chart | Shared prepared cache; account filters unchanged | Benchmark large account-table selections; preserve parent/child reconciliation |
| Gasto: Adjudicaciones (`awards`) | Complete-procedure summaries, category/type/temporal charts, inferred CGR account comparison and detail lookup; seven charts | Prepared cache and aggregation improvement | Measure projected budget-detail reread and client rendering; preserve all annualization/export selections |
| Gasto: Anomalías (`anomalies`) | Existing thresholds/filtered scatter/detail results; five charts | Prepared cache; anomaly definitions unchanged | San José specs total about 1,912 KiB. Profile scatter transport/rendering before considering deferred display |
| Gasto: Proveedores (`suppliers`) | Supplier reconciliation/ranking, selection, detailed distributions/facets; five charts | Prepared cache and equivalent supplier text grouping | Default specs total about 769 KiB; profile repeated figure construction and facets. Keep every provider and selection |
| Gasto: Oferentes (`bidders`) | Local offer/tender/provider joins and filtered tables; no Plotly charts in the default route | Shared prepared cache | Profile larger bidder joins and table serialization; no browsing API request was identified |
| Gasto: Adjudicados sin Contrato (`awards-no-contract`) | Stage selection, summary chart and procedure detail | Shared prepared cache | Further page-specific caching needs all local/shared filters in its key |
| Marco Legal y Contexto (`legal-context`) | Existing context/risk calculations and summaries; no default Plotly charts | Shared prepared cache; risk/business rules unchanged | Benchmark remaining live risk aggregations. The existing “Alto riesgo” error-styled alert is business output, not a processing failure |
| Duración de Procesos (`timing`) | Shared filtered timing/ranking, institutional raw observed cycles, reference comparisons, charts and live backlog evaluation | Unique-value parsing, raw-frame reuse, deterministic cycle cache and completed backlog wiring | First San José visit still takes 4.653 s server-side and chart payload remains large. Preserve institutional cycle scope and configured reference semantics |
| Abiertas por etapa: Detalle (`open-detail`) | Tender/status joins, selections and detailed table | Shared prepared cache; current status evaluation stays live | Profile remaining live joins before introducing filter-sensitive caching |
| Abiertas por etapa: Recientes (`open-recent`) | Recent subset of the same open-procedure view/table | Shared prepared cache | Switching this nested tab is partly client-side; do not equate that transition with a full server rerun |
| Contrato sin Orden (`contract-no-order`) | Contract-only stage summaries/detail and two charts | Shared prepared cache | Keep missing-order interpretation tied to available snapshots, not real-time operational status |
| Leyes (`laws`) | Cached legal catalog and law selection/detail | Shared prepared cache removes unrelated procurement recomputation | Existing legal loader retained; no uncached remote legal query to parallelize |
| Casos/Jurisprudencia (`cases`) | Cached institutional case metadata and local selectors/detail | Shared prepared cache | Preserve source failures/staleness reporting; dashboard caching does not repair Nexus ingestion |
| Informes/Auditorías (`audits`) | Cached institutional CGR report metadata and selection/detail | Shared prepared cache | Existing loader retained; selected document links are not loaded as dashboard datasets |
| Correlaciones Legales (`correlations`) | Local procurement/legal aggregates and one chart | Shared prepared cache; correlation definitions unchanged | Profile remaining live aggregations; do not invent procedure-level legal relationships |
| Glosario (`glossary`) | Local terminology/search without charts | Shared prepared cache removes the dominant unrelated preparation cost | Consider lighter cold initialization only after measuring it; context/filter/assistant behavior still depends on shared application setup |

Additional surfaces retained: quick guide, deterministic assistant, saved views,
sidebar filters/provenance, expandable exports and procedure-detail dialog.
Existing tests cover their state and behavior; the browser smoke test did not
manually exercise every control or every export.

# Data/API Optimizations

## Implemented

- Reuse deterministic prepared data across views and shared-filter reruns.
  Filters still apply to freshly returned frames.
- Reuse raw duration inputs rather than reopening four identical snapshots.
- Cache deterministic observed cycles and configured reference status.
- Parse distinct dates once, without replacing the original parser or changing
  its ambiguous-date behavior.
- Remove repeated per-group supplier deduplication/sorting.

## Intentionally unchanged

- No public-source request parallelization: browsing uses local snapshots.
- No SQL/query rewrite: no application database/query service was identified.
- No ingestion concurrency, pacing or retry changes. SICOP supplier pagination,
  Nexus requests and official exports are separate workloads with source
  constraints; they are not responsible for a normal dashboard page request.
- No fewer rows/columns in a business calculation, no sampled chart data, and
  no changed currency, amount precedence, anomaly, annualization or stage rule.
- Current-date status/backlog behavior, assistant context, selections and errors
  remain outside the new deterministic caches.
- Existing CGR validation and its explicit failure behavior remain intact.

Evidence: [application loaders/preparation](streamlit_app.py),
[timeline helper](timeline_analysis.py), [CGR validation](cgr_budget_view.py),
[status helper](procurement_status.py), [supplier extractor](fetch_sicop_proveedores.py),
[Nexus extractor](fetch_nexus_cases.py), and [refresh workflow](.github/workflows/refresh-data.yml).

# Front-End Optimizations

The implemented frontend benefit is **less server work before the active view
can update**. Existing lazy main/subtabs, loading indicator, reusable figure
formatting, responsive CSS and state retention were preserved.

No custom JS/TS bundle, route-loader framework or dependency-removal opportunity
was demonstrated in this repository. Consequently:

- No bundle-size reduction, tree-shaking improvement or font optimization is
  claimed.
- No blanket mutable Plotly-figure cache was introduced.
- No charts were hidden, downsampled or replaced.
- No new virtualization/pagination behavior was imposed on existing tables.
- No browser-cache policy, compression/security setting or authentication
  behavior was changed.

Final startup resource sums remained approximately 9 MB. These are
resource-timing **transfer-byte sums**, not the application's custom bundle size,
and do not include all WebSocket chart/table traffic. Large chart specifications
and the observed browser/server timing gap warrant further frontend profiling.

Desktop checks opened all 18 routes, retained the same visible chart counts, and
found no document/main horizontal overflow. Executive desktop/mobile screenshots
showed preserved layout. Mobile retained the same pre-existing gauge tick
clipping diagnostic; it was not introduced or redesigned during this task.

# Before vs After

## Server-side route latency

Each value is the median of three warm full reruns, in seconds. These are **not
browser load times**. MDO means Montes de Oca; SJ means San José.

| View | MDO Before | MDO After | Reduction | SJ Before | SJ After | Reduction |
|---|---:|---:|---:|---:|---:|---:|
| Executive | 2.429 | 0.466 | 80.8% | 7.016 | 0.630 | 91.0% |
| CGR overview | 2.456 | 0.468 | 80.9% | 7.297 | 0.619 | 91.5% |
| CGR accounts | 2.306 | 0.417 | 81.9% | 6.828 | 0.622 | 90.9% |
| Awards | 2.835 | 0.693 | 75.6% | 7.773 | 1.009 | 87.0% |
| Anomalies | 2.787 | 0.705 | 74.7% | 8.042 | 1.157 | 85.6% |
| Suppliers | 3.310 | 0.928 | 72.0% | 7.773 | 1.089 | 86.0% |
| Bidders | 2.569 | 0.529 | 79.4% | 7.750 | 1.065 | 86.3% |
| Awards without contract | 2.491 | 0.425 | 82.9% | 7.062 | 0.589 | 91.7% |
| Legal context | 2.212 | 0.469 | 78.8% | 7.586 | 0.903 | 88.1% |
| Duration | 4.310 | 1.158 | 73.1% | 14.459 | 1.533 | 89.4% |
| Open detail | 2.496 | 0.496 | 80.1% | 8.243 | 1.174 | 85.8% |
| Open recent | 2.579 | 0.524 | 79.7% | 8.045 | 1.231 | 84.7% |
| Contract without order | 2.438 | 0.487 | 80.0% | 7.008 | 0.713 | 89.8% |
| Laws | 2.189 | 0.396 | 81.9% | 6.867 | 0.585 | 91.5% |
| Cases | 2.183 | 0.403 | 81.5% | 7.283 | 0.590 | 91.9% |
| Audits | 2.408 | 0.414 | 82.8% | 6.594 | 0.595 | 91.0% |
| Legal correlations | 2.263 | 0.433 | 80.9% | 6.947 | 0.617 | 91.1% |
| Glossary | 2.274 | 0.419 | 81.6% | 6.823 | 0.566 | 91.7% |

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| MDO median of 18 route medians | 2.447 s | 0.469 s | 80.9% lower |
| SJ median of 18 route medians | 7.290 s | 0.671 s | 90.8% lower |
| MDO cache-cold initial AppTest | 6.088 s | 1.684 s | 72.3% lower; single sample |
| SJ cache-cold initial AppTest | 8.717 s | 2.759 s | 68.4% lower; single sample |
| SJ duration first visit | 15.345 s | 4.653 s | 69.7% lower; single sample |
| Rendered-output equivalence | Baseline | All 36 combinations match | No metric/table/chart specification changes detected |

## Browser readiness/navigation

Default Montes de Oca, local server, fixed desktop size. Warm journeys start in
Glosario; each result is a three-sample median. Startup uses a fresh server and
cleared HTTP cache, but the owned browser process was warmed by validation.

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Fully initialized executive startup | 7.918 s | 10.633 s | **34.3% worse in the final single trial** |
| First observed application header | 5.701 s | 7.254 s | Worse in the trial; not FCP |
| Glosario → Executive | 3.190 s | 1.454 s | 54.4% lower |
| Glosario → Gasto/Awards | 4.798 s | 3.412 s | 28.9% lower |
| Glosario → Duration | 6.553 s | 4.490 s | 31.5% lower |
| FCP / formal TTI / production performance | Not measured | Not measured | No claim |

The final cold-browser regression is **not resolved**. Server-side preparation
improved, but it is insufficient evidence of improved end-to-end first launch.
Further controlled trials and a browser/server bootstrap trace are required
before promoting an initial-load improvement claim.

## Functional and quality validation

- [x] Existing full unittest suite plus 11 new performance regressions:
  **128 tests passed in 77.460 seconds**.
- [x] All 36 institution/route AppTest combinations loaded without Python
  exceptions or processing/source error outputs. The repository's existing
  “Alto riesgo” business alert was intentionally not classified as a failure.
- [x] Exact before/after rendered fingerprints matched on all 36 combinations.
- [x] Supplier grouping and date-parser results matched original semantics on
  all applicable current institution snapshots, including dtypes.
- [x] Tests cover empty/null/duplicate supplier cases, repeated/mixed dates,
  cache dependencies/capacity/copy isolation and uncached failures.
- [x] Duration completes without an error caught by its existing UI handler.
- [x] Existing navigation, shared/local filters, saved views, assistant,
  procedure dialog, exports, source-handling and chart-layout tests passed.
- [x] All 18 browser routes and selected repeated journeys opened successfully.
- [x] Desktop/mobile Executive screenshots and geometry inspected; no new
  horizontal overflow, missing charts or metric cards.
- [x] Pylance syntax validation passed for the modified/new Python files.
- [ ] Formal production FCP/TTI, stable cold-browser distributions and concurrent
  load/memory benchmarks: not performed.
- [ ] Every control/export and every leaf view on mobile: not manually tested.

No repository-specific lint/type-check build runner was identified or added.
Streamlit does not require a custom frontend build here. Expected error logs
from saved-view corruption/write-failure tests do not indicate suite failure.

To rerun the full tests from the **parent workspace**, using the environment
that contains the [requirements](requirements.txt):

```powershell
.\.venv-1\Scripts\python.exe -c "import streamlit_app,sys,unittest; from pathlib import Path; sys.path.append(str(Path.cwd()/'streamlit_app')); result=unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(['streamlit_app.'+p.stem for p in Path('streamlit_app').glob('test_*.py')])); sys.exit(not result.wasSuccessful())"
```

The environment name is local to this workspace, not a deployment requirement.
For future performance comparisons, use the same 18 route definitions and
native-tab helper, record first versus warm runs separately, repeat samples,
retain exact output fingerprints, and require actual chart initialization
rather than merely observing the header.

# Remaining Recommendations

Recommendations below are **not implemented or approved new functionality**.
They do not authorize changing data definitions, security behavior or the UI.

## CRITICAL

- Preserve the new cache dependency invariant and output-equivalence tests.
  A missing source/rule version could serve incorrect prepared results despite
  appearing fast. Any new dependency must update the key and its regression.

## HIGH

- Investigate the recorded cold-browser startup regression before advertising
  first-launch improvement. Collect repeated baseline/optimized trials with
  controlled process/browser cache states and comparable host load; split
  Python imports, preparation, static-resource transfer, chart initialization
  and user interaction readiness. The current trial does not establish cause.
- Profile chart-heavy views end-to-end, especially Duration's roughly 3 MiB
  San José specifications. Investigate supported Streamlit/frontend delivery
  options and rendering costs before proposing deferred charts. Do not replace
  “all charts usable” with “header visible” as the acceptance criterion.
- Complete the remaining hosted institution-switching, CSV and drill-through
  checks, and collect production performance measurements. The release update
  above records the push/automatic deployment trigger and 18-view smoke check,
  not a complete production performance certification.

## MEDIUM

- Measure process RSS, serialized cache storage and multi-session load on the
  target host. Consider bounding existing raw/CGR/legal cache combinations if
  retention, rather than computation, becomes a measured issue.
- Profile remaining filtered supplier reconciliation, bidder/status joins and
  shared summaries. Cache only with complete shared/local-filter and live-time
  dependencies; do not reuse stale assistant context.
- Measure table/figure serialization and client-side work before considering
  additional pagination, incremental rendering or component-level memoization.
  Preserve full exports, selections, hover data and current calculations.

## LOW

- Remove the projected CGR-detail reread only after measuring it and testing
  aggregate-absent/detail-present behavior. Do not introduce a silent fallback.
- Extend browser regression coverage to all leaf views at mobile/tablet sizes
  and add repeated performance thresholds based on a controlled baseline.
- Keep this report, [README](README.md), [playbook](APP_PLAYBOOK_GUIDE.md), and
  [tests](test_performance.py) synchronized when sources, rules, pages,
  dependencies or deployment conditions change.
