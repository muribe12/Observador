# Dashboard Guide: Costa Rica Public-Spending Observatory

Repository assessment: 6 November 2026; updated after removing the main dashboard's AI agent. UI names below retain the application's Spanish labels.

**Evidence classifications**

- **Confirmed:** directly supported by inspected code, configuration, or local datasets. This confirms implementation, not successful operation of a hosted service.
- **Inferred:** a reasonable business interpretation, not an explicitly approved requirement.
- **Not determined:** the repository does not establish the answer.

**Scope:** recursive inventory of project-owned files, followed by cross-reading application entry points, supporting modules, ingestion scripts, SQL, documentation, tests, and dataset schemas/aggregate coverage. Virtual environments, generated caches, Git internals, and secret configuration values are not documentation sources. Local data was read without refreshing sources or modifying databases. No browser/runtime or hosted-deployment validation was performed.

## 1. Executive Overview

**Confirmed:** the principal application is the **Observatorio de Transparencia, Ética Pública y Fiscalización Democrática del Gasto Público**, a Spanish-language Streamlit dashboard. It brings together municipal procurement, budget execution, and legal-reference information. It supports exploring awards, suppliers, tender stages, unusual amounts or durations, CGR budgets, judicial resolutions, and fiscalization reports. Evidence: [main application][app], [application README][readme].

**Inferred audience and value:** municipal leadership, procurement and finance teams, analysts, auditors, and public-transparency users can use it to identify where to investigate and support evidence-based oversight. It is not a determination of misconduct or a substitute for official records.

**Main questions supported by implemented views:**

- How much procurement value is recorded, in which categories, and with which suppliers?
- Which procedures have unusual values, durations, or incomplete recorded stages?
- How do published budgets and executed income/expenses evolve?
- What official legal, judicial, and fiscalization references are available for the institution?

**Confirmed coverage:** nine municipalities; CGR fiscal years 2020–2026; procurement history varies by municipality, with local firm-award dates ending in September 2026. Current-year budget figures are partial. **Procurement award/order values are not the same measure as budget execution or cash paid.** Evidence: [snapshot directory][data], [data preparation][app], [CGR view][budget].

## 2. Dashboard at a Glance

| Aspect | Finding |
|---|---|
| Purpose | **Confirmed:** explore municipal procurement, fiscal budgets, and related legal references. |
| Audience | **Inferred:** leadership, dashboard users, procurement/finance teams, analysts, auditors, and transparency users. |
| Main platform | **Confirmed:** Python, Streamlit, pandas, Plotly; the principal app reads local Parquet/CSV files without requiring PostgreSQL. |
| Institutions | **Confirmed:** Montes de Oca, San José, Desamparados, Pérez Zeledón, Belén, Heredia (Cantón Central), Goicoechea, León Cortés, and Moravia. Default selection: Montes de Oca. |
| Main views | **Confirmed:** Resumen Ejecutivo; CGR Presupuesto; Gasto; Marco Legal y Contexto; Duración de Procesos; Adjudicaciones abiertas por etapa; Correlaciones Legales; Glosario. |
| Main KPIs | **Confirmed:** recorded procurement amount, distinct procedures/suppliers, statistical anomalies, supplier concentration, reception-of-offers counts, budget execution, and loaded legal records. |
| Common controls | **Confirmed:** institution, year, product category, and procedure type. Filter scope differs by view; see section 5. |
| Refresh | **Confirmed definition:** Tuesday 13:00 UTC / 07:00 Costa Rica, plus manual dispatch. This is snapshot reporting, not a live feed. Actual hosted schedule execution is **Not determined**. |
| Export/investigation | **Confirmed:** CSV downloads, a text report, manual procedure lookup, supplier detail, and saved filter descriptions. |

Evidence: [main application][app], [requirements][requirements], [workflow][workflow], [export helpers][exports].

### Coverage observed in local snapshots

These are file observations, not current online totals or guarantees of complete source coverage.

| Dataset | Confirmed local coverage |
|---|---|
| Firm-award dates | San José and Montes de Oca: 2020–September 2026; the other seven municipalities: 2021–September 2026. Raw award rows are not necessarily unique procedures. |
| Contracts, purchase orders, supplier catalog | Files present for San José and Montes de Oca only. All nine have awards, awarded-supplier files, offers, and official-status files. León Cortés has no standalone tender-detail Parquet file. |
| CGR budget aggregates | 63 institution/year records: nine municipalities × seven years, 2020–2026. |
| CGR budget account detail | 13,064 hierarchical account rows: 3,931 income and 9,133 expense rows. These must not be summed across hierarchy levels. |
| Legal catalog | Six curated legislative/regulatory records; not the complete SINALEVI corpus. |
| Judicial resolutions | 655 metadata records; observed resolution dates 1994–2026. |
| CGR fiscalization | 76 report-metadata records; observed report dates 2003–2026. No report rows for León Cortés in the inspected snapshot. |

Evidence: [data files][data], [README coverage notes][readme]. Procurement and legal coverage are not uniformly aligned to the same years.

## 3. Data Sources

### 3.1 SICOP procurement and official contest status

**Confirmed.** Source type: public procurement APIs, downloadable CSV/ZIP exports, and final-award records from SICOP.

- **Data included:** final awards, contracts, purchase-order lines, tender details, supplier catalog, awarded suppliers, offers, and official contest statuses. Legacy extraction also handles clarifications and appeals; the principal app does not load those as separate analytical tables.
- **Important entities/fields:** procedure number and SICOP identifier; firm-award/publication/closing dates; procedure type; description; supplier ID/name; contract number; purchase-order amount, currency, and exchange rate; official contest status.
- **Ingestion:** the app-local refresh script downloads/merges institution-specific Parquet files. Awarded-supplier extraction parses official final acts, excluding absolutely annulled supplier blocks. The API's procedure totals and supplier subtotals are distinct data products.
- **Transformations/model connection:** normalize column names; validate procedure identifiers during refresh; retain historical procedures outside refreshed results; enrich awards by procedure; aggregate order lines; join suppliers through contracts or final-award supplier records.
- **Currency:** order amounts use the recorded exchange rate. Supplier extraction can infer a USD rate from reconciled procedure totals, subject to a 100–1000 acceptance range; unsupported conversion is left unavailable, not fetched from an external FX service.
- **Refresh:** incremental defaults to 90 days. `--full` requests five years for legacy exports, but the normal award API request is clamped to 365 days. Specific historical API-only modes split longer history into annual windows.
- **Dashboard usage:** executive summary, procurement analysis, suppliers, durations, open stages, and procedure lookup.

Evidence: [refresh script][refresh], [supplier extractor][supplierfetch], [main model preparation][app], [status helper][status].

### 3.2 Hacienda / datos.go.cr SICOP datasets

**Confirmed.** Source type: published XLSX open-data files; these are an additional distribution route for SICOP data, not a separate measure of municipal budget execution.

- **Data included:** tender descriptions, procedure type/modality, buying unit, publication/opening/closing dates; offer supplier IDs, submission dates, eligibility, and status.
- **Ingestion:** download XLSX, filter institution ID, rename columns to dashboard-compatible names, and write tender-detail/offer Parquet files. Offers are deduplicated by complete-row equality.
- **Model connection:** procedure number enriches awards and connects offer submissions to the selected procurement procedures.
- **Refresh/coverage:** the UI describes offer coverage as 2022–2024. The weekly workflow does not invoke this XLSX extraction script; automatic renewal of this historical coverage is **Not determined**.
- **Dashboard usage:** Gasto → Oferentes, tender descriptions/categories, offer windows, and Sin Adjudicar.

Evidence: [Hacienda extractor][hacienda], [README][readme], [Oferentes implementation][app], [workflow][workflow].

### 3.3 CGR-SIPP budget and execution

**Confirmed.** Source type: official public SIPP interface, automated with Playwright.

- **Data included:** institution/year income and expense budgets, executed income/expenses, balances, surplus/deficit, and hierarchical account detail.
- **Entities/fields:** `institution_id`, `fiscal_year`; detail adds `flow`, `account_code`, `account_description`, and `account_level`. Source/retrieval metadata and partial-year markers are retained.
- **Ingestion:** yearly raw JSON extracts → aggregate CSV/Parquet and normalized detail CSV/Parquet. The default fetch targets the current calendar year; historical years remain in the stored datasets.
- **Transformations:** parse Spanish-formatted values; preserve published millions of CRC and create integer CRC columns; calculate execution percentages; validate account reconciliation and top-level totals against aggregates.
- **Model connection:** institution legal ID and fiscal year align the budget view with procurement selections. The procurement-to-account association is an inferred, rule-based classification, not an official transaction/account reconciliation.
- **Refresh:** weekly workflow refreshes the current fiscal year and normalizes detail. The inspected 2026 records are marked `current_year_to_date`.
- **Dashboard usage:** CGR Presupuesto and Gasto → Adjudicaciones → automatic CGR subaccount comparison.

Evidence: [CGR extraction][budgetfetch], [normalization][normalize], [budget view][budget], [account classifier][classifier], [stored CGR files][data].

### 3.4 SINALEVI legal-reference catalog

**Confirmed.** Source type: curated local CSV referencing legislation; not a live SINALEVI query.

- **Data included:** six records with law/decree number, title, issuer, publication/effective dates, status, summaries, key articles, related laws, and tags. The inspected full-text column is unpopulated.
- **Ingestion/refresh:** CSV is read directly; a scheduled catalog-maintenance process is **Not determined**.
- **Model connection:** cited law references are matched to judicial/report metadata to construct rule-based links.
- **Dashboard usage:** Correlaciones Legales → Leyes, correlation network, and legal-record counts.
- **Limitation:** a filename containing `sample` is retained. Treat this as a small curated catalog, not comprehensive or automatically current legislation.

Evidence: [catalog][laws], [legal loaders/correlations][app].

### 3.5 Nexus PJ judicial resolutions

**Confirmed.** Source type: public Judicial Branch search API.

- **Data included:** resolution/case number, tribunal, jurisdiction, resolution date, institution, topic, cited laws, mentioned SICOP procedures, and official document link.
- **Ingestion:** search municipality names with procurement terms; filter courts and verify municipality mention; save metadata in CSV. Full resolution text, parties, and personal identifiers are intentionally not retained by this extractor.
- **Model connection:** institution ID selects cases; cited laws and shared procedure references create correlations.
- **Refresh:** weekly workflow attempts extraction, but permits this step to fail; failed/empty extraction does not establish fresh data.
- **Dashboard usage:** Casos (Nexus), correlations, and legal counts. The case browser can optionally show all nine municipalities.

Evidence: [Nexus extractor][nexusfetch], [extractor tests][nexustest], [case view][app], [workflow][workflow].

### 3.6 CGR fiscalization reports

**Confirmed.** Source type: official report-search service and institutional search facets.

- **Data included:** report number/title, document type, issuing area, date/year, institutional association, process, and official PDF URL.
- **Ingestion:** query/filter institution, deduplicate report URL/institution, and save CSV.
- **Model connection:** institution ID filters reports; populated law/procedure references may support correlations.
- **Refresh:** included in the weekly workflow.
- **Dashboard usage:** Informes (Contraloría), legal counts, and correlations.
- **Limitation:** this is report metadata, not extracted audit findings. The inspected description/severity/observed-amount/recommendation fields are empty. Do not interpret report counts as irregularity counts.

Evidence: [report extractor][reportfetch], [stored reports][reports], [report UI][app].

## 4. Data Model

### Main reporting model

**Confirmed:** the principal app builds pandas dataframes at runtime, rather than consuming a separately defined BI semantic model.

| Entity | Grain and important dimensions | Connection/use |
|---|---|---|
| `adjudicaciones` | Source award rows; procedure number, firm date, deserted flag, API total/description/type | Starting point for enrichment; summary drops duplicate procedure numbers. |
| `detalle_pliego` | Tender rows; procedure number, description, type/modality, buying unit, dates | Reduced to one row per procedure for award enrichment; also supplies the unawarded-tender universe. |
| `contratos` | Contract records; contract number, procedure number, supplier ID, duration/unit | Count distinct contracts and join order lines to suppliers. |
| `ordenes_pedido` | Order/product lines; procedure/contract number, currency, amount, FX | Sum normalized CRC amounts by procedure; older supplier-spend basis. |
| `proveedores` | Supplier catalog; legal ID, name, type, size, province | Joins contracts by supplier ID. |
| `adjudicatarios` | Awarded supplier/currency/subtotal records per procedure | Supplier identity fallback and preferred supplier-value analysis when populated. |
| `ofertas` | Offer/product rows | Participation deduplicates procedure + supplier; raw lines remain separate. |
| `estados_concurso` | Official status records associated with procedure | Latest retained status per procedure takes precedence over date-based inference. |
| CGR aggregate/detail | Institution/year; detail additionally flow/account/hierarchy level | Separate fiscal analysis; account classification enables an indicative procurement comparison. |
| Laws/cases/reports | Curated law records, judicial resolutions, report metadata | Rule-based references; not a transaction-level legal-compliance fact table. |

Evidence: [load_tables / prepare_data][app], [refresh merge logic][refresh], [CGR normalized output][normalize].

**Relationships, in plain language:**

```text
Tender detail -- procedure number --> enriched award summary
Purchase-order lines -- procedure number --> procedure amount
Purchase-order lines -- contract number --> contracts -- supplier ID --> supplier catalog
Final-award suppliers -- procedure number --> award/supplier analysis
Offer lines and official statuses -- procedure number --> procurement views
Municipality ID + fiscal year --> CGR aggregate and detailed budget data
Description/category -- inferred rule --> CGR expense subaccount
Institution ID + cited laws / procedure references --> legal correlations
```

These are application joins, not enforced foreign keys in the Parquet files. No calendar dimension is materialized; years/months are derived from dates. Important dimensions are municipality, firm-award year/month, type, category, supplier, stage, fiscal year, flow, and account hierarchy.

### Important calculated fields and business rules

**Confirmed implementation:**

1. **Procedure amount:** use positive summed purchase-order CRC value; otherwise use the API award amount. Missing/invalid numeric order values become zero; missing FX becomes one. This produces a mixed award/order-value measure, not paid expenditure.
2. **Supplier values:** prefer extracted final-act subtotals only when their procedure sum reconciles within `max(CRC 1, abs(procedure amount) × 0.000001)`. For a single supplier, an unreconciled/missing subtotal can fall back to the entire procedure amount. Multi-supplier unreconciled amounts remain unavailable.
3. **Description/category:** fill missing description/type from API data; keyword rules classify descriptions. CGR subaccounts include confidence and rule metadata; category reassignment can use this classification.
4. **Stage:** contract + order present = `Completo`; contract only = `Contrato sin Orden de Pedido`; otherwise = `Adjudicado sin Contrato`. These mean **records found in the loaded files**, not externally verified completion or absence.
5. **Dates/durations:** publication-to-firm-award and publication-to-offer-close are date differences. Contract years/months approximate 365/30 days; annualized amount uses a 360-day year.
6. **Summary grain:** award rows are reduced to the first retained row per procedure. Source row counts therefore differ from dashboard procedure counts.

Evidence: [model preparation, filtering, and supplier reconciliation][app].

### Other models in the workspace

**Confirmed:** SQL/legacy components also exist, but are not the principal app's runtime model:

- [Original SQL schema][schema] defines typed procurement tables and a fact table. The live downloader creates source-shaped tables; [fact-table builder][fact] instead unions six event datasets into a sparse text-column table with `source_table`. These definitions are not interchangeable.
- [Institution-master SQL][master] and [institution-master implementation][masterpy] describe institution/crosswalk management. The principal app uses a Python institution mapping, not queries to that master.
- [Observador SQL][obsschema] defines laws, cases, audit findings, correlations, embedding registry, ingestion log, and agent-query log for the separate Observador application. This is not the CSV-based main legal tab.

## 5. Dashboard Views

### Shared navigation and filter behavior

**Confirmed:** eight main tabs and nested subtabs; opening another tab keeps sidebar selections. The principal app selects **one municipality at a time**. No chart-selection event is wired to automatically filter other charts or open a procedure; investigation uses selectors or a manually copied procedure number.

- **Procurement award views:** institution/year/type/category selections apply; missing dates/types/categories can remain included. An empty year selection means no year restriction, not zero records.
- **CGR Presupuesto:** institution and year apply; procurement category/type do not filter budgets.
- **Sin Adjudicar:** reads the institution's tender universe, with its own status/type/category controls. It does **not** apply the master year selection.
- **Legal views:** institution applies to cases/reports; law catalog is shared. Master procurement year/type/category do not restrict legal records.
- **Marco Legal peer indicators and detailed SLA analysis:** use unfiltered institution-level data in parts of their calculations. They should not be assumed to reconcile to the filtered executive cards.

Evidence: [sidebar, _apply_filters, and tab implementations][app].

### 5.1 Resumen Ejecutivo

- **Purpose:** quick overview of recorded procurement and investigation signals. **Audience: Inferred** leadership and oversight users.
- **Visuals/KPIs:** amount, anomaly count/rate, supplier concentration or supplier count, reception-of-offers count, legal-record count; three traffic-light/gauge cards; stage/status bar chart.
- **Filters/data:** filtered award summaries and supplier values, but unawarded status counts use the institution-wide tender universe; legal totals use institution-level metadata.
- **Navigation:** move manually to relevant tabs; download KPI CSV or text report.
- **Questions answered:** how large is the recorded procurement activity, and which signals warrant investigation?
- **Caution:** the stage chart can contain deserted/other official states despite an “open stages” heading; these are not all active opportunities.

**Confirmed** visuals/behavior. Evidence: [executive metrics and tab][app], [exports][exports].

### 5.2 CGR Presupuesto

- **Purpose:** review published budgets versus execution. **Audience: Inferred** finance, leadership, and analysts.
- **Visuals/KPIs:** latest selected year's budgeted expense, executed expense, expense execution %, executed income, and published surplus/deficit; annual expense budget/execution chart, expense execution-% chart, and an annual table that also includes income.
- **Subtabs:** `Evolución anual` and `Detalle por cuenta`.
- **Filters:** shared institution/year; detail additionally selects fiscal year, income/expense flow, hierarchy level, and account code/description search.
- **Navigation/data:** select an account level and inspect/download detail; no transaction drill-through from a CGR account to an official SICOP accounting entry is implemented.
- **Questions answered:** is execution changing, and which published accounts carry budget, execution, or balance?
- **Caution:** latest-year cards are not the sum of all selected years; 2026 is partial; hierarchy levels overlap.

**Confirmed.** Evidence: [budget view][budget], [CGR data][data].

### 5.3 Gasto

**Purpose:** investigate amounts, suppliers, participation, unusual procedures, and missing recorded contract stages. **Audience: Inferred** analysts, procurement staff, and auditors. Shared procurement filters apply unless noted.

| Actual subview | Main visuals and KPIs | Additional controls/navigation | Questions/data |
|---|---|---|---|
| **Adjudicaciones** | Monthly/yearly trends, category/type distributions, supplier ranking, Top 5/10 concentration, Top 50 awards, full detail, CGR subaccount comparison | Annualized-value toggles on selected visuals; supplier-ranking slider 10–50; subaccount-confidence filter; CSVs | Where is recorded value concentrated? Uses deduplicated enriched procedures, supplier values, and selected CGR level-3 expense accounts. |
| **Anomalías** | Amount/time scatterplots, threshold lines, reason tables, rapid awards, category concentration plots | Amount annualization toggle; downloadable exceptions | Which records are statistically unusual? Amount/time tests use procedure summaries; category-concentration exceptions use order-derived supplier lines and may be absent outside the two municipalities with order files. |
| **Proveedores** | Supplier/category treemap, category leaders, Top 1/3 shares, multi-category suppliers, selected-supplier detail and table | Supplier selector; CSV | Which awarded suppliers dominate a category or operate across categories? Uses preferred final-act supplier values, falling back to order-derived data only when the awarded-supplier dataset is empty. |
| **Oferentes** | Unique bidders, procedures with offers, submissions, offered-line counts; participation and offer-status tables | Full-offer CSV | Who participated, rather than who won? Uses offer lines matched to filtered awarded procedures; not all published tenders or current market participants. |
| **Adjudicado sin Contrato** | Procedure/deserted/offer-line counts, detailed list, type distribution | CSV and SICOP search link | Which awards lack a matching contract in the loaded snapshot? Missing contract files can explain this state. Amounts remain included in the main procurement total. |

**Confirmed** implemented subviews. “Proveedores” means award recipients; “Oferentes” means bid participants in the main app. Some historical interfaces use those labels differently. Evidence: [Gasto implementation][app].

### 5.4 Marco Legal y Contexto

- **Purpose:** display configured procedure thresholds, contextual benchmarks, risk-indicator descriptions, and escalation guidance. **Audience: Inferred** oversight and procurement users.
- **Visuals/KPIs:** hard-coded threshold table, supplier-concentration and anomaly cards, legal-risk tables, expandable triggered-procedure lists.
- **Filters/data:** benchmark definitions are static; peer metrics use the institution's unfiltered complete-procedure/order data.
- **Navigation:** expand an indicator and consult a listed procedure in SICOP; no automatic compliance adjudication.
- **Questions answered:** what contextual checks should accompany an unusual procurement record?
- **Critical limitation:** peer values are estimates, not a calculated live comparison of all nine municipalities. Legal labels/thresholds conflict elsewhere in the app; do not present this as legally validated compliance reporting.

**Confirmed** implementation; legal validity is **Not determined**. Evidence: [tab][app], [benchmark definitions][benchmarks].

### 5.5 Duración de Procesos

- **Purpose:** inspect procurement timing and potential bottlenecks. **Audience: Inferred** procurement managers and analysts.
- **Visuals/KPIs:** publication-to-award, offer-window and contract-duration summaries/histograms; duration-versus-amount scatter; type boxplots; faster-than-group-average records. A further detailed block includes stage distributions, SLA counts/pie, control chart, bottlenecks, and backlog tables when date data permits.
- **Filters/data:** the first summaries use filtered procedure summaries; the detailed block rereads institution source files and is not constrained by the master year/type/category selections.
- **Navigation:** inspect/export timing records, then use manual procedure lookup or SICOP search.
- **Questions answered:** which recorded award cycles are unusually slow/fast, and what stages can be observed?
- **Limitation:** detailed cycle logic has no purchase-order date; its total ends at contract. Headings referring to a full publication-to-order cycle overstate the implemented measurement.

**Confirmed** implementation. Evidence: [timing UI][app], [timeline calculations][timeline].

### 5.6 Adjudicaciones abiertas por etapa

- **Purpose:** review published procedures without matched awards and contracts without matched orders. **Audience: Inferred** operational procurement users and opportunity-monitoring users.
- **Sin Adjudicar:** counts total unawarded tenders, reception of offers, deserted, other official states, and unavailable status; detail and recent-procedure lists; status/type/category controls, CSVs, SICOP search links.
- **Contrato sin Orden de Pedido:** counts procedures, supplier presence, contracts and offer lines; detailed table plus type/category charts; CSV.
- **Filters/data:** first subview uses the institution-wide tender/status/offer files and local controls, not master year; second uses filtered incomplete awards.
- **Navigation/questions:** select the official status before treating a record as open, inspect dates and identifiers, then open the SICOP search portal.
- **Limitation:** “without award/contract/order” describes missing matches in snapshots. It does not prove that the real-world stage has not occurred or that no payment exists.

**Confirmed.** Evidence: [open-stage implementation][app], [status classification][status].

### 5.7 Correlaciones Legales

- **Purpose:** browse official-reference metadata and explain rule-based connections. **Audience: Inferred** analysts, legal/oversight teams, and transparency users.
- **KPIs:** loaded laws, selected-institution resolutions, selected-institution reports, generated correlations.
- **Actual subtabs:** `Leyes (SINALEVI)`, `Casos (Nexus)`, `Informes (Contraloría)`, `Correlaciones`.
- **Visuals/navigation:** metadata tables and selected-record detail; official source links; case jurisdiction filter/all-nine toggle; correlation-type filter, link table, network map, and cited-law chart.
- **Data/logic:** law citations; shared SICOP procedure; or shared institution plus law (limited to three recent case links per report). Scores 0.95/0.90/0.70 are configured rule weights, not calibrated probabilities.
- **Deterministic assistant:** the former generative legal agent remains removed. A dashboard-wide, local question-answering panel reuses published results without model-provider calls or OpenAI credentials. In this view it exposes the upper metadata counts and filtered case/correlation counts, not judicial full text or legal opinions. Evidence: [assistant engine][assistant], [chat panel][assistantui].
- **Questions answered:** which references mention the institution, and what explicit identifiers connect them? A correlation does not establish causation, wrongdoing, or a confirmed procurement violation.

**Confirmed.** Evidence: [legal views and correlation builder][app].

### 5.8 Glosario

- **Purpose:** explain procedure terminology and interpretation. **Audience: Inferred** all users, especially non-specialists.
- **Visuals/data:** source-reference table, searchable glossary, full term table, and hard-coded procurement-threshold examples.
- **Filters/navigation:** term search; independent of procurement filters; supporting help also appears in the sidebar.
- **Questions answered:** what do the dashboard's terms mean?
- **Limitation:** shown update dates derive from local file modification times, not an authoritative source-refresh watermark. Threshold examples are not a complete fiscal-year/legal-regime reference.

**Confirmed.** Evidence: [glossary UI][app], [interpretation helpers][guidance].

### 5.9 Procedure investigation panel

**Confirmed:** sidebar `Investigar Procedimiento` accepts a procedure number and displays a separate panel with `Información General`, `Línea de Tiempo`, `Banderas de Riesgo`, and `Procedimientos Relacionados`. It uses the selected municipality's enriched data without the current analytical filters, with associated source tables. Related records are selected by supplier/category.

**Important qualification:** the helper expects contract procedure key `número procedimiento`, whereas the main caller's raw contracts use `nro procedimiento`. Looking up a procedure with a nonempty contract table can therefore raise a `KeyError`, rather than display its dossier. Other date-field mismatches can omit timeline events. This is a coded capability with known compatibility problems, not a verified complete transaction dossier; use the official SICOP search if lookup fails. Evidence: [caller][app], [lookup helper][drill].

### 5.10 Other dashboard entry points

**Confirmed:** these are separate implemented interfaces, not additional tabs of the principal eight-view dashboard. Calling them “legacy/companion” is an **Inferred** architectural distinction; the owner has not explicitly designated a canonical deployment.

| Entry point / view | Purpose, visuals and data | Filters/navigation and limitations |
|---|---|---|
| [dashboard.py][oldspend] — single purchases page | San José order-based spending: total/mean/median, unique contracts/suppliers; amount buckets, descriptions, supplier ranking, monthly/yearly spend, currency split, award detail | PostgreSQL; date range, description and supplier filters. Dates use contract notification for orders, communication date for award detail; the detail amount query does not apply the chart's FX conversion. |
| [dashboard_adjudicaciones.py][oldawards] — **Inicio** | Procurement overview, procedure/amount/provider/deserted cards and view instructions | San José or Montes de Oca; shared year/type/supplier/category/status filters. |
| Same entry point — **Gasto** | Supplier/Top 50 rankings, temporal/type/modality/category charts, appeal-permission analysis, concentration, timing and full detail | PostgreSQL; downloadable tables. Amounts are order-derived, unlike the main app's API fallback. |
| Same entry point — **Anomalías** | Amount/time exceptions, rapid awards, category supplier concentration | Same shared filters; statistical flags, not findings of illegality. |
| Same entry point — **Oferentes** | Awarded-supplier treemap, category leaders, concentration and supplier detail | Supplier selector/CSV. Despite its label, this is not the main app's bid-participation view. |
| [observador/app.py][obsapp] — **Arquitectura** | Architecture diagram, components, pipeline instructions | Informational; does not prove that depicted external services are deployed. |
| Same entry point — **Correlaciones Legales de Auditoría** | Database-backed laws/cases/audit findings/correlations explorer; selected-record detail, finding-severity filter/chart, correlation links | Uses the separate `observador` PostgreSQL schema and curated input files, not the principal app's current legal CSV pipeline. |
| Same entry point — **Explorador de Datos** | Embedded SICOP explorer with **Inicio**, **Gasto**, **Anomalías**, **Oferentes**, **Glosario**; KPI overview, spending/timing charts, exception tables, supplier/category detail, terminology | [explorer module][obsexplorer] reads Parquet for Montes de Oca/San José; institution/year/type/category controls, annualization toggles, supplier detail and CSVs. It lacks the principal app's nine-municipality/budget integration. |
| Same entry point — **Log de Ingesta** | Ingestion operation, row-count, error-count, timestamp and status table | Technical users; queries the Observador database. |

The separate Observador file defines a chat function but does **not** invoke it from its actual `main()` tab layout. Its architecture references search/embedding services; this companion application is outside the main dashboard's AI-agent removal. Evidence: [Observador main][obsapp], [Observador schema][obsschema].

## 6. KPIs and Metrics

All calculations below are **Confirmed implementation**, not independently approved business or legal definitions. “Selected procedures” means the filtered, deduplicated award summary unless specified otherwise.

| KPI | Meaning and implemented calculation | Source/dimensions/views | Exclusions and limitations |
|---|---|---|---|
| **Gasto / total recorded procurement value** | Sum `monto_total_crc` once per selected procedure; positive order sum takes precedence, otherwise API award value | Awards + orders; municipality, firm-award year, type/category; Executive/Gasto | Includes awards lacking contracts; not cash paid, accrued expense, or CGR execution. Zero may mean unavailable value. |
| **Procedure / complete counts** | Unique procedure count; complete requires both a matching contract and order | Enriched awards; executive status/detail | Raw award rows can repeat procedures; loaded-file completeness affects stage. |
| **Unique awarded suppliers** | Split procedure supplier-ID lists and count distinct nonempty IDs | Contract/catalog or awarded-supplier fallback; Executive | Supplier IDs, not number of bids; missing identities undercount. |
| **Top 5 / Top 10 concentration** | Sum largest 5/10 supplier totals ÷ total supplier value available × 100 | Reconciled supplier values or order fallback; Executive, Adjudicaciones/Proveedores | Denominator is available supplier-assigned value, not necessarily total recorded procurement. Executive shows N/D when unavailable. |
| **Executive anomaly count/rate** | With ≥10 positive-value procedures: flag amount above global mean + 2 sample SD, above type mean + 2 SD, or below type mean − 1.5 SD where type SD > 0. Rate = flagged ÷ positive-value procedures × 100 | Selected procedure amounts; Executive, Gasto/Anomalías | Filter-dependent; fewer than 10 records leaves executive count/rate at zero although testing was not performed. Annualization toggle changes the Gasto amount test only. |
| **Reception-of-offers / cartera %** | Count unawarded tenders whose classified status contains reception; divide by all loaded award procedures + unmatched tender procedures for executive cartera % | Institution tender/status universe and award counts; Executive/open stages | Numerator is not all incomplete contracts; master year filters do not constrain unawarded counts, while award denominator can be filtered. |
| **Bid participation** | Unique supplier IDs; submissions = distinct procedure + supplier; offered lines = raw filtered offer rows | Offers joined to selected awarded procedures; Gasto/Oferentes | Not current all-tender competition. “Ofertas recibidas” in stage tables counts lines, not deduplicated submissions. |
| **Average process/offer-window days** | Mean positive `(firm award − publication)` or `(offer close − publication)` | Award/tender dates; Duración | Excludes missing/nonpositive durations; not full publication-to-order time. |
| **Annualized amount** | `procedure amount ÷ (average contract duration days / 360)` | Award amount + contract duration; selected Gasto/timing toggles | Years/months first approximate 365/30 days; missing/nonpositive duration yields unavailable annualized value; not observed annual payments. |
| **Detailed SLA status** | On-time ≤80% of configured maximum; at-risk >80% and ≤maximum; delayed >maximum | Detailed timeline and hard-coded type maxima; Duración | Missing duration/type = Unknown. Total currently ends at contract; no order-date stage. Not legally validated SLA compliance. |
| **CGR execution %** | Executed ÷ budgeted × 100; zero budget yields unavailable percentage | Aggregate institution/year or detail flow/account; CGR Presupuesto | Latest-year cards versus selected-year charts have different grains; partial-year status matters. |
| **CGR balance and surplus/deficit** | Account balance is stored from source and checked against budget − execution. Surplus/deficit is the published SIPP summary value, parsed and displayed without local recomputation | CGR aggregate/detail; CGR Presupuesto | Account balance is not a procurement savings measure; do not sum parent and child rows or substitute an unverified local surplus/deficit formula. |
| **Adjudicated / executed CGR %** | Rule-classified procurement amount ÷ selected-year level-3 CGR executed expense × 100, only with positive denominator | Inferred account mapping; Gasto/Adjudicaciones | Indicative comparison, not reconciliation: date basis, scope, accounting stage, and classification differ. |
| **Legal records/correlations** | Counts of loaded laws + institution cases + reports; correlations count generated rule links | Legal CSVs; Executive/legal views | Not cases of wrongdoing, audit-finding counts, or exhaustive source totals. |

Evidence: [main KPI formulas][app], [timeline][timeline], [budget view][budget], [normalization][normalize], [supplier extraction][supplierfetch].

**Threshold differences to preserve when presenting:**

- Executive traffic lights: concentration medium ≥45%, high ≥60%; anomalies medium ≥5%, high ≥10%; cartera medium ≥30%, high ≥50%.
- Marco Legal uses different bands and a different anomaly population/algorithm: `es_anomalia` flags absolute z-scores above two for duration/amount and is computed before sidebar filtering.
- Category concentration in Anomalías flags top supplier >60%, calculated “HHI” >4000, or one supplier across ≥3 procedures, with at least 20 order-derived rows. Its “HHI” sums squared **row-level** shares rather than first aggregating by supplier; do not describe it as a validated market HHI.
- A timing rule labeled “high amount” compares CRC amount to a mean duration in days. That label is not a valid monetary threshold and should not support a business conclusion.

**Confirmed limitations.** Evidence: [executive metrics, anomaly branches, category concentration][app], [benchmark definitions][benchmarks].

## 7. Practical Usage Scenarios

These are **Inferred business workflows** supported by **Confirmed** UI capabilities; they are recommendations, not documented operational mandates.

### Scenario 1 — Explain the recorded procurement mix

- **Business question:** which categories and procedures account for the selected municipality's procurement value?
- **Who would use it:** leadership and analysts.
- **Starting dashboard view:** Resumen Ejecutivo.
- **Filters or selections:** one institution, years, and optionally category/type; leave annualization off initially.
- **Steps:** note total and scope → open Gasto/Adjudicaciones → compare temporal/category distributions → inspect Top 50 and full detail → export relevant rows.
- **Other views used:** Glosario; manual procedure panel if needed.
- **Expected insight:** categories and individual awards driving the recorded total, not actual cash expenditure.
- **Possible decision or action:** prioritize management review or request supporting procurement documents.
- **Evidence:** [executive and Gasto views][app].

### Scenario 2 — Examine supplier dependence

- **Business question:** does available supplier-assigned value concentrate in a few suppliers/categories?
- **Who would use it:** procurement managers and oversight analysts.
- **Starting dashboard view:** Gasto → Proveedores.
- **Filters or selections:** institution/year/category; select a supplier in the detail control.
- **Steps:** check whether supplier values exist → inspect category treemap/leaders and Top 1/3 shares → review selected supplier → compare Top 5/10 concentration in Adjudicaciones → export.
- **Other views used:** Oferentes for historical participation; Correlaciones Legales for institution references.
- **Expected insight:** recorded supplier dependence and evidence gaps; bid participants and winners are different populations.
- **Possible decision or action:** investigate competition/context or improve supplier-value coverage before drawing conclusions.
- **Evidence:** [supplier/participation views][app], [supplier reconciliation][supplierfetch].

### Scenario 3 — Investigate an unusual award or duration

- **Business question:** what makes a procedure statistically unusual, and what underlying information can be checked?
- **Who would use it:** analysts and auditors.
- **Starting dashboard view:** Gasto → Anomalías.
- **Filters or selections:** institution/year/type/category; use ≥10 positive-value procedures for amount screening.
- **Steps:** read the specific exception reason → inspect dates/value → compare Duración's filtered timing overview → try the procedure lookup, noting its compatibility limitation → verify the procedure and unclear stages in SICOP; use SICOP directly if lookup fails.
- **Other views used:** Duración de Procesos, procedure panel, Correlaciones Legales.
- **Expected insight:** an explainable exception requiring context, not proof of illegality.
- **Possible decision or action:** request justification or underlying records; document validated explanations.
- **Evidence:** [anomalies/timing/caller][app], [lookup limitations][drill].

### Scenario 4 — Monitor tender and post-award stages

- **Business question:** which loaded tenders are receiving offers, and which awards have unmatched contract/order records?
- **Who would use it:** operational procurement teams and opportunity-monitoring users.
- **Starting dashboard view:** Adjudicaciones abiertas por etapa.
- **Filters or selections:** institution; Sin Adjudicar's local status/type/category; master filters for contract-without-order analysis.
- **Steps:** select reception status rather than all statuses → check closing dates and recent-procedure detail → verify the official search link → review Contrato sin Orden de Pedido → inspect Gasto/Adjudicado sin Contrato separately.
- **Other views used:** Gasto → Adjudicado sin Contrato.
- **Expected insight:** active opportunities and snapshot stage gaps, distinguished from deserted or unavailable statuses.
- **Possible decision or action:** verify source records, follow up on data ingestion or operational progress; do not assume missing files prove delay.
- **Evidence:** [stage tabs][app], [official-status precedence][status].

### Scenario 5 — Review budgets, then contextualize procurement

- **Business question:** how has fiscal execution changed, and which accounts merit closer review?
- **Who would use it:** finance teams, leadership, and analysts.
- **Starting dashboard view:** CGR Presupuesto.
- **Filters or selections:** institution/years; detail year/flow/account level/search.
- **Steps:** identify latest selected year's execution → compare annual trends → inspect one hierarchy level → export relevant accounts → optionally compare Gasto's inferred subaccount allocation, retaining confidence labels.
- **Other views used:** Gasto → Adjudicaciones → CGR subaccounts.
- **Expected insight:** budget-versus-execution patterns plus an indicative procurement perspective, not a reconciled ledger.
- **Possible decision or action:** request account-level explanations or validate accounting classification with finance staff.
- **Evidence:** [budget view][budget], [subaccount comparison][app], [classifier][classifier].

### Scenario 6 — Find official legal and oversight references

- **Business question:** which judicial resolutions or fiscalization reports relate to the selected municipality?
- **Who would use it:** legal teams, auditors, researchers, and transparency users.
- **Starting dashboard view:** Correlaciones Legales.
- **Filters or selections:** institution; jurisdiction; optionally all nine municipalities in the case browser.
- **Steps:** inspect report/case metadata → open original official document → examine explicit correlation evidence → consult the cited law catalog.
- **Other views used:** Leyes and Correlaciones subtabs.
- **Expected insight:** traceable official references and their linking identifiers; absence of metadata does not establish absence of legal risk.
- **Possible decision or action:** commission a source-document review rather than infer findings from titles or correlation scores.
- **Evidence:** [legal view/correlation rules][app], [Nexus extractor][nexusfetch], [CGR report extractor][reportfetch].

## 8. Recommended Dashboard Workflow

**Inferred recommendation, aligned to implemented navigation:**

1. Select the institution and years; note source coverage and partial-year warnings.
2. Read **Resumen Ejecutivo**, treating amount, concentration, and anomalies as screening signals.
3. Choose a question-specific branch:
   - Procurement value/suppliers → **Gasto** → detail/exception/supplier subview.
   - Fiscal execution → **CGR Presupuesto** → annual trend → account detail.
   - Operational stage → **Adjudicaciones abiertas por etapa** → local status controls.
   - Legal context → **Correlaciones Legales** → official report/resolution.
4. For a known award, try its exact procedure number in **Investigar Procedimiento**; if the known contract-key mismatch prevents lookup, use SICOP search directly. Always verify missing timeline/contract details at SICOP.
5. Check definitions in **Glosario**, record view-specific filter scope, and export the relevant CSV or executive text report.
   Optionally open **Ask the Dashboard** to retrieve an available KPI or chart result.
   Read the response's source, scope and freshness; changing context starts a new conversation.
6. Support a decision only after validating source documents, accounting-stage differences, and incomplete coverage.

**Confirmed navigation caveats:** saved views store filter metadata in local JSON; loading displays saved settings but requires manually reapplying them. SICOP table links open its generic search page, not an automatically selected procedure. Evidence: [sidebar/navigation/export integration][app], [saved-view implementation][exports].

## 9. Technical Notes

- **Platform — Confirmed:** principal app is [streamlit_app/streamlit_app.py][app], with [application dependencies][requirements]. SQL-based root dashboards and a separate Observador app coexist. No project-owned Power BI/Fabric/Tableau definitions, DAX/M/KQL models, or notebooks were identified in the recursive inventory; do not label this a Power BI report.
- **Read-only reporting architecture — Confirmed:** principal app reads institution-prefixed Parquet and legal/budget CSV/Parquet files. Cached loads use approximately one-hour TTLs and, for key loaders, file-modification-based version keys. Cache expiry does not fetch external data.
- **Deterministic assistant — Confirmed:** click **Ask the Dashboard** directly below **Guía Rápida** to open its dialog. The question field is above the scrollable conversation; opening/chat interactions use fragments rather than recalculating all tabs. Existing views publish page-local KPI values and selected chart columns to an allowlisted engine, not raw tables. Answers trace the active view, main/local filters, actual calculation scope, source component and available freshness. Spanish/English rules support KPI retrieval/definitions, rankings, category shares, trends and explicit period comparisons where published data allows them. Unsupported/ambiguous requests do not trigger external lookups. Category percentages reuse the existing rounded result; comparisons use published period values. There are no forecasts or causal/legal conclusions. Evidence: [engine][assistant], [panel][assistantui], [implementation and coverage][appreadme].
- **Assistant context/limits — Confirmed:** Streamlit 1.58+ tracks active main/subtabs and reruns the app on selection. A context fingerprint clears session conversation on changed data, filters, or page; there is no cross-user chat storage. CGR account totals/shares/rankings are disallowed to avoid hierarchy double-counting. Glosario has no numeric assistant catalog, and separately scoped SLA/backlog analyses are not published. An executive anomaly value is unavailable if fewer than ten positive amounts were evaluated. No user-role system was added; a result allowlist does not replace authentication. Evidence: [app][app], [CGR view][cgrview], [engine][assistant], [coverage][appreadme].
- **Refresh/deployment — Confirmed definition:** [workflow][workflow] installs extraction dependencies and Playwright Chromium, refreshes procurement/suppliers/CGR reports/current-year CGR budgets/Nexus, and commits changed data. Nexus is allowed to fail. The [go-live guide][golive] describes Streamlit Cloud publication. Hosted URL, deployed revision, workflow history, and actual service health are **Not determined**.
- **Separate monitor — Confirmed:** [monitor_sicop.py][monitor] can poll SICOP with backoff and register a daily 07:00 Windows task, defaulting to MEP. It launches the root database pipeline, not the principal app's weekly snapshot workflow. A successful portal page can qualify as healthy despite an empty API probe; registration and successful data loading are not established by code alone.
- **Legacy pipeline caution — Confirmed:** [root pipeline][pipeline] drops/recreates the target institution schema, skips heavyweight request/tender-detail extraction, and can continue after dataset failures. [incremental update][update] merges then recreates tables and exports snapshots. Do not run these as interchangeable non-destructive refresh commands.
- **Configuration — Confirmed:** institution IDs map in application code; legacy database settings use environment variables. The main dashboard no longer loads AI credentials or requires OpenAI/python-dotenv dependencies. Existing private secret files were not changed. This guide deliberately excludes credential values, private connection strings, and secret-file contents.
- **Security/privacy — Confirmed implementation, not an audit:** Nexus extraction deliberately retains metadata only. The main dashboard no longer includes model-provider chat calls. Main application code does not establish user sign-in, role-based access, or per-user storage isolation; host-level controls are **Not determined**. Saved views use filesystem storage rather than user-scoped database records.
- **Data quality — Confirmed:** refreshed procurement identifiers are validated; CGR normalization rejects duplicate keys, missing coverage, and reconciliation differences above 0.02 million CRC. Local legacy snapshots can still contain repeated award rows and missing files; loading defaults some missing columns/numbers, so zero is not always an observed business zero.
- **Update label — Confirmed:** displayed “last update” derives from snapshot file modification time, not source extraction completion or maximum transaction date. A November analysis does not mean November procurement data is available.
- **Tests — Confirmed artifacts:** focused tests exist for official-status classification, supplier extraction/reconciliation, CGR account classification, judicial extraction, and CGR report extraction. Assistant unit and Streamlit AppTest integration tests additionally cover calculations, context/permission allowlisting, ambiguity, source traces and navigation. Local checks do not establish hosted deployment health; no external data refresh or deployment is part of the assistant implementation. Evidence: [engine tests][assistanttest], [application tests][assistantapptest].

Evidence: [main application][app], [refresh][refresh], [normalization][normalize], [status tests][statustest], [supplier tests][suppliertest], [classifier tests][classifiertest], [Nexus tests][nexustest], [report tests][reporttest].

## 10. Gaps and Open Questions

| Classification / finding | Question for the project owner |
|---|---|
| **Not determined:** canonical deployed entry point | Is the nine-municipality file-based app the official presentation target, and which deployed revision/URL should screenshots show? |
| **Confirmed documentation conflict:** root start-here describes three municipalities; older go-live scope includes MEP; current app lists nine municipalities and excludes MEP | Which older documents should be marked historical, and is MEP still a separate ingestion target? Evidence: [start-here][start], [go-live][golive], [app mapping][app], [monitor][monitor]. |
| **Confirmed legal conflict:** Marco Legal text calls LGCP “8764”; the curated catalog identifies Ley 9986 as LGCP; glossary thresholds differ from benchmark definitions | Who will validate legal references, effective years, regimes, object types, and SLA claims before public/compliance use? Evidence: [app][app], [catalog][laws], [benchmarks][benchmarks]. |
| **Confirmed measurement ambiguity:** “Gasto” combines order-derived and award-derived values | What approved business label/definition should distinguish awarded, ordered, executed, accrued, and paid amounts? |
| **Confirmed nonuniform filters/thresholds:** executive, peer, SLA, unawarded, and legal views use different populations | Should these differences remain intentional and visibly explained, or should future implementation harmonize them? |
| **Confirmed incomplete source coverage:** seven municipalities lack contract/order files; León Cortés lacks tender detail | Which stage/timing comparisons are valid, and what backfill is required before interpreting absent records? |
| **Confirmed investigation/SLA limitations:** contract-key mismatch can fail procedure lookup; other incompatible fields omit events; no purchase-order date in detailed cycle logic | Should procedure lookup and full-cycle timing be repaired before demonstrating end-to-end transaction investigation? Evidence: [lookup helper][drill], [timeline][timeline]. |
| **Confirmed heuristic limitations:** estimated peers, row-based HHI, dimensionally inconsistent “high amount” timing condition | Who owns validation/correction of these indicators and their presentation labels? Evidence: [benchmarks][benchmarks], [app][app]. |
| **Not determined:** live refresh success, ownership, monitoring and freshness targets | Who maintains each source, reviews failed jobs, approves backfills, and communicates stale snapshots? |
| **Confirmed limited legal content:** six-law catalog; reports are metadata without findings | Who maintains the catalog and reviews official documents? Which additional data are needed for actual finding/severity reporting? |
| **Not determined:** access controls and saved-view durability | What hosting permissions, retention, privacy and per-user storage controls apply? Are now-unused AI credentials still configured in the host and eligible for removal? |
| **Not determined:** classifier accuracy | Has automatic CGR subaccount classification been validated against finance-approved allocations? It must not be described as official accounting reconciliation. |

## 11. Repository Evidence

Paths are relative to the workspace root. Line references describe the inspected revision and may move.

| Evidence | What it establishes |
|---|---|
| [streamlit_app/streamlit_app.py][app] | Principal app; institution mapping around line 821, loading/enrichment 896–1169, filters 1172–1481, executive metrics 1563–1737, tabs around 2105, Gasto around 2569, legal integration around 4663. |
| [streamlit_app/README.md][readme] | Current nine-municipality scope, source notes, CGR units/detail, API refresh and supplier limitations. |
| [streamlit_app/data/][data] | Actual file presence, snapshot schemas, dates and counts; not proof of online freshness. |
| [streamlit_app/refresh_data.py][refresh] | Legacy/API ingestion, request-window limits, historical retention, identifier validation, deduplication. |
| [streamlit_app/fetch_sicop_proveedores.py][supplierfetch] | Awarded-supplier parsing, annulment exclusion, subtotal and currency handling. |
| [streamlit_app/fetch_hacienda_datasets.py][hacienda] | XLSX tender/offer ingestion and institution/field mapping. |
| [streamlit_app/procurement_status.py][status] | Procedure-number validation, date parsing, official-status priority and fallback. |
| [streamlit_app/fetch_cgr_budget.py][budgetfetch] | Browser-based SIPP extraction, current-year default and source reconciliation. |
| [streamlit_app/normalize_cgr_budget_detail.py][normalize] | Account hierarchy/units, execution %, partial-year markers and reconciliation validation. |
| [streamlit_app/cgr_budget_view.py][budget] | Actual budget subtabs, KPI grain, account controls, warnings and downloads. |
| [streamlit_app/cgr_account_classifier.py][classifier] | Inferred subaccounts, confidence/rule metadata and category reassignment. |
| [streamlit_app/fetch_contraloria_reports.py][reportfetch] | Official report-metadata extraction, deduplication; no invented findings. |
| [streamlit_app/fetch_nexus_cases.py][nexusfetch] | Judicial search/filtering, metadata-only output and preservation on empty extraction. |
| [streamlit_app/data/sinalevi_sample.csv][laws] | Actual six-record curated legal catalog, including LGCP Ley 9986. |
| [streamlit_app/data/contraloria_informes.csv][reports] | Report metadata coverage and empty finding/severity fields. |
| [streamlit_app/legal_benchmarks.py][benchmarks] | Configured legal thresholds, estimated peers and contextual risk bands. |
| [streamlit_app/timeline_analysis.py][timeline] | Stage joins, configured SLA bands, missing purchase-order date and contract-ended total. |
| [streamlit_app/drill_through.py][drill] | Procedure retrieval, expected fields, timeline/risk/related-record helpers and compatibility limitations. |
| [streamlit_app/export_reporting.py][exports] | CSV/TXT outputs and local saved views, not automatic filter restoration. |
| [streamlit_app/interpretation_guidance.py][guidance] | Glossary, interpretation cautions and escalation guidance. |
| [streamlit_app/.github/workflows/refresh-data.yml][workflow] | Weekly/manual refresh definition, extractor dependencies, allowed Nexus failure and data commits. |
| [streamlit_app/requirements.txt][requirements]; [streamlit_app/GUIA_GO_LIVE_DASHBOARD_ES.md][golive] | Application stack and intended Streamlit Cloud operations; older deployment scope. |
| [streamlit_app/dashboard_assistant.py][assistant]; [streamlit_app/dashboard_assistant_ui.py][assistantui]; [streamlit_app/README.md][appreadme] | Deterministic intent execution, permitted-result context, integrated chat, supported views and explicit limits. |
| [streamlit_app/test_dashboard_assistant.py][assistanttest]; [streamlit_app/test_dashboard_assistant_app.py][assistantapptest] | KPI/aggregate accuracy, deterministic answers, denied results, local filter changes, chart agreement and dashboard navigation checks. |
| [streamlit_app/test_procurement_status.py][statustest]; [supplier tests][suppliertest]; [classifier tests][classifiertest]; [Nexus tests][nexustest]; [report tests][reporttest] | Intended tested behavior for key transformation/source helpers. |
| [pipeline.py][pipeline]; [update_data.py][update]; [monitor_sicop.py][monitor]; [src/main.py][srcmain]; [src/transform.py][transform] | Separate database ETL, normalization, incremental export and Windows monitoring paths. |
| [sql/01_create_schema.sql][schema]; [create_fact_table.py][fact] | Original typed schema versus source-event union fact builder; neither is the main app's in-memory model. |
| [sql/02_institution_master_tables.sql][master]; [phase1_institution_master.py][masterpy] | Institution dimension/crosswalk design separate from the dashboard's static mapping. |
| [dashboard.py][oldspend]; [dashboard_adjudicaciones.py][oldawards] | Actual earlier database dashboard pages and nonidentical amount/filter definitions. |
| [observador/app.py][obsapp]; [observador/explorador_sicop.py][obsexplorer]; [observador/sql/01_schema.sql][obsschema] | Companion architecture/data/ingestion-log interface, two-municipality explorer, separate legal/search model. |
| [00_README.md][rootreadme]; [00_START_HERE.md][start]; [PHASE_2_PLAN.md][phase2]; [sipp_extractor.py][sipp] | Historical research/plans and earlier extraction approach; not authoritative evidence that all proposed features are deployed. |

## 12. Presentation-Ready Summary

The following five-slide outline is an **Inferred presentation recommendation** based on the confirmed implementation. Capture screenshots from the actual deployment after verifying the selected institution, filters, and freshness; no screenshots were generated for this guide.

### Slide 1 — Dashboard Purpose and Audience

- Brings municipal procurement, fiscal budgets, and official-reference metadata into one workspace.
- Supports leadership, procurement/finance teams, analysts, and oversight users.
- Helps identify questions and prioritize investigation.
- Covers nine municipalities; source completeness varies.

**Suggested visual:** Resumen Ejecutivo with institution/year controls visible. Evidence: [main app][app].

### Slide 2 — Data Included and Data Sources

- SICOP awards, suppliers, offers, contracts/orders where available, and official statuses.
- Hacienda-published SICOP files add tender and historical offer detail.
- CGR-SIPP provides 2020–2026 budgets and execution; 2026 remains partial.
- Curated SINALEVI catalog, Nexus resolutions, and CGR report metadata provide context.

**Suggested visual:** simple source-to-dashboard diagram; optionally CGR annual trend with the partial-year warning. Evidence: [source notes][readme], [budget view][budget].

### Slide 3 — Dashboard Views and KPIs

- Executive summary: recorded value, anomalies, supplier concentration, and tender status.
- Gasto: category trends, suppliers, bid participation, and procedure detail.
- CGR Presupuesto: budget versus execution and account-level exploration.
- Timing, open stages, legal references, and glossary support deeper analysis.

**Suggested visual:** main tab strip plus executive cards or Gasto trends. Do not label procurement value “cash paid.” Evidence: [main app][app].

### Slide 4 — How to Use the Dashboard

- Select municipality and period; start with the executive summary.
- Investigate a category/supplier or statistical exception in Gasto.
- Review fiscal accounts or official tender status in the relevant view.
- Ask the deterministic panel about an available KPI; verify its filters and source.
- Copy a procedure number for investigation; verify official records and export evidence.

**Suggested visual:** annotated navigation path from executive card → Gasto detail → official source link; explain manual rather than automatic drill-through. Evidence: [app][app], [lookup helper][drill].

### Slide 5 — Key Takeaways, Limitations, and Next Steps

- Useful for oversight screening, not proof of wrongdoing or compliance.
- Award/order values, fiscal execution, and paid expenditure are different concepts.
- Source gaps, partial years, filter differences, and timing/legal heuristics affect interpretation.
- Validate legal definitions, refresh operations, data completeness, and investigation helpers before high-stakes use.

**Suggested visual:** concise coverage/limitations checklist, not a misleading all-green compliance scorecard. Evidence: [app][app], [timeline][timeline], [benchmarks][benchmarks], [snapshot directory][data].

[app]: ../streamlit_app/streamlit_app.py
[readme]: ../streamlit_app/README.md
[data]: ../streamlit_app/data/
[requirements]: ../streamlit_app/requirements.txt
[workflow]: ../streamlit_app/.github/workflows/refresh-data.yml
[refresh]: ../streamlit_app/refresh_data.py
[supplierfetch]: ../streamlit_app/fetch_sicop_proveedores.py
[hacienda]: ../streamlit_app/fetch_hacienda_datasets.py
[status]: ../streamlit_app/procurement_status.py
[budgetfetch]: ../streamlit_app/fetch_cgr_budget.py
[normalize]: ../streamlit_app/normalize_cgr_budget_detail.py
[budget]: ../streamlit_app/cgr_budget_view.py
[classifier]: ../streamlit_app/cgr_account_classifier.py
[laws]: ../streamlit_app/data/sinalevi_sample.csv
[nexusfetch]: ../streamlit_app/fetch_nexus_cases.py
[nexustest]: ../streamlit_app/test_fetch_nexus_cases.py
[reportfetch]: ../streamlit_app/fetch_contraloria_reports.py
[reports]: ../streamlit_app/data/contraloria_informes.csv
[benchmarks]: ../streamlit_app/legal_benchmarks.py
[timeline]: ../streamlit_app/timeline_analysis.py
[drill]: ../streamlit_app/drill_through.py
[exports]: ../streamlit_app/export_reporting.py
[guidance]: ../streamlit_app/interpretation_guidance.py
[schema]: ../sql/01_create_schema.sql
[fact]: ../create_fact_table.py
[master]: ../sql/02_institution_master_tables.sql
[masterpy]: ../phase1_institution_master.py
[obsschema]: ../observador/sql/01_schema.sql
[oldspend]: ../dashboard.py
[oldawards]: ../dashboard_adjudicaciones.py
[obsapp]: ../observador/app.py
[obsexplorer]: ../observador/explorador_sicop.py
[golive]: ../streamlit_app/GUIA_GO_LIVE_DASHBOARD_ES.md
[monitor]: ../monitor_sicop.py
[pipeline]: ../pipeline.py
[update]: ../update_data.py
[statustest]: ../streamlit_app/test_procurement_status.py
[suppliertest]: ../streamlit_app/test_fetch_sicop_proveedores.py
[classifiertest]: ../streamlit_app/test_cgr_account_classifier.py
[reporttest]: ../streamlit_app/test_fetch_contraloria_reports.py
[srcmain]: ../src/main.py
[transform]: ../src/transform.py
[rootreadme]: ../00_README.md
[start]: ../00_START_HERE.md
[phase2]: ../PHASE_2_PLAN.md
[sipp]: ../sipp_extractor.py
[assistant]: ../streamlit_app/dashboard_assistant.py
[assistantui]: ../streamlit_app/dashboard_assistant_ui.py
[assistanttest]: ../streamlit_app/test_dashboard_assistant.py
[assistantapptest]: ../streamlit_app/test_dashboard_assistant_app.py
[appreadme]: ../streamlit_app/README.md
[cgrview]: ../streamlit_app/cgr_budget_view.py
