# Application Playbook Guide

> A repository-grounded starting point for understanding, operating, maintaining, and extending this application. It is also a framework for completing the formal application playbook.
>
> **Evidence baseline:** tracked repository at commit `b2806d2`, before adding this guide: 104 files, including 32 Python files, 12 test modules, and 64 data files. Application source, supporting modules, extractors, tests, configuration, documentation, and dataset schemas were inspected. Counts below describe that snapshot, not guaranteed future coverage.

### How to use this guide

- **Verified:** directly supported by the linked repository artifacts. Verified implementation does not mean a calculation or legal interpretation has been independently approved.
- **Recommendation:** proposed documentation or maintenance practice, not an implemented or approved feature.
- **To be documented / validation required.** Information absent from the repository, or an interpretation requiring an accountable specialist.
- Treat the source code as evidence of behavior, the datasets as evidence of current coverage, and historical documentation as context. Conflicts are recorded in [section 14](#14-known-limitations-and-technical-debt).
- Complete the ownership and validation gaps in [section 19](#19-missing-documentation--knowledge-gaps) before treating this as a fully approved operational playbook.
- Links are relative to this repository root. Reports and screenshots in the surrounding local workspace are not tracked repository evidence.

## Table of Contents

1. [Application Overview](#1-application-overview)
2. [Solution Architecture](#2-solution-architecture)
3. [Data Architecture](#3-data-architecture)
4. [Application Design and UX](#4-application-design-and-ux)
5. [Application Functionalities](#5-application-functionalities)
6. [User Guide](#6-user-guide)
7. [Developer Guide](#7-developer-guide)
8. [Business Logic and Rules](#8-business-logic-and-rules)
9. [Metrics and KPI Definitions](#9-metrics-and-kpi-definitions)
10. [Operations and Support](#10-operations-and-support)
11. [Security and Access](#11-security-and-access)
12. [Testing and Quality Assurance](#12-testing-and-quality-assurance)
13. [Deployment and Release Management](#13-deployment-and-release-management)
14. [Known Limitations and Technical Debt](#14-known-limitations-and-technical-debt)
15. [Future Enhancements](#15-future-enhancements)
16. [Glossary](#16-glossary)
17. [Repository Reference Map](#17-repository-reference-map)
18. [Playbook Maintenance](#18-playbook-maintenance)
19. [Missing Documentation / Knowledge Gaps](#19-missing-documentation--knowledge-gaps)

## 1. Application Overview

### What the application is

**Verified:** the repository calls the project **SICOP Adjudicaciones Dashboard**. The interface displays **Observatorio de Gasto Público**, and its page title uses **Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público**. Record these as existing names; the formally approved product name is **To be documented / validation required.**

The application brings together municipal procurement records, CGR budget execution, and legal-reference metadata in a Spanish-language, read-oriented dashboard. Users can explore awarded procedures, suppliers, bids, procurement stages, process durations, unusual patterns, budgets, and source-linked legal references.

It explicitly presents descriptive analysis, not a formal audit, fraud determination, or legal conclusion. The local question-answering assistant explains only results published by the active dashboard view; it is not a generative AI service.

Evidence: [README](README.md), [application](streamlit_app.py), [quick-start guide](observador_quick_start_guide.html), [assistant engine](dashboard_assistant.py).

### Why it exists and who it serves

The embedded guide explicitly addresses citizens, journalists, auditors, and institutions. The title and explanatory content emphasize transparency and democratic oversight of public spending.

| Persona | Repository-supported use | Qualification |
|---|---|---|
| Citizens and journalists | Explore public procurement and follow official source links | Audience explicitly named in the quick-start guide |
| Auditors and institutional analysts | Investigate descriptive exceptions, suppliers, stages, and documentation | Audience explicitly named; investigative conclusions remain outside the app |
| Leadership and financial users | Review summary indicators and budget execution | Reasonable interpretation of executive and budget views; formally approved persona is **To be documented / validation required.** |
| Procurement/operational teams | Review available stage records and process durations | Supported workflow; organizational responsibilities are **To be documented / validation required.** |
| Developers, data maintainers, support teams | Maintain snapshots, source adapters, calculations, and releases | Technical maintenance audience for this playbook, not an application access role |

**Business problem and expected value:** the interface makes several public-source datasets easier to inspect together. Better visibility into procurement patterns and budget context is a reasonable intended benefit, not a measured outcome. Approved objectives, adoption targets, savings, service improvements, and benefit measures are **To be documented / validation required.**

### Current scope

Nine municipalities are configured: Montes de Oca, San José, Desamparados, Pérez Zeledón, Belén, Heredia, Goicoechea, León Cortés, and Moravia.

- Eight main dashboard destinations; 18 leaf routes in the visual-validation utility.
- CGR fiscal coverage: 2020–2026, with 63 institution/year records and 13,086 account records.
- SICOP coverage varies by institution and source family; it is not a uniformly complete municipal transaction history.
- The legal snapshot contains six curated legal references, 744 Nexus municipality-resolution records, and 81 CGR report records.
- Read-oriented analysis, CSV/TXT downloads, saved filter views, procedure lookup, guidance, and a deterministic assistant.
- No implemented procurement approval, payment, contract amendment, or case-management workflow is established by the repository.

Evidence: [institution list and refresh history](README.md), [data](data/), [route inventory](validate_dashboard_layout.py), [navigation](streamlit_app.py).

## 2. Solution Architecture

### High-level architecture

**Verified:** Streamlit serves the interface and executes analytical preparation in Python. Plotly renders charts. Pandas prepares and joins local CSV/Parquet snapshots. Standalone scripts collect public-source data; the scheduled GitHub Actions workflow commits changed snapshots.

There is no repository evidence of a separately deployed application backend, application-owned REST API, transactional database, warehouse, Power BI semantic model, or external model-provider service. Do not add those components to architecture diagrams without new evidence.

```mermaid
flowchart LR
    SICOP["SICOP public APIs / award pages"] --> SR["SICOP refresh scripts"]
    HAC["Hacienda published XLSX resources"] --> HR["Historical detail / bid extractor"]
    SIPP["CGR-SIPP public interface"] --> BR["Budget extractor + normalizer"]
    CGR["CGR report search"] --> AR["Report metadata extractor"]
    NEX["Nexus PJ search API"] --> NR["Judicial metadata extractor"]
    CUR["Curated SINALEVI reference catalog"] --> SNAP["Local CSV / Parquet snapshots"]
    SR --> SNAP
    HR --> SNAP
    BR --> RAW["Yearly CGR raw JSON"]
    RAW --> SNAP
    AR --> SNAP
    NR --> SNAP
    SNAP --> APP["Streamlit application + Pandas preparation"]
    APP --> UI["Plotly charts, tables, filters, dialogs"]
    APP --> PUB["Page-local result Catalog"]
    PUB --> ASK["Deterministic assistant"]
    UI --> USER["Browser"]
    ASK --> USER
```

The budget extractor also writes aggregate CSV/Parquet directly; the normalizer turns raw account JSON into validated detail snapshots. The diagram is conceptual lineage, not a promise that all refreshes run atomically.

### Components and boundaries

| Component | What it does | Why the boundary matters | Evidence |
|---|---|---|---|
| Main application | Loads institution snapshots, prepares analytical frames, applies filters, renders pages | UI and much analytical orchestration share one script | [streamlit_app.py](streamlit_app.py) |
| Budget view | Validates and renders CGR aggregates/accounts | CGR units, hierarchy, and filters differ from SICOP | [cgr_budget_view.py](cgr_budget_view.py) |
| Analytical helpers | Status classification, account inference, timing, configured benchmarks | Each has its own calculation and scope; do not assume one universal anomaly/risk definition | [procurement_status.py](procurement_status.py), [cgr_account_classifier.py](cgr_account_classifier.py), [timeline_analysis.py](timeline_analysis.py), [legal_benchmarks.py](legal_benchmarks.py) |
| Shared presentation | Currency formatting, chart layout, saved-filter validation, legal loaders | Reuse to preserve zero/missing distinctions and consistent display | [dashboard_presentation.py](dashboard_presentation.py) |
| Investigation/reporting | Procedure details, related records, CSV and descriptive TXT reports | Detail availability depends on the source chain, not only on an award record | [drill_through.py](drill_through.py), [export_reporting.py](export_reporting.py) |
| Assistant | Publishes limited results, maps supported questions, formats answers | Receives no raw-table handle, filesystem/network client, or executable user code | [dashboard_assistant.py](dashboard_assistant.py), [dashboard_assistant_ui.py](dashboard_assistant_ui.py) |
| Data ingestion | Requests/parses public APIs, HTML, XLSX, and SIPP browser tables | Independent of normal dashboard browsing; external-source failures require source-specific handling | [refreshers](#17-repository-reference-map) |
| Scheduled refresh | Sequential extraction and Git commit/push | Not a transactional all-source pipeline; earlier failures can prevent later steps | [refresh-data.yml](.github/workflows/refresh-data.yml) |

### Deployment and dependencies

The repository's Go-Live guide documents Streamlit Cloud and automatic deployment after pushing the production branch. The [live dashboard](https://sicop-adjudicaciones-dashboard-v6gzykauvfgijxeucff2yd.streamlit.app/) was checked during the [performance release](APP_PERFORMANCE_OPTIMIZATION.md). Hosting settings themselves are not checked in. Hosting administrators, branch/entry-point binding, and access configuration are **To be documented / validation required.**

Runtime dependencies are in [requirements.txt](requirements.txt): Streamlit, Pandas, Plotly, NumPy, PyArrow, openpyxl, and Beautiful Soup. Ingestion also uses Requests and Playwright; the refresh workflow explicitly installs them and Chromium. The visual validator additionally uses Pillow and websockets, without importing them into the deployed dashboard.

Authentication and authorization are addressed in [section 11](#11-security-and-access). The assistant allowlist is a result-exposure boundary, not an identity system.

Evidence: [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md), [workflow](.github/workflows/refresh-data.yml), [requirements](requirements.txt), [validator](validate_dashboard_layout.py).

## 3. Data Architecture

### Data sources, ingestion, and use

| Source | Data and important entities | Ingestion and transformations | Refresh and dashboard use | Evidence |
|---|---|---|---|---|
| SICOP firm-award API | Procedure identifier, SICOP cartel identifier, firm-award date, description, procedure type, CRC amount | Pages are normalized to procedure grain: amounts summed and latest firm-award date retained; refreshed procedure slices replace prior slices while other history remains | Weekly API workflow; awards, summary, categories, stages, and anomalies. An individual API request is clamped to 365 days | [refresh_data.py](refresh_data.py), [application preparation](streamlit_app.py) |
| SICOP contest-status API | Procedure identifier, official contest status, institution, publication/opening dates | Overlapping windows, normalized fields, deduplication; official statuses override deadline-based reception inference | Weekly API workflow; institutional unawarded status counts and detail | [refresh_data.py](refresh_data.py), [procurement_status.py](procurement_status.py) |
| SICOP final-award pages | Awarded supplier identifier/name, currency, supplier subtotal, lookup marker | HTML parsing; resumable procedure checks; supplier attribution reconciles extracted CRC subtotals with procedure totals before use | Weekly supplier step; awarded supplier rankings and concentration. Historical backfill can be large | [fetch_sicop_proveedores.py](fetch_sicop_proveedores.py), [supplier preparation](streamlit_app.py) |
| Legacy SICOP exports | Contracts, order lines, supplier registry, tender details, and bids where existing snapshots are available | Legacy ZIP/export adapters and keyed Parquet merges; order currencies converted using the source exchange-rate field | Existing snapshots remain usable; current workflow's API-only step does not refresh contracts/orders. Needed for contract/order stages and detailed cycle analysis | [refresh_data.py](refresh_data.py), [data](data/), [latest refresh limitations](README.md) |
| Hacienda / datos.go.cr published XLSX | Tender details and 2022–2024 bid publications, including product lines and supplier participation | Downloads fixed resources, filters institution IDs, renames columns, deduplicates bids; substitutes invitation date when publication date is absent | Manual utility, not a workflow step. Supports descriptions, tender dates, categories, and Oferentes | [fetch_hacienda_datasets.py](fetch_hacienda_datasets.py) |
| CGR-SIPP | Institution/year income and expense budget/execution totals; hierarchical account codes, amounts, balances | Playwright reads public SIPP reports; aggregate snapshots plus yearly raw JSON; Decimal-based account normalization and financial reconciliation | Workflow refreshes the current year by default; CGR Presupuesto and inferred expense-account descriptions in SICOP | [fetch_cgr_budget.py](fetch_cgr_budget.py), [normalize_cgr_budget_detail.py](normalize_cgr_budget_detail.py), [budget view](cgr_budget_view.py) |
| CGR fiscalization search | Report number, subject, institution, issuing area, dates, document type, official PDF URL | Institutional search facets, exact institution matching, pagination, URL deduplication | Weekly extraction; legal report tables and explicit-reference correlations. Does not extract or infer findings from titles | [fetch_contraloria_reports.py](fetch_contraloria_reports.py) |
| Nexus PJ | Resolution/document identifiers, case number, court, jurisdiction, date, topic, cited catalog laws, mentioned SICOP procedures | Municipality variants combined with procurement terms; selected courts; ten-result pagination; metadata-only rows | Weekly step tolerates failure; legal case view and explicit-reference correlations. Single-institution CLI refresh is supported | [fetch_nexus_cases.py](fetch_nexus_cases.py), [README](README.md) |
| Curated SINALEVI references | Six law/decree references, titles, status, matter, summaries, labels | Stored semicolon-delimited catalog; used to identify supported legal citations | No automatic refresher is present; legal reference view and citation matching | [sinalevi_sample.csv](data/sinalevi_sample.csv), [legal loader](dashboard_presentation.py), [Nexus extractor](fetch_nexus_cases.py) |

### Current source coverage

**Verified snapshot:** all nine institutions have awards, contest statuses, awarded-supplier extracts, and bid files. Eight have tender-detail files; León Cortés does not. Only Montes de Oca and San José have contract, order, and supplier-registry snapshots.

| Municipality | Institution key | Distinct award procedure IDs in snapshot | Observed firm-award date range |
|---|---|---:|---|
| Montes de Oca | `3014042053` | 1,188 | 2020-01-07 to 2026-11-06 |
| San José | `3014042058` | 7,874 | 2020-01-07 to 2026-11-06 |
| Desamparados | `3014042048` | 1,637 | 2021-01-04 to 2026-11-06 |
| Pérez Zeledón | `3014042056` | 1,285 | 2021-01-21 to 2026-11-05 |
| Belén | `3014042090` | 452 | 2021-01-05 to 2026-11-06 |
| Heredia | `3014042092` | 1,595 | 2021-01-04 to 2026-11-05 |
| Goicoechea | `3014042051` | 679 | 2021-11-25 to 2026-11-02 |
| León Cortés | `3014042052` | 382 | 2021-03-01 to 2026-11-04 |
| Moravia | `3014042055` | 1,229 | 2021-01-05 to 2026-11-05 |

These are stored coverage observations, not counts for every filter selection and not evidence that every public-source transaction has been captured. Raw award rows can exceed distinct procedure counts. Schema/order also differs across some historical files.

Evidence: institution-prefixed Parquet files in [data](data/), [institution registry and deduplication](streamlit_app.py), [refresh history](README.md).

### Entities, grains, and relationships

There is no physical relational schema or foreign-key enforcement. The following are **implemented Pandas joins and analytical grains**:

| Entity/frame | Important keys and dimensions | Relationship/analytical treatment |
|---|---|---|
| Institution | String institution ID; UI name | SICOP files use an institution filename prefix; CGR and legal tables carry institution columns |
| Awards | `número de procedimiento`, `no sicop`, firm-award date/type | Historical files can contain several rows per procedure; principal counts/totals use a deduplicated procedure frame |
| Tender detail | `número procedimiento`, description, publication/closing dates, purchasing unit, type/modality | First selected row per procedure enriches awards; full detail also supplies the unawarded universe |
| Contracts | `nro procedimiento`, `nro contrato`, supplier ID, notification date, duration/unit | Aggregated by procedure for contract count, supplier set, and mean duration |
| Order lines | `número procedimiento`, `no contrato`, order/line fields, currency and exchange rate | CRC line amounts summed per procedure; joined to contract identifiers for supplier attribution |
| Supplier registry | `cédula proveedor`, name, type, size, province | Enriches contracts/order-derived supplier records; limited snapshot coverage |
| Awarded suppliers | Procedure + supplier IDs, extracted subtotals/currency | Supplies missing supplier names/IDs and reconciled supplier amounts; not identical to the legacy registry |
| Bids | Procedure + supplier IDs, submission date/status, product line fields where available | Oferentes distinguishes procedure/supplier presentations from raw offered lines |
| Contest status | Procedure ID and official status | Latest retained status per procedure enriches unawarded detail |
| CGR aggregate | Institution + fiscal year | Validated unique key; totals are published budget data, not sums of SICOP awards |
| CGR account detail | Institution + year + flow + account code | Validated unique key; hierarchical parent rows include child amounts |
| Judicial metadata | Document ID + institution; case/resolution references | One document can be relevant to multiple municipalities; row counts are not necessarily unique disputes |
| CGR reports | Institution + official URL; report number | Extractor deduplicates by institution/URL; current UI counts report rows |
| Legal catalog | Law/decree number, title, matter | Explicit textual references connect cases/reports to catalog entries |

```mermaid
flowchart TD
    DP["Tender detail: procedure"] --> EP["Enriched award records"]
    ADJ["Awards: procedure"] --> EP
    OP["Order lines: procedure / contract"] --> AMT["CRC totals by procedure"]
    AMT --> EP
    CON["Contracts: procedure / supplier"] --> CP["Supplier sets, contract count, mean duration"]
    REG["Supplier registry: supplier"] --> CP
    CP --> EP
    SUP["Awarded suppliers: procedure / supplier"] --> EP
    EP --> DEDUP["Filtered distinct-procedure summary"]
    CAT["CGR expense account catalog"] --> CLASS["Keyword / action-based classification"]
    CLASS --> EP
    CASE["Cases: institution, laws, procedures"] --> LINKS["Explicit-reference legal links"]
    AUD["Reports: institution, laws, procedures"] --> LINKS
    LAW["Curated legal reference numbers"] --> LINKS
```

Account classification is an inferred analytical assignment, not a source-verified ledger link between SICOP and a CGR payment.

Evidence: [prepare_data and provider preparation](streamlit_app.py), [account classifier](cgr_account_classifier.py), [CGR loader](cgr_budget_view.py), [legal correlations](streamlit_app.py).

### Transformations, refresh, and data quality

- Main SICOP years filter firm-award dates; available options combine SICOP years from 2021 onward with CGR fiscal years. Missing date/type/category records remain included by default, even when a corresponding filter is selected.
- Order values use CRC directly; other currencies multiply by the source exchange rate. Missing numeric order amounts become zero; missing exchange rates become one. These are implemented defaults, not verified financial imputations.
- Positive order totals take precedence over API award amounts; descriptions, types, and supplier identifiers have documented fallback sources.
- Contract years become 365 days and months become 30 days. Annualization separately uses a 360-day basis.
- Description keywords and action-aware account rules derive categories/subaccounts. Unmatched categories can be reassigned from the longest matching account prefix.
- Gasto's inferred-subaccount table joins assigned codes to CGR expense accounts at level 3, sums selected fiscal years, and compares nominal SICOP awarded value with CGR executed value. This is a descriptive cross-source ratio, not payment matching or a budget-execution rate.
- Budget detail validates duplicate keys, nine-institution/year/flow coverage, line balances, and top-level reconciliation against aggregates within `0.02` million CRC plus floating-comparison epsilon.
- Parent and child account levels must not be summed together.
- Dashboard loaders cache for one hour and include file modification nanoseconds in data-version keys. Cache duration is not the source-refresh schedule.
- Prepared SICOP frames and observed contract cycles additionally use one-hour caches limited to three institution/version combinations each. Preparation keys include SICOP snapshots, CGR detail/catalog, and application/classifier/date-parser code versions; observed-cycle keys include institution snapshots and timeline-code version. Returned frames are isolated copies. Shared filters, assistant context, live status evaluation, and current-date backlog ages are not cached by these functions.
- Supplier text aggregation removes duplicates and sorts before joining; timeline parsing reuses the existing scalar parser for each distinct date. Both preserve existing calculation semantics. See the [performance report](APP_PERFORMANCE_OPTIMIZATION.md) and [performance regressions](test_performance.py).
- SICOP's header timestamp is local file modification time, not an authoritative source refresh. CGR retains retrieval dates; legal sources have no unified refresh timestamp.
- Weekly steps are sequential. Nexus alone has `continue-on-error`; this does not mean other steps are independent or source coverage is complete.
- Hacienda writes replacement detail/bid files from fixed historical publications. Do not assume it safely merges newer snapshots.
- The latest documented manual refresh retained failed Nexus slices for San José, Belén, and Heredia and preserved unavailable legacy contracts/orders.

Evidence: [main preparation and filters](streamlit_app.py), [normalizer](normalize_cgr_budget_detail.py), [workflow](.github/workflows/refresh-data.yml), [Hacienda utility](fetch_hacienda_datasets.py), [latest refresh record](README.md).

### Data dictionary starter and completion template

| Entity / field | Implemented meaning | Key / unit | Validation or caveat | Evidence |
|---|---|---|---|---|
| Awards / `número de procedimiento` | SICOP procedure reference | Procedure-level lookup/join key | Historical raw rows are not unique procedures | [application](streamlit_app.py) |
| Awards / `fecha adj firme` | Source firm-award date | Date/time | Basis for principal SICOP year filtering; missing dates can remain included | [application](streamlit_app.py) |
| Prepared / `monto_total_crc` | Order total if positive, otherwise API award total | CRC | Procurement value, not paid fiscal expenditure | [prepare_data](streamlit_app.py) |
| Prepared / `etapa` | Contract/order presence classification | Three coded stages | Missing source files can prevent reliable operational stage interpretation | [prepare_data](streamlit_app.py) |
| Prepared / `plazo_proceso_dias` | Firm-award date minus publication date | Days | Positive observations used by timing summaries | [application](streamlit_app.py) |
| Prepared / `vigencia_dias` | Mean converted contract duration per procedure | Days | Years/months use fixed conversions; other units remain missing | [application](streamlit_app.py) |
| Prepared / `monto_anualizado` | Procurement value divided by duration/360 | CRC per 360-day basis | Missing/nonpositive duration produces no annualized value | [application](streamlit_app.py) |
| Prepared / `subcuenta_cgr_*` | Inferred code, catalog description, confidence tier, matched rule | Code / categorical confidence | Not an official transaction classification or calibrated probability | [classifier](cgr_account_classifier.py) |
| CGR / `fiscal_year`, `flow`, `account_code`, `account_level` | Fiscal period, income/expense flow, hierarchical account position | Account-detail key/dimensions | Preserve strings and hierarchy; avoid mixed-level aggregation | [normalizer](normalize_cgr_budget_detail.py) |
| CGR / `*_million_crc` and `*_crc` | Published million-CRC values and converted whole-CRC amounts | Millions CRC / CRC | Conversion is 1,000,000; check the displayed basis | [budget extractor](fetch_cgr_budget.py), [normalizer](normalize_cgr_budget_detail.py) |
| CGR / `execution_percentage` | Account executed / budgeted × 100 | Percent | Missing for zero budget; not necessarily bounded to 100 | [normalizer](normalize_cgr_budget_detail.py) |
| Legal / `leyes_citadas`, `procedimiento_sicop` | Extracted references usable for rule-based links | Reference strings | Not proof of legal relevance, liability, or a causal relationship | [Nexus extractor](fetch_nexus_cases.py), [correlation code](streamlit_app.py) |
| CGR / `retrieval_date`, `period_status` | Source query date and configured completeness label | Date / status | Detail normalizer labels the maximum stored year partial; this is not a live fiscal-close certification | [normalizer](normalize_cgr_budget_detail.py) |

**Recommendation:** extend the dictionary using this record for each new or materially changed field:

| Required dictionary attribute | Completion |
|---|---|
| Entity, field, physical type, grain, key/nullability | **To be documented / validation required.** |
| Business definition and approved owner | **To be documented / validation required.** |
| Source field, transformation, join, calculation version | **To be documented / validation required.** |
| Unit, currency, time basis, allowed values, exclusions | **To be documented / validation required.** |
| Missing-data behavior and quality checks | **To be documented / validation required.** |
| Views/exports consuming it and privacy treatment | **To be documented / validation required.** |
| Repository reference, approval evidence, last verification | **To be documented / validation required.** |

## 4. Application Design and UX

### Navigation and actual views

**Verified:** a shared institution/filter sidebar, header, quick guide, assistant launcher, disclaimer, provenance information, and filter chips surround native Streamlit tabs. The synchronized **Ir a vista** selector appears at narrow widths. Main and analytical subtabs use active/open state to render lazily.

| Main destination | Views/sections and main components | Filters and interaction scope |
|---|---|---|
| **Resumen Ejecutivo** | Procedure/supplier/value cards; concentration, anomaly, and cartera gauges; stage distribution; navigation guidance; KPI CSV and descriptive TXT | Procurement cards use shared filters; unawarded statuses remain institutional; cartera mixes those scopes explicitly |
| **CGR Presupuesto** | **Evolución anual:** budget/execution trends and annual summary. **Detalle por cuenta:** Top-15 budgeted account chart, hierarchy-aware account table and download | Institution + shared fiscal years; SICOP category/type filters do not apply. Local detail year, flow, level, and literal code/description search |
| **Gasto** | **Adjudicaciones:** temporal/category/type charts, supplier ranking, concentration, Top-50/detail tables, inferred subaccounts. **Anomalías:** amounts, durations, category concentration. **Proveedores:** supplier/category distribution and detail. **Oferentes:** participation/status tables. **Adjudicado sin Contrato:** stage detail | Shared SICOP filters; separate annualization controls change the amount basis for their own chart/table. Supplier detail and classification-confidence controls are local |
| **Marco Legal y Contexto** | Configured procedure thresholds, concentration/anomaly context, risk-reference table, escalation guidance | Institution-wide complete-record calculations; main years/types/categories do not apply; references are not validated legal limits |
| **Duración de Procesos** | Filtered timing summaries and below-average cycle ranking; institutional observed-cycle distributions, reference comparisons, control chart, bottlenecks, conditional backlog block | Summary/ranking use shared filters; raw observed-cycle analysis is institutional and ends at contract notification |
| **Adjudicaciones abiertas por etapa** | **Sin Adjudicar:** nested **Detalle** and **Procedimientos Recientes**, official statuses, tables and downloads. **Contrato sin Orden de Pedido:** counts, table, type/category charts | Unawarded top KPIs are institutional; local status/type/category filter the detail only. Contract-without-order records use shared SICOP filters |
| **Correlaciones Legales** | **Leyes (SINALEVI)**, **Casos (Nexus)**, **Informes (Contraloría)**, **Correlaciones**; source links, detail selectors, citation chart/link map | Top cards: national catalog + selected institution. All-municipalities/jurisdiction controls change case detail only; correlation-type control changes its table/map |
| **Glosario** | Searchable definitions and explanatory guidance | Local text search; no procurement-data filter requirement |

The visual validator enumerates **18 leaf routes**, including both nested unawarded views. This count excludes sidebar guidance tabs and dialog subviews; it is not a claim that the app has only 18 conditional UI states.

Additional surfaces:

- Quick-start HTML displayed in a native dialog, with an embedded fallback.
- **Preguntar al dashboard** dialog below the quick guide, with suggestions, chat input, scrollable history, clear and dismiss actions.
- Procedure dialog with **Información General**, **Línea de Tiempo**, **Banderas de Riesgo**, and **Procedimientos Relacionados**.
- Sidebar saved-view creation/application/overwrite/deletion controls.
- Sidebar interpretation tabs: **Guías**, **Glosario**, **Escalación**.
- Collapsible Top-50, full-detail, explanation, provider, source, and bottleneck panels.

Evidence: [navigation and rendering](streamlit_app.py), [budget view](cgr_budget_view.py), [assistant UI](dashboard_assistant_ui.py), [embedded guide](observador_quick_start_guide.html), [validator routes](validate_dashboard_layout.py).

### Layout, visual hierarchy, and reusable standards

- Shared content boundary is capped at 1,600px, with bounded padding and zero-minimum-width children to allow shrinking.
- Metric rows use responsive CSS Grid with equal-height stretching; regular visual rows use Streamlit columns/Flexbox.
- Shared CSS design tokens and spacing apply across sections; responsive rules include 1,100px, 900px, and 640px adaptations.
- The light Streamlit theme is supplemented by application-specific purple/neutral styles. The HTML guide has its own visual styling.
- Shared Plotly formatting wraps long labels without deleting words, positions legends, sets readable typography, expands dense horizontal-bar height, and preserves numeric data/ranges.
- Dense supplier facets and wide tables can scroll inside their containers; this is different from unintended page-level horizontal overflow.
- Dialogs are viewport-bounded. Native tables, expanders, downloads, and controls remain in use; no separate UI framework is introduced.

Evidence: [application CSS](streamlit_app.py), [chart presentation](dashboard_presentation.py), [theme configuration](.streamlit/config.toml), [layout tests](test_dashboard_layout.py).

### Accessibility and journeys

Implemented provisions include visible text/state labels, chart explanations, accessible-note/status markup, Spanish language metadata, guidance, and focus styling/skip navigation in the embedded HTML guide. These are not WCAG certification.

The README explicitly leaves assistive-technology chart equivalence, legal validation, and approved analytical definitions blocked. Formal accessibility testing, user research, design ownership, and approved design-system governance are **To be documented / validation required.**

Typical supported journey: select institution → understand scope and freshness → inspect summary → investigate a relevant analytical view → open a procedure/source reference or export → validate the interpretation externally. Examples are in [section 6](#6-user-guide).

Evidence: [README UX notes](README.md), [guidance](interpretation_guidance.py), [HTML guide](observador_quick_start_guide.html), [UX regression tests](test_high_priority_ux.py).

## 5. Application Functionalities

The catalog below describes implemented functions, not organizational access permissions.

| Feature | Purpose / user scenario | Inputs | Processing / business logic | Outputs | Dependencies and repository references |
|---|---|---|---|---|---|
| Institution and shared filters | Establish analytical context | Institution, years, categories, types, missing-data choice | Load institution snapshots; filter award dates/dimensions; empty selections mean all | Filtered frames, chips, scope captions | [application](streamlit_app.py), [filter tests](test_remaining_ux.py) |
| Executive summary | Begin a monitoring session | Filtered procedures/suppliers and institutional status universe | Distinct-procedure totals; published concentration/anomaly/cartera calculations | Cards, gauges, stage chart | [application](streamlit_app.py) |
| CGR annual overview | Compare fiscal periods | Institution and selected fiscal years | Select year records; latest selected year supplies top KPIs | Trends, annual table, CSV | [budget view](cgr_budget_view.py), [CGR snapshots](data/) |
| CGR account investigation | Inspect a budget account | Detail year, income/expense flow, level, search | Filter hierarchical rows without implicit cross-level totaling | Top-15 chart, table, filtered CSV | [budget view](cgr_budget_view.py) |
| Award analysis | Explore value by period/category/type | Filtered distinct procedures; local amount-basis controls | Group/rank existing values; annualization only where duration supports it | Charts, Top-50/full detail, CSV | [application](streamlit_app.py) |
| Inferred CGR subaccounts | Organize procurement descriptions | Description, category, account catalog, confidence selection | Action/keyword rules; category fallback; catalog-label lookup | Assigned code/description/confidence/rule and grouped values | [classifier](cgr_account_classifier.py), [application](streamlit_app.py) |
| Anomaly investigation | Identify records needing contextual review | Positive amounts/durations; procedure types; order/category rows | Distinct amount, duration, and concentration rules with sample guards | Reasons, charts, counts, exports | [application](streamlit_app.py) |
| Supplier exploration | Inspect awarded supplier patterns | Reconciled awarded supplier amounts or order-derived fallback | Supplier/category grouping, rankings, concentration, local supplier selection | Supplier/category visuals, details, CSV | [application](streamlit_app.py), [supplier extractor](fetch_sicop_proveedores.py) |
| Bidder participation | Separate bidders from award winners | Bid records belonging to filtered award procedures | Deduplicate procedure/supplier pairs; retain raw lines separately | Unique bidders, presentations, status summaries, CSV | [application](streamlit_app.py), [Hacienda extractor](fetch_hacienda_datasets.py) |
| Award/stage tracking | Review available contract/order progression | Award, contract, order, tender, status, and bid records | Presence-based stages; exclude awarded procedures from unawarded universe; prefer official status | Stage KPIs, local detail/recent tables, source search links | [application](streamlit_app.py), [status helper](procurement_status.py) |
| Duration analysis | Inspect timing and bottlenecks | Available publication, award, notification dates and durations | Positive-date summaries; below-group-mean ranking; institutional cycle/reference comparisons | Histograms, distributions, control chart, bottlenecks, CSV | [application](streamlit_app.py), [timeline helper](timeline_analysis.py) |
| Legal/context browsing | Inspect configured references and source evidence | Legal catalog, selected-institution cases/reports | Metadata filtering; explicit citation/shared-reference links; configured reference bands | Law/case/report detail, link map, citation counts | [application](streamlit_app.py), [benchmarks](legal_benchmarks.py), [legal loader](dashboard_presentation.py) |
| Procedure drill-through | Move from an award row to available detail | Selected/manual procedure number | Lookup related source records; distinguish absent/incompatible sources from no matches | Four-part dialog, timelines, flags, related procedures | [application](streamlit_app.py), [drill_through.py](drill_through.py) |
| Saved filter views | Reapply a recurring selection | Name, description, shared filters, explicit confirmations | Validate filter schema; atomically replace local JSON; restore compatible selections | Saved/application state, warnings/errors | [export_reporting.py](export_reporting.py), [presentation helper](dashboard_presentation.py) |
| Downloads | Continue analysis outside the app | Current displayed tables/KPIs/reporting context | Existing result serialization; descriptive TXT generation | CSV and TXT files | [application](streamlit_app.py), [export_reporting.py](export_reporting.py) |
| Read-only assistant | Explain currently published results | Supported Spanish/English question and page-local Catalog | Allowlisted lookup/ranking/period comparison; validation and clarification | Answer with source, filters, scope, freshness | [engine](dashboard_assistant.py), [UI](dashboard_assistant_ui.py) |
| Guidance/glossary | Help interpret outputs responsibly | Topic or search term | Local definitions, interpretation guides, tips, escalation guidance | Help text and glossary results | [interpretation_guidance.py](interpretation_guidance.py), [HTML guide](observador_quick_start_guide.html) |
| Snapshot refresh | Maintain the data consumed by the app | Extractor options and public-source responses | Source-specific extraction/merge/normalization | Updated CSV/Parquet/raw JSON and logs | [workflow](.github/workflows/refresh-data.yml), [refreshers](#17-repository-reference-map) |

## 6. User Guide

### Access and first use

The Go-Live guide documents browser access to the hosted Streamlit Cloud dashboard. The canonical production URL, any hosting access prerequisite, and the support contact are **To be documented / validation required.**

1. Open the approved dashboard URL.
2. Open the institution/filter sidebar if collapsed; choose the municipality.
3. Read **Fuentes, cobertura y alcance** and the active filter chips.
4. Select years/types/categories as required. Empty selections mean all available values.
5. Leave missing-data inclusion enabled unless deliberately excluding incomplete dimensions.
6. Use native tabs or **Ir a vista** to navigate; confirm the destination's own scope caption.
7. Interpret missing/unavailable values differently from real zero.

Provider, status, account, jurisdiction, and annualization controls are local to relevant views; they are not all global slicers. Saved views restore shared filters, not every local control or analytical destination.

### Supported workflows

| Workflow | Starting view and users | Selections / steps | Other views and expected insight | Possible next action |
|---|---|---|---|---|
| Monitor a municipality | Resumen Ejecutivo; leadership/analysts | Select institution and SICOP context; inspect cards/gauges and mixed-scope captions | Gasto and open-stage views explain award value and available stage records | Identify a question for follow-up, not an audit conclusion |
| Compare fiscal periods | CGR Presupuesto; financial users | Select fiscal years; read partial-year warning; compare Evolución anual; open Detalle por cuenta with one year/flow/level | Account table provides budget/execution context | Ask the finance owner about a material difference; do not sum parent/child accounts |
| Investigate unusual awards | Gasto → Anomalías; analysts/auditors | Select scope and amount basis; review sample guard, rule reasons, and source coverage | Gasto → Adjudicaciones → expand detail table → select row → **Abrir detalle del procedimiento seleccionado** | Verify source records and legitimate context before escalation |
| Review supplier participation | Gasto → Proveedores; procurement analysts | Inspect rankings/category distributions and attribution coverage; select supplier detail | Oferentes distinguishes participation from awarded supplier amounts | Investigate diversity and coverage; do not equate bid lines with bidders |
| Review pending source stages | Adjudicaciones abiertas por etapa; operational teams | Sin Adjudicar: inspect institutional top counts, then local status/type/category detail; inspect recent records; switch to Contrato sin Orden de Pedido | Gasto → Adjudicado sin Contrato covers another presence-based stage | Confirm current status in SICOP; missing historical contract data is not proof of a missing real contract |
| Trace legal references | Correlaciones Legales; journalists/analysts | Inspect law/case/report detail; use jurisdiction/all-municipalities or link-type controls; follow official links | Glosario and Marco Legal explain configured references, subject to validation caveats | Read the official document and seek competent interpretation; links are not causal findings |

Evidence: [application workflows](streamlit_app.py), [quick-start guide](observador_quick_start_guide.html), [budget interactions](cgr_budget_view.py), [drill-through](drill_through.py).

### Assistant, exports, and troubleshooting

- Open **Preguntar al dashboard** below **Guía Rápida**. Start with a suggested question or ask what is currently shown.
- Ask about an explicitly available KPI/ranking/period. Unsupported, causal, predictive, or legal-conclusion questions are refused or clarified.
- Rankings return at most 50 rows and trend answers at most 24 periods. CGR hierarchical account totals/shares/rankings are not computed by the assistant.
- Changes to view/filter/data context reset the conversation. History is session-only and limited to 20 exchanges.
- Export the relevant table or summary; retain institution, filters, amount basis, source dates, and limitations with the output. TXT is a descriptive report, not a formal audit. PDF export is not implemented.
- If a view is empty, first check scope, shared/local filters, source-family coverage, and the distinction between **no matching records** and **source unavailable**.
- For an absent supplier ranking, check supplier monetary attribution, not only whether awards exist.
- For incomplete dates, no duration or annualized value may be available.
- For missing legal data, the loader reports an error and unavailable counts; absence of a correlation does not establish absence of legal relevance.
- Do not use the duration page's empty backlog message as evidence that every real procedure is progressing; see [section 14](#14-known-limitations-and-technical-debt).

Evidence: [assistant UI](dashboard_assistant_ui.py), [engine](dashboard_assistant.py), [report generation](export_reporting.py), [legal loader](dashboard_presentation.py), [application](streamlit_app.py).

## 7. Developer Guide

### Structure and development prerequisites

Python implementation and tests sit at the repository root; data, assets, Streamlit configuration, and the refresh workflow have dedicated directories. There is no checked-in package manifest such as `pyproject.toml`, dependency lockfile, separate front-end build, or application database migration framework in the inspected baseline.

- Application entry point: [streamlit_app.py](streamlit_app.py).
- Runtime dependency minimums: [requirements.txt](requirements.txt); Streamlit >=1.58.0 supports the native tab/dialog behavior used here, and Plotly >=6.3.0 supports bounded legends.
- The refresh job uses Python 3.11 on Ubuntu. An approved local/hosted runtime support matrix is **To be documented / validation required.**
- Ingestion prerequisites: Requests; Playwright plus Chromium for SIPP.
- Visual-check prerequisites: an owned separate Edge/CDP session, running local app, Pillow and websockets.
- Use the checked-in public snapshots for ordinary development; extraction is a separate operation that can overwrite data.

### Local setup and configuration

**Recommendation:** select a supported Python environment, install the dependencies represented by the manifest, use the Streamlit entry point and checked-in theme, and verify initial rendering before editing. A complete, repository-documented bootstrap/install/app-start command sequence is not present; the approved reproducible sequence is **To be documented / validation required.**

Configuration actually present:

| Configuration | Implemented location | Maintenance note |
|---|---|---|
| Streamlit theme | [.streamlit/config.toml](.streamlit/config.toml) | Application CSS supplies additional styling |
| Institution mappings | [application](streamlit_app.py) and individual refreshers | Repeated registries must remain aligned |
| Category/account rules | [application](streamlit_app.py), [classifier](cgr_account_classifier.py) | Changes alter analytical dimensions, not only display |
| Source URLs, options, timing/retries | Individual extractor modules | Public endpoint configuration, not secret values |
| Reference thresholds/SLA | [legal_benchmarks.py](legal_benchmarks.py), [timeline_analysis.py](timeline_analysis.py) | Require analytical/legal validation |
| Workflow schedule/environment | [refresh-data.yml](.github/workflows/refresh-data.yml) | Tuesday 13:00 UTC, Python 3.11, 30-minute timeout |
| Local saved-view persistence | [export_reporting.py](export_reporting.py) | Generated shared JSON, not a durable authenticated preferences service |

No application-specific environment-variable contract or application login secret is identified in the Python sources. The ignore file excludes secret/configuration-value files; their contents were not used. Any hosting-only environment variables or credentials are **To be documented / validation required.** See [section 11](#11-security-and-access).

### Repository-confirmed commands

Run extractor commands from this repository root. They **write data** and are not ordinary app-start or smoke-test commands:

```powershell
# Same API-only mode used by the weekly workflow:
python refresh_data.py --full --api-only

# Budget extraction must be followed by detail normalization:
python fetch_cgr_budget.py
python normalize_cgr_budget_detail.py

# Official report metadata:
python fetch_contraloria_reports.py

# Nexus supports a targeted institution:
python fetch_nexus_cases.py --cedula 3014042058
```

Evidence: [README commands](README.md), [workflow](.github/workflows/refresh-data.yml), corresponding CLI implementations.

Supplier options include `--cedula`, `--since` in `YYYY-MM-DD`, `--max-procedures`, `--delay`, and `--refresh-amounts`. Use bounded, deliberate batches for historical work; the workflow's `--delay 1.0` alone does not limit the pending history. Do not run Hacienda over newer detail/bid snapshots without checking replacement coverage.

The following existing README test command uses the **parent directory with the checkout named `streamlit_app`**, importing the namespace package before adding its script directory:

```powershell
python -c "import streamlit_app, sys, unittest; sys.path.append('streamlit_app'); unittest.main(module=None, argv=['unittest', 'streamlit_app.test_remaining_ux', 'streamlit_app.test_dashboard_assistant_ui'])"
```

Do not assume every README test invocation works from every directory: some test modules use relative imports while the executable application uses direct helper imports. A standardized full-suite invocation for arbitrary checkout names is **To be documented / validation required.**

Visual-validation commands and their required owned helpers are in [section 12](#12-testing-and-quality-assurance).

### Build, coding conventions, and extension checklist

The documented hosting build installs Python dependencies and runs Streamlit; there is no separate bundle compilation step. The Go-Live guide calls for syntax checks and functional verification. There is no checked-in enforced lint/format tool configuration in this baseline.

Observed conventions include shared presentation helpers, Pandas transformations, `st.cache_data` with data-version arguments, scoped `Catalog` publishing, native Streamlit controls, source-specific errors/logging, and unittest/AppTest regressions. Error handling is not uniform across all modules.

**Recommendation for adding/changing a feature:**

- [ ] Identify its audience, source/grain, unit, filters, exclusions, and missing-data behavior.
- [ ] Reuse existing presentation, formatters, loaders, and source-state conventions.
- [ ] Update all applicable active pages, exports, procedure details, and assistant publishers.
- [ ] Keep assistant results explicitly projected and page-local; preserve unique result keys and scope metadata.
- [ ] If adding an institution, review application/extractor registries, CLI choices, source variants, snapshot families, and the normalizer's nine-institution coverage assumption.
- [ ] Add focused helper/AppTest regressions; update route validation if navigation changes.
- [ ] Update dictionary, metrics/rules, user instructions, limitations, and evidence links in this playbook.
- [ ] Follow the documented Go-Live checks; obtain actual owner approval where required.

Evidence: [main application](streamlit_app.py), [supporting modules](#17-repository-reference-map), [tests](#12-testing-and-quality-assurance), [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md).

## 8. Business Logic and Rules

These rules are **verified implementation**, not externally approved accounting, competition, SLA, or legal policy.

| Rule | Business purpose | Inputs and implemented logic | Output | Exceptions / limitations | Implementation |
|---|---|---|---|---|---|
| Procedure grain | Avoid counting repeated award records as separate procedures | Deduplicate `número de procedimiento` for main summaries; API ingestion groups by `instCartelNo` | Distinct procedure frame/count | Historical raw rows remain multiple; different views may use record-level calculations | [application](streamlit_app.py), [refresh_data.py](refresh_data.py) |
| Procurement value precedence | Prefer available order-based value | Sum CRC order lines per procedure; use this when positive, otherwise API award amount | `monto_total_crc` | Mixes source bases; does not represent fiscal payment; missing rate defaults to one | [prepare_data](streamlit_app.py) |
| Supplier monetary attribution | Avoid assigning a full multi-supplier procedure total to each supplier | Reconcile extracted supplier subtotal sum to procedure amount within `max(1 CRC, abs(total) × 1e-6)` | Attributed supplier CRC amount | If unreconciled, full-total fallback only for one supplier; multi-supplier amounts stay missing. Whole supplier frame falls back to orders only when awarded extract is empty | [supplier preparation](streamlit_app.py) |
| Stage classification | Describe available procurement chain | Contract + order present → Completo; contract only → Contrato sin Orden de Pedido; otherwise → Adjudicado sin Contrato | `etapa` | Presence in local snapshots is not real-time contract/payment confirmation | [prepare_data](streamlit_app.py) |
| Official unawarded status | Avoid labeling an expired tender deserted merely by date | Tender procedure absent from institution awards; validate procedure ID; use official nonblank status first | Reception/deserted/other/unavailable status | Without official status, only a future/current closing date implies reception; expired/missing dates remain unavailable | [procurement_status.py](procurement_status.py), [application](streamlit_app.py) |
| Shared filter semantics | Preserve intentional all/unknown selections | Empty year/type/category means all; missing dimension/date included unless explicitly excluded | Filtered SICOP frames | Institutional/legal/CGR sections have separate scopes; saved selections can be pruned for compatibility | [application](streamlit_app.py), [presentation helper](dashboard_presentation.py) |
| Category/subaccount inference | Organize descriptions | Keyword category; action-aware account matching; lower-confidence category fallback; longest account prefix for uncategorized reassignment | Category, subaccount, confidence/rule | Not an official chart-of-accounts posting; unmatched values remain unclassified | [classifier](cgr_account_classifier.py), [application](streamlit_app.py) |
| Annualized value | Compare values on a duration basis | Mean contract duration: years ×365 or months ×30; value / (duration/360) | `monto_anualizado` | Missing/nonpositive duration → missing; not a spending forecast or fiscal-year actual | [application](streamlit_app.py) |
| Executive/amount anomalies | Identify statistically unusual positive values | At least ten positive-valued distinct procedures; global upper +2σ, type upper +2σ, or type lower -1.5σ with nonzero type spread | Count/reasons and eligible-sample percentage | Annualized anomaly view can differ from nominal executive result; not fraud/legal proof | [application](streamlit_app.py) |
| Prepared anomaly flag | Support institution-wide context | With >3 prepared rows, absolute duration or amount z-score >2; positive amounts establish amount mean/spread | `es_anomalia` | Separate from executive rules; Marco uses complete raw enriched rows, not the executive denominator | [prepare_data and Marco](streamlit_app.py) |
| Accelerated cycle ranking | Find shorter observed award cycles | Positive duration and amount; at least five records; compare duration with category + type group mean | Days/% below mean and ranking | Not the configured SLA and not the guidance text's 25%/50% shortcut | [render_accelerated_cycles](streamlit_app.py) |
| Duration reference status | Compare observed cycles with configured durations | Publication → contract notification; ≤80% of maximum = On-time, ≤maximum = At-risk, otherwise Delayed | `sla_status` | Unknown input → Unknown; unmatched type uses 60 days; maximums are not validated legal limits | [timeline_analysis.py](timeline_analysis.py) |
| Executive risk bands | Prioritize descriptive review | Concentration medium/high at 45/60%; anomalies at 5/10%; mixed-scope cartera at 30/50% | Low/medium/high display state | Other contexts use different bands; not approved risk policy | [application](streamlit_app.py), [benchmarks](legal_benchmarks.py) |
| Budget/account reconciliation | Keep account detail consistent with official totals | Validate coverage, unique account keys, budget - execution - balance, and top-level totals | Validated normalized detail | `0.02` million CRC precision tolerance; never aggregate parent plus child rows | [normalizer](normalize_cgr_budget_detail.py) |
| Legal link construction | Trace explicit dataset references | Catalog number containment for law links; same institution plus shared procedure or shared-law set intersection for case/report links | Rule-based correlations and fixed confidence scores | Shared-law report/case links capped at three per report; scores are not calibrated legal probabilities; no institution-only all-pairs match | [correlation implementation](streamlit_app.py) |
| Assistant boundaries | Explain available results without introducing new evidence | Explicit current-page metrics/series; supported grammar; validated lookup/comparison; relative change only for positive base | Answer/clarification/unavailable | No forecasts, causal/legal conclusions, raw-data access, user code execution, or filter modification; missing periods are not zeros | [engine](dashboard_assistant.py), [UI](dashboard_assistant_ui.py) |

Additional anomaly/concentration formulas and their implementation caveats are cataloged below. Approval of all analytical/regulatory definitions is **To be documented / validation required.**

## 9. Metrics and KPI Definitions

**Scope key:** “shared SICOP” means institution plus principal year/type/category/missing-data filters. “Institutional” means those principal filters do not apply. A repeated display label does not guarantee an identical formula.

| Metric/KPI | Business Definition | Calculation | Data Source | Filters/Conditions | Repository Reference |
|---|---|---|---|---|---|
| Awarded procedures | Distinct award procedure references represented in the current selection | Length of procedure-deduplicated award summary | Enriched SICOP awards | Shared SICOP; raw rows can exceed count | [application](streamlit_app.py) |
| Complete procedures | Procedures with both contract and order present locally | Unique procedure IDs in filtered `etapa == "Completo"` frame | Awards + contracts + orders | Shared SICOP; source presence, not paid/completed service | [application](streamlit_app.py) |
| In-process awarded procedures | Awarded records without the locally complete chain | Length of distinct-procedure in-process frame | Awards + contracts/orders | Shared SICOP | [application](streamlit_app.py) |
| Total procurement value / gasto | Available order-based or API-awarded value | Sum deduplicated `monto_total_crc`; positive order total takes precedence | Orders + firm-award API | Shared SICOP; CRC; not CGR fiscal execution | [application](streamlit_app.py) |
| Average positive procedure value | Mean value of procedures with a positive amount | Mean `monto_total_crc` where >0 | Deduplicated procedures | Shared SICOP; excludes zero/nonpositive amounts | [application](streamlit_app.py) |
| Identified awarded suppliers | Distinct available supplier identifiers in award summary | Split/explode supplier-ID sets; remove empty values; `nunique` | Contract/registry enrichment + awarded-supplier fallback | Shared SICOP; missing IDs not counted | [application](streamlit_app.py) |
| Supplier-view KPIs | Grouped suppliers, attributable value, mean value per supplier, and active categories in Proveedores | `prov_agg` supplier-ID count, summed/mean grouped amount; category `nunique` in supplier input | `provider_filtered` and supplier groups | Shared SICOP; not the award-summary supplier count. Groups can retain zero totals; missing amounts sum to zero; missing categories become Sin categoría | [application](streamlit_app.py) |
| Top-10 concentration, Executive/Gasto | Share of attributable supplier-ranked monetary total held by the first ten suppliers | Sum first ten `prov_rank.monto_total` / sum ranking total ×100 | Reconciled awarded supplier subtotals; order fallback when extract empty | Shared SICOP; positive ranked values only; unavailable without monetary coverage | [application](streamlit_app.py) |
| Executive anomaly count / rate | Positive-value procedures satisfying executive amount rules | Global >mean+2σ OR type >mean+2σ OR positive type value <mean-1.5σ; count / eligible positive-value procedures ×100 | Deduplicated `monto_total_crc` | Shared SICOP; minimum ten eligible procedures | [application](streamlit_app.py) |
| Amount anomaly threshold | Global upper reference for current amount basis | Mean +2×sample standard deviation | Positive nominal or annualized procedure values | Shared SICOP; local annualization in Anomalías; minimum ten | [application](streamlit_app.py) |
| Duration anomaly count | Positive observed award durations meeting configured conditions | Global/type upper +2σ; type lower -1.5σ; additional ≤3-day and window/duration >0.9 conditions | Prepared procedure dates/amounts | Shared SICOP; minimum ten positive durations; ≤3-day amount condition compares CRC with a days mean and requires validation | [application](streamlit_app.py) |
| Category leading-supplier share | Largest supplier amount as share of category order value | Largest grouped supplier amount / category amount ×100, rounded to one decimal | Order-derived supplier/category rows | Shared SICOP; positive amounts; category-concentration analysis requires ≥20 eligible rows | [application](streamlit_app.py) |
| Implemented category `hhi` | Squared-share index implemented in the anomaly view | Sum `(individual order-row amount / category total ×100)^2` | Order rows grouped by category | Not supplier-aggregated standard HHI; business interpretation requires validation | [application](streamlit_app.py) |
| Categories with anomalous concentration | Categories meeting configured concentration conditions | Count where leading share >60%, implemented `hhi` >4000, or one supplier and ≥3 distinct procedures | Order/category analytical frame | Same ≥20-row guard; not an approved competition finding | [application](streamlit_app.py) |
| Total unawarded procedures | Valid tender references absent from institution awards | Exclude all institution award IDs; deduplicate valid tender procedure IDs | Tender detail + awards | Institutional; local detail controls do not change top KPI | [application](streamlit_app.py), [status helper](procurement_status.py) |
| Reception / deserted / other / unavailable | Distribution of available unawarded statuses | Count classified status strings; unavailable explicitly identified | Tender detail + official contest status | Institutional; date-only fallback is reception, not deserted | [application](streamlit_app.py), [status helper](procurement_status.py) |
| Cartera percentage, Executive | Displayed reception share across a mixed award/unawarded universe | Institutional reception / (filtered awarded count + institutional unawarded count) ×100 | Summary award/status frames | Mixed scope; zero denominator gives zero; not a homogeneous filtered backlog rate | [application](streamlit_app.py) |
| Unique bidders | Identified suppliers participating in selected award procedures | `nunique` supplier ID after procedure/supplier-pair deduplication | Bid snapshots | Shared award procedure selection; missing IDs excluded | [application](streamlit_app.py) |
| Presentations / offered lines | Procedure-supplier participation pairs versus underlying rows | Pair-deduplicated length / raw selected bid length, respectively | Bid snapshots | Not two counts of the same grain; stage “offers” enrichment instead counts raw bid rows | [application](streamlit_app.py) |
| Mean award-cycle duration | Mean positive publication-to-firm-award days | Mean positive `fecha_adj - fecha_publicacion` | Awards + tender detail | Shared SICOP; does not extend to contract/order | [application](streamlit_app.py) |
| Mean offer window | Mean positive tender reception window | Mean positive closing-date minus publication-date days | Tender detail | Shared SICOP; missing/nonpositive observations excluded | [application](streamlit_app.py) |
| Mean contract duration | Mean positive converted procedure contract duration | Contract durations converted and averaged by procedure, then mean of positive values | Contracts | Shared SICOP; fixed year/month conversion | [application](streamlit_app.py) |
| Annualized procurement value | Value normalized to a 360-day duration basis | `monto_total_crc / (vigencia_dias / 360)` | Procedure value + contract duration | Local amount toggle; missing unless duration >0 | [application](streamlit_app.py) |
| Awarded value by inferred subaccount / executed CGR ratio | Nominal procurement value compared with reported expense execution for an inferred account | Sum distinct-procedure nominal value by assigned code; join CGR level-3 expense totals for selected years; awarded / executed ×100, rounded to one decimal | Classified SICOP procedures + CGR expense detail | Shared SICOP plus local confidence; CGR uses institution/years, not SICOP type/category; ratio unavailable unless executed >0. Not transaction reconciliation or fiscal execution percentage | [application](streamlit_app.py) |
| Faster-than-average count / percentage | Eligible award cycles below their category/type mean | Count duration <group mean; count / eligible records ×100 | Positive award durations and amounts | Shared SICOP; ≥5 total eligible records | [application](streamlit_app.py) |
| Average days below mean | Mean observed difference for faster cycles | Mean `(group mean - procedure duration)` among below-mean rows | Same cycle-ranking frame | Not a proven efficiency saving or causal benefit | [application](streamlit_app.py) |
| Observed total cycle and reference status | Publication-to-contract-notification duration and comparison | `fecha_contrato - fecha_pliego`; compare with configured type maximum | Raw detail + awards + contracts | Institutional valid-date rows; no purchase-order date; not guaranteed one row per procedure after joins | [timeline_analysis.py](timeline_analysis.py), [application](streamlit_app.py) |
| Monthly duration control limits | Descriptive reference around observed institutional cycle mean | Overall cycle mean ±2×overall standard deviation; monthly mean by publication month | Valid observed-cycle rows | Institutional; not a regulatory tolerance | [timeline_analysis.py](timeline_analysis.py) |
| Concentration, Marco | Top-ten share on complete-procedure order data | Top ten grouped supplier-name order totals / all complete-procedure order amounts ×100 | Unfiltered complete records + order/contract/registry join | Institutional; differs from supplier-subtotal executive basis | [application](streamlit_app.py) |
| Anomaly rate, Marco | Share of complete enriched rows carrying prepared anomaly flag | `es_anomalia == 1` rows / complete enriched row count ×100 | `enriched_complete` | Institutional, raw-row denominator; different rule and sample guard from Executive | [application](streamlit_app.py) |
| Estimated peer percentile helper | Position against a coded reference array, not measured peer distribution | Number of fixed-array values ≤current value ×100 / nine values | Hard-coded benchmark arrays | Helper is imported but not called by the current application; not a displayed live nine-municipality comparison | [legal_benchmarks.py](legal_benchmarks.py), [application](streamlit_app.py) |
| Expense budget / expense executed / income executed | Published CGR fiscal amounts | Corresponding source `*_million_crc` fields | CGR aggregate | Institution; latest selected year for top cards; million CRC | [cgr_budget_view.py](cgr_budget_view.py) |
| CGR expense execution | Published expense executed relative to budget | Executed expense / budgeted expense ×100 | CGR aggregate | Latest selected year; unavailable if budget is zero | [cgr_budget_view.py](cgr_budget_view.py) |
| CGR surplus / deficit | Reported fiscal surplus/deficit | Display source `surplus_deficit_million_crc`; not recomputed from SICOP | CGR aggregate | Latest selected year; partial-year warning as applicable | [cgr_budget_view.py](cgr_budget_view.py), [budget extractor](fetch_cgr_budget.py) |
| Account execution percentage | Account execution relative to its own budget | Executed / budgeted ×100, normalized to two decimals | CGR detail | Institution/year/flow/account; missing if zero budget; no cross-level summing | [normalize_cgr_budget_detail.py](normalize_cgr_budget_detail.py) |
| Displayed CGR accounts | Account rows matching detail controls | Length after year/flow/level/literal-search filters | CGR detail | Local account scope; not unique accounts across all years | [cgr_budget_view.py](cgr_budget_view.py) |
| Legal, Executive | Combined loaded legal-reference/metadata count, not judicial cases alone | Catalog law rows + selected-institution judicial rows + selected-institution CGR report rows | Legal CSVs | Shared SICOP filters do not apply; mixes national catalog and institutional metadata; unavailable on legal load error; not published to assistant | [application](streamlit_app.py), [legal loader](dashboard_presentation.py) |
| Laws / judicial cases / CGR reports | Loaded reference/metadata record counts | Catalog length; selected-institution case/report frame lengths | Legal CSVs | Top counts ignore shared SICOP filters and case-detail controls; unavailable on source-load error | [application](streamlit_app.py), [legal loader](dashboard_presentation.py) |
| Legal correlations / confidence | Explicit links generated from supported references, with coded strength labels | Count generated links; citation 0.95, shared procedure 0.90, same-institution/shared-law 0.70 | Legal catalog + cases + CGR reports | Institutional; not a probability, causal result, or legal adjudication | [application](streamlit_app.py) |
| Assistant period difference / relative change | Difference between two explicitly published period values | Second - first; relative change `(second-first)/first ×100` only if first >0 | Active-page published series | Missing periods unavailable; current month uses Costa Rica calendar, not last available month | [dashboard_assistant.py](dashboard_assistant.py), [README](README.md) |

**Recommendation:** approve each metric's owner, formula version, grain, rounding, coverage, exclusions, and decision use. These approval records are **To be documented / validation required.** Do not silently harmonize existing differing formulas in documentation.

## 10. Operations and Support

### Existing mechanisms

- GitHub Actions schedule: Tuesday 13:00 UTC / 07:00 Costa Rica; manual `workflow_dispatch`; one 30-minute job.
- Source-specific extraction logs and selected retries. For example, SICOP award requests retry selected HTTP failures; Nexus retries 429/selected 5xx but 404/non-JSON responses raise immediately.
- Budget and legal loaders surface explicit errors; saved views distinguish malformed storage/write failure; details report source availability.
- Data cache versions use file modification timestamps.
- Go-Live guide directs operators to Streamlit Cloud **Manage app** logs and post-deployment smoke checks.
- No repository-defined uptime alerting, centralized telemetry service, paging integration, or automated production health monitor is established.

Evidence: [workflow](.github/workflows/refresh-data.yml), [extractors](#17-repository-reference-map), [loaders](dashboard_presentation.py), [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md).

### Support triage guide

| Symptom | Repository-grounded first checks | Important caution |
|---|---|---|
| App does not load | Hosting logs, entry point/dependency environment, required data files, recent release | Revert-based rollback is documented; never treat cached rendering as proof of source freshness |
| One view errors | Required columns, source availability, source-specific schema, active filters | Error handling varies; retain error type/context without exposing sensitive values |
| Count/value appears different | Institution, shared/local scope, grain, amount basis, source fallback | Executive and Marco anomaly/concentration definitions intentionally differ in current code |
| Contract/order stage looks incomplete | Snapshot coverage and successful official export availability | Seven municipalities lack these files; not evidence of missing real-world contracts |
| Supplier totals missing | Extracted subtotal reconciliation and coverage, missing IDs, pending supplier lookups | A procedure total cannot safely be assigned to every multi-award supplier |
| Budget totals differ | Units, year/flow, hierarchy level, normalizer reconciliation | Do not sum parent/child accounts or compare YTD with full-year closure as equivalent |
| Refresh says partial/failed | Which sequential step ran, HTTP response, pagination/coverage, preserved slices | Nexus failure tolerance is not a complete-refresh guarantee |
| Saved view fails/disappears | JSON compatibility, filesystem writes, redeploy/session context | Local shared storage is not private or guaranteed durable |
| Legal reference absent | Metadata-only ingestion and available cited references | No generated link is not evidence of no legal issue |

### Recommended operational record

**Recommendation:** for each refresh or incident record source/institution/period, expected versus actual coverage, prior/new row and distinct-key counts, schema changes, missingness, reconciliation result, failed/retained slices, release commit, smoke-test evidence, and escalation outcome.

Do not record secrets, personal judicial details, or raw resolution text in incident/playbook examples.

The Go-Live guide recommends weekday checks and severity-based handling. Actual ownership, monitoring cadence, escalation channel, service targets, runbook permissions, and on-call coverage are **To be documented / validation required.**

## 11. Security and Access

This section documents identifiable controls and gaps; it is **not a security audit or assurance of security**.

| Area | Verified repository behavior | Documentation/validation needed |
|---|---|---|
| Authentication | No application-defined sign-in flow is identified; README says no dashboard user roles | Hosting-level access policy and identity provider: **To be documented / validation required.** |
| Authorization | No application role/permission model; assistant has a result allowlist | If roles are added, publisher permissions must restrict exposed results. Approved access matrix: **To be documented / validation required.** |
| Assistant isolation | Engine only receives published values/series; tests cover denied keys, unsupported questions, and no file/network/execution access | Not a replacement for authentication or a complete application security assessment |
| Secrets/configuration | Ignore rules exclude `.env` and Streamlit secret-value storage; no external AI credentials required | Secret inventory, custodians, rotation/access controls, hosting-only values: **To be documented / validation required.** No secret values were inspected or reproduced |
| Judicial privacy | Extractor intentionally leaves party names, resolution text, disputed amounts, and similar fields blank; UI directs users to official documents | Approved retention, privacy review, lawful-use policy, and handling of external documents: **To be documented / validation required.** |
| Supplier data | Public procurement supplier identifiers/names are consumed and may appear in exports | Public availability does not establish unrestricted downstream reuse; policy review required |
| Saved views | Local-server JSON shared across users; explicit overwrite/delete confirmations; atomic replacement | No per-user ownership, durability guarantee, or multiworker transaction isolation |
| Workflow permissions | Workflow requests `contents: write` to commit updated data | Repository protections, approval controls, and hosting/deployment administration are outside checked-in configuration |

Evidence: [README safeguards](README.md), [assistant](dashboard_assistant.py), [assistant tests](test_dashboard_assistant.py), [ignore rules](.gitignore), [Nexus privacy fields](fetch_nexus_cases.py), [saved storage](export_reporting.py), [workflow](.github/workflows/refresh-data.yml).

**Recommendation:** document access separately for end users, code maintainers, data-refresh operators, and hosting administrators. Do not convert technical components or intended personas into invented security roles.

## 12. Testing and Quality Assurance

### Existing tests and utilities

The original baseline contains **117 test methods across 12 unittest modules**. The subsequent load-performance work adds 11 regressions in [test_performance.py](test_performance.py); all **128 tests across 13 modules** passed during that validation. See the [performance report](APP_PERFORMANCE_OPTIMIZATION.md) for the measurement scope; these results are not a guarantee for future changes.

| Existing test area | Evidence and actual emphasis |
|---|---|
| Assistant engine | [test_dashboard_assistant.py](test_dashboard_assistant.py): published-result fidelity, scopes, stable rankings, comparisons, missing/zero periods, ambiguity/refusal, allowlists, no external execution |
| Assistant application/UI | [test_dashboard_assistant_app.py](test_dashboard_assistant_app.py), [test_dashboard_assistant_ui.py](test_dashboard_assistant_ui.py): AppTest context/filter/units, pages, dialogs, suggestions, clear/dismiss/reset |
| Navigation | [test_dashboard_navigation.py](test_dashboard_navigation.py): main/legal tabs, active context, launcher placement, no external model-provider imports |
| Shared layout | [test_dashboard_layout.py](test_dashboard_layout.py): wrapping, gauges, outside text, preserved plot data/ranges, supplier facets |
| High-priority UX/helpers | [test_high_priority_ux.py](test_high_priority_ux.py): source-aware lookup, zero/missing formatting, TXT results, legal load failure, observed contract endpoint, app rendering |
| Remaining UX | [test_remaining_ux.py](test_remaining_ux.py): saved-view schema/atomic write failure, filter semantics, AppTest UX behavior |
| Load performance | [test_performance.py](test_performance.py): all-snapshot supplier/date equivalence, cache dependencies/capacity/copy isolation, uncached failures, and completion of duration analysis without caught processing errors |
| Procurement status | [test_procurement_status.py](test_procurement_status.py): mixed dates, valid identifiers, official/fallback classifications |
| Account classification | [test_cgr_account_classifier.py](test_cgr_account_classifier.py): action-aware matching, category reassignment, classification columns |
| CGR report parsing | [test_fetch_contraloria_reports.py](test_fetch_contraloria_reports.py): source-page parsing/institution matching |
| Nexus extraction | [test_fetch_nexus_cases.py](test_fetch_nexus_cases.py): identifiers, citations, relevance, metadata, pagination |
| Supplier extraction | [test_fetch_sicop_proveedores.py](test_fetch_sicop_proveedores.py): awarded-supplier parsing and source amounts |
| Runtime data validation | [normalizer](normalize_cgr_budget_detail.py), [budget loader](cgr_budget_view.py): schema/key/coverage and financial reconciliation, distinct from unittest coverage |
| Rendered layout utility | [validate_dashboard_layout.py](validate_dashboard_layout.py): owned Edge/CDP browser capture, route navigation, screenshots and geometry |

### Visual and responsive validation

The utility covers 1920×1080, 1440×900, 1366×768, 768×1024, and 390×844. It measures overflow, container boundaries, KPI row heights, truncation, chart clipping/collisions, column overlap, dialog bounds, and runtime exceptions.

Existing README commands, from the parent workspace with checkout named `streamlit_app`:

```powershell
python .\streamlit_app\validate_dashboard_layout.py --phase after --expand --strict
python .\streamlit_app\validate_dashboard_layout.py --phase panels --panels --strict
python -m unittest streamlit_app.test_dashboard_layout
```

They require the owned local app on port 8527 and separate Edge DevTools endpoint on port 9237. The utility writes evidence to the parent workspace's layout-validation directory, not a tracked repository screenshot collection.

**Limitation:** this documentation task did not launch/render the app or perform new visual validation. Existing tool/test coverage does not certify every institution, data-dependent state, screen reader, or user journey. Screenshots must be visually inspected in addition to geometry checks.

### Recommended release/refresh checklist

- [ ] Run affected helper and AppTest tests; record commands, environment, actual results, and exceptions.
- [ ] Verify each changed view and its empty/unavailable state.
- [ ] Check all nine institution selections when a shared loader/model changes.
- [ ] Validate raw rows versus distinct keys, duplicate behavior, coverage, missing IDs/dates, and retained history.
- [ ] Reconcile CGR lines/top-level totals and preserve units/hierarchy.
- [ ] Compare UI, export, detail, and assistant values/scopes.
- [ ] Check shared/local filter resets, saved-view compatibility, dialogs, and source links.
- [ ] Render changed routes at the five sizes; inspect screenshots and measured geometry.
- [ ] Perform documented hosting smoke checks after deployment.

**Recommended future tests, not current guarantees:** end-to-end refresh failure/partial-publication tests, fiscal-year rollover labels, full source-contract fixtures, backlog input completeness, duration amount-unit checks, supplier-aggregated HHI validation, concurrency/durability, and assistive-technology equivalence.

The sole checked-in Actions workflow refreshes data; it does not run the application unittest suite as a release gate. Evidence: [workflow](.github/workflows/refresh-data.yml), [README](README.md).

## 13. Deployment and Release Management

### Documented release path

```mermaid
flowchart LR
    CHANGE["Application or verified data changes"] --> CHECK["Local validation + functional approval"]
    CHECK --> GIT["Commit / push production branch"]
    JOB["Scheduled/manual refresh job"] --> DATA["Commit changed snapshots"]
    DATA --> GIT
    GIT --> CLOUD["Documented Streamlit Cloud automatic build/deploy"]
    CLOUD --> SMOKE["Open app, check views, filters, downloads, details, logs"]
    SMOKE --> DECISION["Accept release or use revert-based rollback"]
```

The local approval path is the Go-Live guide's prescribed process, not a demonstrated automated enforcement. The refresh workflow's data commit path does not include the full application test/approval gate.

| Release concern | Repository-confirmed information |
|---|---|
| Hosting | Streamlit Cloud described in the Go-Live guide; exact account/app binding is not checked in |
| Branch/versioning | Guide describes production from the principal branch; Git commits provide change identifiers. No semantic release/version automation identified |
| Build | Python dependencies and Streamlit application; no separate front-end bundle |
| Data automation | Tuesday/manual workflow runs extractors, detects tracked data changes, commits CSV/Parquet/raw JSON, and pushes |
| Post-release checks | No traceback, institution switching, main views, CSV download, valid procedure detail, hosting logs |
| Rollback | Identify stable commit, revert problematic change, push reversal, verify automatic redeploy and smoke checks |
| Change records | Guide recommends what/why/risk/validation and conventional commit prefixes; these are recommendations, not enforced configuration |
| Environments | Separate dev/test/staging/production deployments and environment-specific configurations are **To be documented / validation required.** |
| Release control | Owners, approvals, branch protections, release windows, and rollback authority are **To be documented / validation required.** |

**Recommendation:** preserve the prior verified data snapshot when a source fails, publish only explicitly validated slices, and state which sources remain old. Do not describe a code-only deploy as a complete data refresh, or a refresh as a successful live deployment without checking the hosted app.

**Rollback considerations:** application and data changes share Git history; choose a reversal that restores compatible schemas and preserves intended verified data. Generated local saved views and browser-session history are not a repository-backed recovery plan.

Evidence: [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md), [workflow](.github/workflows/refresh-data.yml), [latest source publication record](README.md), [saved storage](export_reporting.py).

## 14. Known Limitations and Technical Debt

These are source-supported limitations/conflicts, not speculative diagnoses or approved change requests.

| Limitation / conflict | Evidence and consequence |
|---|---|
| Legacy contract/order endpoints failed; replacements pending | [Latest README refresh](README.md) documents HTTP failures and the new official email-notification export flow. Existing snapshots are retained; no replacement export integration is implemented |
| Uneven source-family coverage | [Data](data/) has contract/order/registry files only for Montes de Oca and San José; León Cortés lacks tender detail. Stage/timing and order-based supplier analyses cannot be treated as equally complete across municipalities |
| Partial Nexus refresh | [README](README.md) documents six successful municipality slices and retained San José/Belén/Heredia snapshots. Current case coverage is not a simultaneous fresh crawl of all nine |
| Metadata is not full audit/legal analysis | [CGR extractor](fetch_contraloria_reports.py) leaves finding/severity/amount/recommendation fields unavailable; [Nexus extractor](fetch_nexus_cases.py) excludes text/parties. Correlation absence cannot rule out relevant evidence |
| Stale documentation scope/counts | [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md) lists MEP and two municipalities; current [application](streamlit_app.py)/[README](README.md) configure nine municipalities. Earlier README account totals are 13,064; latest refresh/data show 13,086. Some earlier filter wording is broader than implemented shared filters |
| Regulatory reference conflict | [Benchmark module](legal_benchmarks.py), Marco content, guidance, and TXT references label LGCP as 8764; [legal catalog](data/sinalevi_sample.csv) includes Ley 9986. Authority/correctness cannot be established from these inconsistent artifacts; legal review required |
| Different anomaly/concentration definitions | Executive, Gasto amount/duration analyses, prepared `es_anomalia`, and Marco use different eligibility, formulas, grains, supplier bases, or risk bands. See [application](streamlit_app.py) and [section 9](#9-metrics-and-kpi-definitions); do not promise identical results |
| Accelerated-cycle guidance conflicts | [Guidance](interpretation_guidance.py) describes <50% of typical time; [benchmark indicator](legal_benchmarks.py) mentions <25%; active [ranking](streamlit_app.py) uses below category/type observed mean |
| Mixed-scope executive cartera | Numerator/unawarded records are institutional; awarded denominator component is filtered. [Application captions](streamlit_app.py) explicitly warn against interpreting it as a homogeneous filtered rate |
| Duration analysis ends at contract | [Timeline helper](timeline_analysis.py) has no order date; publication/award/contract joins can produce multiple valid-date rows. Neither full order-stage timing nor unique-procedure cycle counts should be assumed |
| Backlog completeness issue | [calculate_cycle_times](timeline_analysis.py) returns only rows with award and contract dates; [duration page](streamlit_app.py) passes those rows to `get_backlog_procedures`, which searches for missing award/contract dates. Its resulting empty backlog is not evidence that no pending procedures exist; the separate open-stage views remain the appropriate source |
| Duration “high amount” unit comparison | In [duration anomaly conditions](streamlit_app.py), the ≤3-day rule compares `monto_total_crc` with `global_mean` measured in days. This is implemented but not a defensible approved high-value threshold without correction/validation |
| Category HHI is order-row based | [Anomaly code](streamlit_app.py) squares individual order-row percentage shares instead of first aggregating supplier shares. Do not present it as validated conventional supplier HHI |
| Estimated peer arrays | [build_peer_comparison_data](legal_benchmarks.py) uses fixed estimated arrays, not contemporaneous calculations across the nine municipalities |
| Fiscal completeness labels need maintenance | [Detail normalizer](normalize_cgr_budget_detail.py) labels maximum stored year `current_year_to_date`; labels do not automatically certify fiscal closure as the calendar advances |
| Procurement/default-value limitations | [prepare_data](streamlit_app.py) uses numeric zero/one fallbacks and order/API precedence. Source amounts and dates require quality review; values are not verified fiscal payments |
| Supplier coverage/reconciliation | [Supplier processing](streamlit_app.py) can leave unreconciled multi-supplier amounts unavailable. Concentration covers attributable ranked amounts, not necessarily all procurement value |
| Historical XLSX replacement risk | [Hacienda utility](fetch_hacienda_datasets.py) writes fixed historical detail/bids directly, rather than preserving newer slices via a general merge |
| Shared local saved views | [Storage](export_reporting.py) has atomic replacement but no user ownership, multiworker transactions, or guaranteed cloud durability |
| Testing/dependency reproducibility | [Workflow](.github/workflows/refresh-data.yml) has no unittest release gate; [requirements](requirements.txt) use minimums, not a lockfile. Ingestion/visual-validation dependencies have separate installation assumptions |
| UI maintenance coupling | Large [application script](streamlit_app.py) combines preparation/rendering and CSS targeting Streamlit DOM selectors; component-version changes require targeted UX/regression checks |
| Formal accessibility/analytical approvals incomplete | [README](README.md) explicitly leaves UX-04, UX-16, and UX-21 awaiting specialists; no conformance or user-testing certification is established |
| Some legacy helper descriptions overstate formats | [Export module](export_reporting.py) introductory wording mentions PDF, but actual implemented/report filename paths produce CSV/TXT. PDF is not a confirmed feature |

This guide records these issues without changing application behavior, data, or historical documentation.

## 15. Future Enhancements

### Existing pending work found in the repository

| Documented item | Evidence | Status qualification |
|---|---|---|
| UX-04 legal-reference validation | [README](README.md) | Explicitly blocked pending specialists; not proof of an approved implementation plan |
| UX-16 analytical definitions/threshold approval | [README](README.md) | Explicitly awaiting relevant validation |
| UX-21 assistive-technology chart equivalence | [README](README.md) | Explicitly awaiting specialist work |
| Failed Nexus municipality slices and legacy exports | [Refresh history](README.md) | Source recovery/export availability pending; no guaranteed delivery schedule or approved replacement design |
| Historical supplier monetary backfill | [README](README.md), [supplier CLI](fetch_sicop_proveedores.py) | Existing resumable capability, not evidence that full historical coverage has been completed |

### Potential recommendations, not approved functionality

- Validate/correct the specific calculation and source-state limitations in section 14.
- Define authoritative metric/rule owners and a reproducible dictionary/approval process.
- Standardize setup/testing, dependency reproducibility, and release validation gates.
- Establish durable access-controlled saved preferences only if ownership/persistence requirements justify it.
- Introduce explicit per-source refresh outcomes and approved operational monitoring.
- Consider centralized institution configuration if repeated registries become a maintenance problem.

**Recommendation register template:** item; why it matters; repository evidence; proposed owner; acceptance criteria; dependencies; decision/status; validation plan. Owners, funding, priority, and delivery commitments are **To be documented / validation required.**

Do not promote comments, helper names, recommendations, or blocked items into an approved roadmap.

## 16. Glossary

| Term | Meaning in this application |
|---|---|
| SICOP | Costa Rica's public procurement source system used for procedures, awards, and supplier references |
| Adjudicación firme | Firm-award record/date used by principal procurement analyses |
| Pliego | Tender detail/conditions supplying descriptions and publication/reception dates |
| Cartel / `no sicop` | SICOP source identifier distinct from the displayed procedure number |
| Oferente | Bid participant; not necessarily an awarded supplier |
| Adjudicatario | Awarded supplier represented in official award-page extracts |
| Cédula institución / proveedor | Source identifier used for institution/supplier matching; maintain as text |
| Contrato / orden de pedido | Related source records used to infer available chain stages |
| Completo | Application's contract-plus-order presence state, not proof of payment or completed service |
| CRC / colones | Costa Rican currency; distinguish whole CRC from million-CRC displays |
| CGR | Contraloría General de la República; budget and fiscalization metadata source |
| SIPP | CGR Sistema de Información sobre Planes y Presupuestos |
| INGRESO / EGRESO | Income / expense account-detail flows |
| Subcuenta CGR | Expense account code; SICOP assignments are inferred, not official ledger transactions |
| SINALEVI | Legal-reference source named by the curated catalog/view |
| Nexus PJ | Poder Judicial public search used for resolution metadata |
| Correlación legal | Rule-based reference link; not statistical causality or legal responsibility |
| LGCP | Legal acronym used by configured content; inconsistent law-number references require specialist validation |
| SLA / duración de referencia | Configured cycle comparison values, not independently verified legal limits |
| Cartera / backlog | Context-dependent pending/reception indicator; denominators and completeness differ |
| Anomalía / σ | Statistical rule match / standard deviation; not fraud evidence |
| HHI | Squared-share index label; the anomaly view's row-level implementation requires validation |
| Anualizado | Value normalized using contract duration and a 360-day basis; not a forecast |
| YTD / current_year_to_date | Partial-year designation, not full fiscal closure |
| Catalog / Context | Explicit page-local assistant result collection and its filter/scope fingerprint |
| Snapshot / Parquet | Stored source-data version / columnar file format read by the app |
| AppTest / CDP | Streamlit application testing API / browser DevTools protocol used by the visual utility |

Evidence: [application](streamlit_app.py), [glossary definitions](interpretation_guidance.py), [extractors and model helpers](#17-repository-reference-map).

## 17. Repository Reference Map

| Area | Purpose | Key Repository Files/Folders |
|---|---|---|
| UI/orchestration | Navigation, filters, preparation, metrics, charts, dialogs | [streamlit_app.py](streamlit_app.py) |
| Budget UI | Fiscal aggregates, account hierarchy, local controls | [cgr_budget_view.py](cgr_budget_view.py) |
| Presentation/design | Shared figure formatting, currency/source states, theme/branding | [dashboard_presentation.py](dashboard_presentation.py), [.streamlit/config.toml](.streamlit/config.toml), [assets](assets/), [logo](assets/fa_logo.svg) |
| Assistant | Published results, deterministic question processing, dialog | [dashboard_assistant.py](dashboard_assistant.py), [dashboard_assistant_ui.py](dashboard_assistant_ui.py) |
| Data | Institution-prefixed Parquet, legal CSVs, budgets, raw accounts | [data](data/), [CGR raw yearly JSON](data/cgr_detail_raw/) |
| Business logic | Status, inferred accounts, timing, configured context | [procurement_status.py](procurement_status.py), [cgr_account_classifier.py](cgr_account_classifier.py), [timeline_analysis.py](timeline_analysis.py), [legal_benchmarks.py](legal_benchmarks.py) |
| Procedure detail | Source chain, timelines/flags, related procedures | [drill_through.py](drill_through.py) |
| Reporting/persistence | CSV/TXT, local named filter views | [export_reporting.py](export_reporting.py) |
| SICOP ingestion | Award/status/legacy adapters and supplier extraction | [refresh_data.py](refresh_data.py), [fetch_sicop_proveedores.py](fetch_sicop_proveedores.py) |
| Historical ingestion | Hacienda detail and bid publications | [fetch_hacienda_datasets.py](fetch_hacienda_datasets.py) |
| Budget ingestion/validation | SIPP extraction and normalized account reconciliation | [fetch_cgr_budget.py](fetch_cgr_budget.py), [normalize_cgr_budget_detail.py](normalize_cgr_budget_detail.py) |
| Legal metadata ingestion | CGR reports and judicial metadata | [fetch_contraloria_reports.py](fetch_contraloria_reports.py), [fetch_nexus_cases.py](fetch_nexus_cases.py) |
| Guidance/documentation | User interpretation, existing architecture/operational notes | [interpretation_guidance.py](interpretation_guidance.py), [quick-start HTML](observador_quick_start_guide.html), [README](README.md), [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md), [this playbook](APP_PLAYBOOK_GUIDE.md) |
| Testing | Twelve regression modules; rendered layout utility | [test catalog](#12-testing-and-quality-assurance), [validate_dashboard_layout.py](validate_dashboard_layout.py) |
| Configuration | Runtime minimums, theme, ignored sensitive/local files | [requirements.txt](requirements.txt), [.streamlit/config.toml](.streamlit/config.toml), [.gitignore](.gitignore) |
| Deployment/refresh | Sequential scheduled extraction and data publication; documented hosting release | [refresh-data.yml](.github/workflows/refresh-data.yml), [Go-Live guide](GUIA_GO_LIVE_DASHBOARD_ES.md) |

## 18. Playbook Maintenance

**Recommendation:** treat this guide as a version-controlled companion to the application. Documentation responsibilities and enforcement are **To be documented / validation required.**

| Change trigger | Sections to update | Required evidence to collect |
|---|---|---|
| Data source or schema changes | 2, 3, 7, 10, 11, 14, 17 | Endpoint/resource type, field mappings, grain/keys, coverage, privacy, refresh failure behavior |
| KPI changes | 3, 8, 9, 12, 14 | Formula, unit, eligible denominator, exclusions, rounding, comparative test results, owner approval |
| UI/navigation/filter changes | 4, 5, 6, 12, 17 | Actual routes/controls, scope, journeys, exports/assistant consistency, rendered validation |
| Business-rule changes | 3, 8, 9, 12, 14 | Old/new rule, authority/approval, edge cases, behavior and test impact |
| New features | 1, 4, 5, 6, 7, 12, 15 | Purpose, inputs, processing, outputs, dependencies, support needs, implemented versus proposed status |
| Architecture changes | 2, 3, 7, 10, 11, 13, 17 | Real components/boundaries, configuration, access model, operational/deployment evidence |
| Deployment or refresh changes | 3, 7, 10, 12, 13 | Workflow commands/options, environment, permissions, atomicity, validation, rollback |
| New institutions/periods | 1, 3, 4, 7, 12, 14 | All registries/source families, normalizer assumptions, coverage and comparative checks |
| Resolution of knowledge gaps | Relevant sections and 19 | Named role approval or official reference; preserve uncertainty if still unconfirmed |

### Maintenance checklist

- [ ] Update evidence links alongside code/configuration/data changes.
- [ ] Recheck counts from current snapshots; distinguish rows, procedures, suppliers, cases, and links.
- [ ] Keep retrieval date, file modification, cache lifetime, source schedule, and fiscal completeness separate.
- [ ] Update all view-specific definitions rather than silently treating similar labels as interchangeable.
- [ ] Synchronize diagrams with actual deployment/data boundaries.
- [ ] Record removed/changed features and migration effects on saved filters/exports.
- [ ] Preserve a clear distinction between verified behavior, recommendations, and unresolved knowledge.
- [ ] Check local relative links, headings, and examples; never paste secret values.
- [ ] Perform a second evidence pass before approving the updated playbook.
- [ ] Record the baseline commit, sections reviewed, validator/test evidence, reviewer role, and outstanding limitations.

**Review record template:** change/commit; sections affected; source references; validator/tests and actual results; business/data/security/UX approvals where applicable; unresolved gaps; next review trigger. Approval identities and cadence are **To be documented / validation required.**

## 19. Missing Documentation / Knowledge Gaps

- [ ] **Formal product name, accountable application owner, and approved mission. To be documented / validation required.**
  - **Why:** multiple current names exist; support and change decisions need accountable ownership.
  - **Suggested owner/source:** application sponsor/product owner; existing titles and README as starting evidence.

- [ ] **Approved personas, business questions, decision rights, and measured success criteria. To be documented / validation required.**
  - **Why:** intended audiences are partly documented, but organizational decisions/value targets are not.
  - **Suggested owner/source:** product owner, municipal business stakeholders, user research.

- [ ] **Hosting account, branch/entry-point binding, environments, and administrators. To be documented / validation required.**
  - **Why:** source documentation describes Streamlit Cloud but not a reproducible hosting inventory.
  - **Suggested owner/source:** deployment owner; actual Streamlit Cloud app settings and approved environment inventory.

- [ ] **Approved access matrix and any hosting-level authentication. To be documented / validation required.**
  - **Why:** personas and assistant allowlists are not application authorization.
  - **Suggested owner/source:** security/hosting owner; access settings and organizational policy.

- [ ] **Validated regulatory references, procedure thresholds, duration limits, and escalation authority. To be documented / validation required.**
  - **Why:** repository law-number and accelerated-cycle references conflict; configured limits are not legal certification.
  - **Suggested owner/source:** qualified procurement/legal specialists; current official legal sources and approved written interpretation.

- [ ] **Approved metric/rule dictionary, source precedence, denominators, risk bands, annualization, HHI, and duration anomaly condition. To be documented / validation required.**
  - **Why:** differing definitions and unit/grain limitations affect comparability and decision use.
  - **Suggested owner/source:** analytical/business metric owners; section 9 formulas and corresponding code/tests.

- [ ] **Backlog completeness definition and trustworthy input universe. To be documented / validation required.**
  - **Why:** current observed-cycle helper removes the missing-stage records the backlog helper seeks.
  - **Suggested owner/source:** procurement/data owners and developer; timeline call chain and official stage sources.

- [ ] **Official replacement legacy contract/order exports and approved acquisition process. To be documented / validation required.**
  - **Why:** retired endpoints and incomplete source families prevent comparable chain analysis.
  - **Suggested owner/source:** data steward/SICOP source administrator; official export files or approved download links.

- [ ] **Per-source completeness/freshness expectations, retained-slice policy, and reconciliation approval. To be documented / validation required.**
  - **Why:** weekly scheduling does not guarantee a fresh, complete all-source snapshot.
  - **Suggested owner/source:** data operations owner and source stewards; extraction logs, snapshot inventories, source contracts.

- [ ] **Fiscal-close and year-rollover procedure. To be documented / validation required.**
  - **Why:** partial labels and normalizer assumptions need deliberate maintenance as years advance.
  - **Suggested owner/source:** finance/data owner; official SIPP reporting status and normalization controls.

- [ ] **Full data dictionary with source contracts, retention, and schema-change policy. To be documented / validation required.**
  - **Why:** runtime columns and transformations are known, but approved business contracts are not complete.
  - **Suggested owner/source:** data steward and application maintainer; section 3 template, source schemas, official publications.

- [ ] **Privacy, lawful reuse, retention, and downstream export policy. To be documented / validation required.**
  - **Why:** public supplier identifiers and external judicial documents still require appropriate handling.
  - **Suggested owner/source:** privacy/legal owner; source terms and organizational data-handling policy.

- [ ] **Reproducible local setup, supported runtimes, dependency strategy, and standard full-suite command. To be documented / validation required.**
  - **Why:** requirements, CI runtime, and directory-sensitive test examples do not constitute one complete onboarding process.
  - **Suggested owner/source:** developer maintainer; validated setup/test environment and CI configuration.

- [ ] **Operational ownership, support channel, severity targets, monitoring, escalation, and recovery objectives. To be documented / validation required.**
  - **Why:** the Go-Live guide proposes practices without identifying actual service commitments or responders.
  - **Suggested owner/source:** application operations/support owner; approved service runbook.

- [ ] **Saved-view privacy, persistence, concurrency, and backup requirements. To be documented / validation required.**
  - **Why:** local atomic JSON is not durable per-user storage or transaction isolation.
  - **Suggested owner/source:** product/hosting/data owners; actual usage and persistence requirements.

- [ ] **Accessibility validation, assistive-technology chart alternatives, and user acceptance evidence. To be documented / validation required.**
  - **Why:** implementation provisions and geometry checks do not establish conformance or usability certification.
  - **Suggested owner/source:** accessibility/UX specialists and representative users; pending UX-21 and documented test evidence.

- [ ] **Release approvals, branch protections, rollback authority, and verified production smoke-test record. To be documented / validation required.**
  - **Why:** the documented release process is not proof of enforced gates or owner sign-off.
  - **Suggested owner/source:** release/repository administrators; branch settings and approved release records.

- [ ] **Approved enhancement roadmap and playbook review ownership/cadence. To be documented / validation required.**
  - **Why:** pending validation and suggested improvements should not become assumed commitments.
  - **Suggested owner/source:** product owner and maintainers; formally approved backlog and documentation governance.

---

**Completion standard:** the formal playbook is ready for approval when material gaps have an accountable owner and validated answer, metrics/rules have agreed definitions, source coverage and operational limits are explicit, and evidence links plus release/user/developer instructions have been verified against the current implementation.
