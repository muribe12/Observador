# UX and Usability Heuristic Assessment

**Application:** Observatorio de Transparencia, Etica Publica y Fiscalizacion Democratica del Gasto Publico  
**Assessment date:** 2026-11-06  
**Assessed application revision:** `7cf9a81b7424435fc4649c29663c1b1e4e5bd7a1`  
**Method:** read-only source inspection, focused runtime checks, and local browser inspection in a separate Microsoft Edge window.  
**Scope restriction:** assessment and recommendations only; no application changes, deployment, or user testing.

## 1. Executive Summary

The observatory brings procurement, municipal budgets, supplier analysis, process monitoring, and legal reference material into one Spanish-language Streamlit dashboard. Its strengths include explicit descriptive-analysis disclaimers, substantial help content, partial-year budget warnings, detailed tables, and a working deterministic assistant.

The main usability concern is **confidence in what a number means**, not a lack of features. Filters do not apply uniformly across views; some labels overstate the available evidence; and the text export can lose information already present on screen. A valid procedure lookup also fails in a focused runtime reproduction.

**Overall heuristic score: 51.9/100**, with equal weights across ten dimensions. This is an expert estimate, not a usability-test result, certification, or measured task-success rate.

| Assessment outcome | Summary |
|---|---|
| Findings | 22: 10 High, 11 Medium, 1 Low; none classified Critical |
| Validation | 21 supported by implementation and/or focused observations; 1 explicitly potential accessibility risk |
| Immediate priorities | Lookup reliability; export fidelity; filter/metric semantics; consistent legal guidance; text contrast and document language |
| What already works | Eight identifiable main views; useful tables and guidance; deterministic, source-traced answers; assistant dialog keyboard operation in the sampled sequence |
| Recommended approach | Correct misleading or broken paths first, then simplify navigation, filter visibility, and information density |

No evidence establishes that all essential overview tasks are blocked. The lookup failure affects a specific investigation path, so it is High rather than Critical. No P0 release-blocking recommendation is asserted without that broader evidence.

## 2. Application Overview

### Architecture and components

The assessed application is the dashboard in the workspace's [streamlit_app directory](../../streamlit_app/). The surrounding workspace is not itself a Git repository. The requested assessment is saved in the outer documentation directory, not inside the application Git root.

| Component | Confirmed implementation and UX role | Evidence |
|---|---|---|
| Main dashboard | Large Streamlit entry point; pandas processing; Plotly charts; native tabs, tables, dialogs, and sidebar widgets | [Main application](../../streamlit_app/streamlit_app.py#L38) |
| Shared controls | Institution, years, category, procedure type; investigation and saved-view expanders | [Sidebar controls](../../streamlit_app/streamlit_app.py#L1172) |
| Procurement data | Local SICOP Parquet tables joined into procedure and provider datasets; separate historical offer information | [Processing and summary metrics](../../streamlit_app/streamlit_app.py#L1405) |
| Budget reporting | CGR-SIPP aggregate/detail datasets; annual overview and account exploration | [CGR renderer](../../streamlit_app/cgr_budget_view.py#L196) |
| Legal reference | Curated legislation, judicial metadata, audit-report metadata, and rule-based correlations | [Legal views](../../streamlit_app/streamlit_app.py#L4822) |
| Investigation/export | Procedure-chain helper; CSV and text downloads; JSON-backed saved selections | [Lookup helper](../../streamlit_app/drill_through.py#L25), [export module](../../streamlit_app/export_reporting.py#L80) |
| Assistant | Deterministic page-local catalog; no external language model; header launcher opens a native dialog | [Engine](../../streamlit_app/dashboard_assistant.py#L1), [dialog](../../streamlit_app/dashboard_assistant_ui.py#L64) |
| Help | Quick-guide dialog, sidebar guidance, searchable glossary, interpretation content | [Quick guide](../../streamlit_app/observador_quick_start_guide.html#L458), [glossary](../../streamlit_app/streamlit_app.py#L5237) |

The application supports nine municipal institutions. The default local observation used Montes de Oca. Procurement amounts and CGR fiscal execution are different measures: the dashboard's procurement amount is not proof of cash paid. Source periods also differ; 2026 CGR figures are explicitly marked partial when applicable. [Evidence: amount preparation and filters](../../streamlit_app/streamlit_app.py#L1405), [CGR partial-year handling](../../streamlit_app/cgr_budget_view.py#L247).

### Actual navigation

Eight main tabs are declared in the application and were present in the browser:

| Main view | Main components / supported purpose |
|---|---|
| Resumen Ejecutivo | Downloads, five headline cards, traffic-light indicators, gauges, and contextual summaries |
| CGR Presupuesto | Evolucion anual and Detalle por cuenta; budget/execution KPIs, annual comparisons, account filters |
| Gasto | Adjudicaciones, Anomalias, Proveedores, Oferentes, and Adjudicado sin Contrato |
| Marco Legal y Contexto | Procedure thresholds, peer comparisons, and regulatory/risk explanations |
| Duracion de Procesos | Timing summaries, stage analysis, and benchmark comparisons; detailed-path limitations noted below |
| Adjudicaciones abiertas por etapa | Sin Adjudicar and Contrato sin Orden de Pedido; status controls and detail tables |
| Correlaciones Legales | Leyes (SINALEVI), Casos (Nexus), Informes (Contraloria), and Correlaciones |
| Glosario | Sources, term search, definitions, and procedure threshold reference |

Evidence: [main tab declaration](../../streamlit_app/streamlit_app.py#L2140), [Gasto](../../streamlit_app/streamlit_app.py#L2606), [open stages](../../streamlit_app/streamlit_app.py#L4474), [legal subtabs](../../streamlit_app/streamlit_app.py#L4822).

### Primary supported journeys

These are implementation-supported paths, not evidence that real users follow them successfully. Audience assignments are inferred from the dashboard's content and guide.

| Journey | Supported route | Likely audience / constraint |
|---|---|---|
| Understand the institution | Summary -> sidebar selections -> headline KPIs -> spending details | Leadership and public-interest users; scopes require care |
| Investigate spending drivers | Gasto -> categories/types -> supplier ranking -> detail table | Analysts and fiscalization teams |
| Compare fiscal performance | CGR -> annual evolution -> account detail -> year/flow/account selection | Budget and finance users; partial years need context |
| Monitor outstanding stages | Open stages -> status/type/category selection -> procedure list | Operational reviewers; local selections do not redefine every headline |
| Investigate a known procedure | Sidebar investigation -> exact procedure identifier -> transaction-chain panel | Analysts; currently fails for the reproduced valid-record path |
| Consult supporting context | Legal/context -> laws, cases, reports, correlations -> external references | Researchers; correlations are not findings of wrongdoing |
| Share a result | Summary -> KPI CSV or text report | Business users; text report fidelity needs correction |
| Ask about current results | Ask the Dashboard -> dialog -> suggestion or typed question -> traced answer | All audiences; intentionally bounded to published results |
| Learn terminology | Guia Rapida / glossary / interpretation expanders | New or occasional users |

## 3. Assessment Scope and Methodology

### Frameworks

- [Nielsen's ten usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/): inspection of feedback, language, control, consistency, prevention, recognition, efficiency, simplicity, recovery, and help.
- [ISO 9241-11](https://www.iso.org/standard/63500.html): effectiveness, efficiency, and satisfaction in context. Effectiveness/efficiency risks were inspected; satisfaction was **not measured**.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): targeted Level AA-relevant checks, including underlying Level A requirements; not a full conformance audit.
- Enterprise dashboard, information architecture, cognitive-load, and analytical UX principles: scope clarity, stable metric semantics, overview-to-detail flow, evidence traceability, and readable comparisons.

### Evidence classifications

| Label | Meaning |
|---|---|
| Confirmed - code | The implementation directly establishes the behavior or contradiction; the complete UI path may not have been exercised |
| Confirmed - browser | Observed in the unchanged local application at the assessed revision |
| Confirmed - runtime | A focused helper execution reproduces the specific result; not an end-to-end browser claim |
| Potential risk | An observable implementation characteristic warrants validation, but a user-facing defect or standards failure is not established |
| Not assessed | Insufficient evidence to reach a conclusion |

Expected impacts and benefits are expert hypotheses, even for confirmed defects. No user behavior, frustration level, completion rate, or satisfaction score is presented as observed.

### Inspection coverage

Recursive discovery covered the active application, documentation, data/configuration definitions, processing helpers, report renderers, assistant, and relevant tests. Detailed analysis prioritized the active entry point and its imported UX/data surfaces. Historical or companion scripts are not treated as active pages. Credentials and secret configuration contents were excluded.

| Check | Reproducible observation |
|---|---|
| Desktop, Edge, 1280 x 900 | Sidebar initially collapsed; first executive metric at approximately y=696; document width 1280; policy link target `#` |
| Narrow layout, Edge, 320 x 800 CSS pixels | Document width 320; main tablist visible width 284 and scroll width 1207; first metric at approximately y=1113 |
| Assistant interaction | Enter activated the launcher; five successive Tab steps remained inside the dialog with visible focus; Escape closed it and returned focus to the launcher |
| Narrow assistant | Chat input rectangle approximately x=19, y=381, width=272, bottom=495: within the 320 x 800 viewport; a suggested answer rendered |
| Error sampling | No Streamlit exception elements during the assistant/browser sequence; this does not establish that all application paths are error-free |
| Contrast measurement | Observed subtitle color `#77768C`, size 13.76px, on white: computed WCAG contrast **4.417:1**, below 4.5:1 |
| Document language | Root HTML language `en`; the main dashboard content and navigation are predominantly Spanish |
| Procedure lookup | A valid identifier from the local adjudication data plus the raw contract table reproduced `KeyError: 'número procedimiento'`; see UX-02 for the schema distinction |
| Text report fixture | Production helper given the caller's column shape produced `N/A`, zero amount, and an anomaly count of zero when passed `anomalies=None` |

The browser checks used a separate Edge window and an unchanged locally running build. They do not prove which revision is deployed on Streamlit Community Cloud. Narrow-viewport emulation is **not** a substitute for real mobile-device testing or a 200%/400% browser-zoom assessment.

## 4. Nielsen Heuristic Evaluation

| Heuristic | Strengths supported by implementation | Issues / opportunity | Assessment |
|---|---|---|---|
| H1 Visibility of system status | Header status/freshness display; assistant spinner; CGR partial-year warning | Scope differs beneath apparently global controls; freshness is local file time; source errors can become zero | Mixed: UX-01, 06, 10, 17 |
| H2 Match with the real world | Spanish business vocabulary, colones, supplier and fiscal views, glossary | Gasto versus paid expenditure, shifting supplier KPI meaning, contradictory legal and timing language | Needs improvement: UX-04, 05, 15, 16 |
| H3 User control and freedom | Editable multiselects; native dialog dismissal; clear-conversation action | No shared reset control in the inspected sidebar; saved views require manual reapplication; destructive saved-view actions lack recovery | Needs improvement: UX-09, 10, 11 |
| H4 Consistency and standards | Repeated section intros, native controls, common visual palette | Empty-year behavior, risk thresholds, KPI meanings, and English/Spanish assistant wording differ | Needs improvement: UX-09, 15, 16, 20 |
| H5 Error prevention | Constrained selections; CGR empty-state checks; assistant rejects unsupported queries | Valid lookup fails; export schema mismatch is not prevented; saved names overwrite existing entries | Needs improvement: UX-02, 03, 11 |
| H6 Recognition rather than recall | Named tabs, suggested questions, term search, visible table labels | Collapsed master controls; horizontally hidden tabs; manual identifier transfer for investigation | Mixed: UX-10, 14, 19 |
| H7 Flexibility and efficiency | Rankings, searchable legal/account controls, CSV downloads, assistant fragments | Recreating saved selections, long tables, exact-ID lookup, and full main-tab reruns add work | Mixed: UX-11, 12, 19, 22 |
| H8 Aesthetic and minimalist design | Consistent cards and section grouping; compact legal notice | Exports precede KPIs; repeated gauges, small typography, and lengthy tables compete for attention | Mixed: UX-12, 13 |
| H9 Error recognition and recovery | Several explicit unavailable states; assistant validation errors advise reviewing selection/contacting data team | Silent zero fallbacks, technical exceptions, generic unsupported-question wording | Needs improvement: UX-02, 06, 20 |
| H10 Help and documentation | Quick guide, interpretation content, glossary, source references | Policy link is a placeholder; legal/threshold guidance conflicts; help needs alignment with actual capabilities | Mixed: UX-04, 18, 19 |

Evidence links and code locations for each issue are provided in Section 7; these ratings are not independent test scores.

## 5. Dashboard-Specific UX Assessment

| Dimension | Evidence-based assessment | Recommended direction |
|---|---|---|
| A. Information architecture | Eight meaningful domains, but long main tabs and nested navigation make less visible domains harder to discover. Institution-wide versus filtered context is not a stable organizing principle | Make scope visible; prioritize a short overview-to-detail route; validate navigation grouping before redesign |
| B. Visual hierarchy | KPIs and signals are recognizable, but export controls precede the first KPIs; at 320px the first KPI falls below the initial viewport | Put decision-critical summary content first; make exports secondary; preserve useful detail through progressive disclosure |
| C. Data visualization | Trends, rankings, tables, and budget/account views fit genuine analytical tasks. Supplier meaning, HHI basis, timing endpoints, and benchmark labels weaken interpretation | Stabilize metric definitions and evidence before polishing chart appearance; retain tables and clear units |
| D. Filters/interactions | Useful shared and local controls exist. Some views ignore selected dimensions; clearing years has different meanings by source | Establish an explicit filter contract and visible per-component scope; add reset and true saved-view restoration |
| E. Cognitive load | Glossary and explanations help novices. Long tables, independent annualization switches, mixed scopes, and repeated indicators require users to remember context | Show concise scope/units beside results; reduce repeated controls; expose advanced details on demand |
| F. Accessibility | Sampled dialog keyboard behavior is positive. Measured muted-text contrast and document language fail their sampled requirements. Chart alternatives remain unverified | Fix measured issues; conduct task-based keyboard and assistive-technology testing |
| G. Analytical decision support | Drillable budget accounts, supplier rankings, anomaly screens, and traceable assistant answers are valuable | Separate descriptive flags from legal conclusions; reconcile source periods, calculation bases, thresholds, and exports |

### Targeted WCAG observations

| Requirement | Status / exact boundary |
|---|---|
| 1.4.3 Contrast (Minimum), AA | **Confirmed sampled failure:** 13.76px subtitle, `#77768C` on white, 4.417:1. This is not a claim about every text/background pair |
| 3.1.1 Language of Page, A | **Confirmed local failure:** `lang=en` does not identify the predominantly Spanish page language |
| 2.1.1 Keyboard, A; 2.4.7 Focus Visible, AA | Positive assistant sample: Enter, five Tab steps, visible outlines, Escape. Full dashboard keyboard operation not assessed |
| 2.4.3 Focus Order, A | Positive sampled close behavior: focus returned to the launcher. Complete focus order and full modal-cycle containment not established |
| 1.1.1 Non-text Content, A | **Potential risk:** four sampled executive Plotly wrappers/SVGs lacked accessible names/roles. Some values also appear in cards/tables; equivalent content and screen-reader output need evaluation |
| 1.4.10 Reflow, AA | At 320 CSS pixels, no whole-document horizontal overflow was observed; the main tablist required horizontal scrolling. Full reflow conformance, including zoom, nested content, and allowable exceptions, is not determined |
| 1.4.1 Use of Color, A | Executive signal cards include textual risk labels, a positive observation. All charts/legends were not checked |
| 1.4.4 Resize Text, AA; 2.4.11 Focus Not Obscured (Minimum), AA; 2.5.8 Target Size (Minimum), AA | Not assessed comprehensively; no failure inferred from small typography or button height alone |

WCAG does not prescribe a universal minimum font size. The readability concern in UX-13 must not be presented as an automatic WCAG failure.

## 6. UX Assessment Scorecard

### Scoring method

Each dimension receives an integer expert estimate based on available code, observed interactions, and severity/frequency of affected supported workflows. Bands are: 0-19 pervasive task barriers; 20-39 major barriers; 40-59 substantial friction or interpretation risks; 60-79 broadly usable with material improvements; 80-100 strong evidence of usable implementation with limited observed gaps. These are inspection anchors, not validated psychometric scales or points mechanically deducted per finding.

Confidence describes evidence coverage, not confidence in user satisfaction. All ten dimensions have enough evidence for a provisional estimate; untested subcriteria remain explicitly unassessed. A wholly unassessed dimension would be excluded rather than assigned zero.

| Dimension | Score / 100 | Supporting evidence and weaknesses | Improvement opportunity | Confidence |
|---|---:|---|---|---|
| Navigation and Discoverability | 62 | Eight real tabs and helpful labels; collapsed controls, long scrolling tab strip, manual investigation path (UX-10, 14, 19) | Expose context/actions and shorten overview-to-detail route | Medium |
| Visual Hierarchy | 61 | Cards and common sections; exports before KPIs and first metric below the narrow initial viewport (UX-12, 13) | Prioritize summary and readable chart labels | Medium-high |
| Consistency and Standards | 52 | Shared styling but unstable KPI meanings, year semantics, and benchmark definitions (UX-04, 09, 15, 16, 20) | Shared terminology and display contracts | High for code consistency |
| Filters and Interactions | 45 | Useful selection widgets; different scopes and empty-year results (UX-01, 09, 10) | Explicit scopes, predictable empty selections, visible active filters | High for semantics; medium for interaction coverage |
| Data Visualization Clarity | 57 | Appropriate trends/rankings and companion tables; endpoint/HHI/risk semantics and tiny labels (UX-05, 13, 16) | Validate meaning and improve readable context | Medium-high |
| Cognitive Load | 55 | Help and grouping offset lengthy content, repeated representations, hidden context (UX-10, 12, 14, 15) | Progressive disclosure and concise scope labels | Medium; no user-load measurement |
| Accessibility | 48 | Positive dialog keyboard sample; two measured/observed failures and unverified chart alternatives (UX-07, 08, 21) | Fix known failures, then perform full task-based audit | Medium; partial coverage |
| Error Prevention and Recovery | 43 | Some clear empty states; lookup exception, invalid export output, silent zero fallbacks (UX-02, 03, 06, 11, 20) | Explicit unavailable/error states and safe recovery | High for focused failures |
| User Control | 50 | Filters, dialog dismissal, chat clearing; no shared reset, manual saved-view load, immediate deletion (UX-09, 10, 11) | Reset, actual restoration, overwrite/delete safeguards | Medium-high |
| Analytical Decision Support | 46 | Broad useful coverage and traced assistant; contradictory scopes, labels, diagnostics, exports, and legal context (UX-01, 03-06, 16, 17) | Resolve evidence/definition conflicts before adding analytics | High for identified conflicts |

**Equal-weight calculation:** `(62 + 61 + 52 + 45 + 57 + 55 + 48 + 43 + 50 + 46) / 10 = 51.9`.

## 7. Detailed Usability Findings

### UX-01 - Apparently shared filters do not define a shared reporting universe

- **Category / principle:** Filters, analytical context; H1, H4, ISO effectiveness.
- **Severity:** High.
- **Issue / component:** Filtered awards are presented alongside institution-wide unawarded counts, legal counts, peer calculations, and detailed timing data. The executive introduction says it reflects active filters, but the backlog numerator is receiving-offer procedures while its denominator also includes other unawarded states.
- **Location / evidence:** [Filter implementation](../../streamlit_app/streamlit_app.py#L1405), [unawarded/backlog calculations](../../streamlit_app/streamlit_app.py#L1640), [executive introduction](../../streamlit_app/streamlit_app.py#L2285), [peer context](../../streamlit_app/streamlit_app.py#L3841), [timing reload](../../streamlit_app/streamlit_app.py#L4158), [legal scope](../../streamlit_app/streamlit_app.py#L4951).
- **User impact:** Comparisons can appear like-for-like when their populations differ.
- **Recommended improvement:** Define a component-level filter contract; display applicable/excluded filters and numerator/denominator beside results. Preserve intentional institution-wide metrics but label them explicitly.
- **Expected benefit:** More defensible comparisons without silently changing business rules.
- **Validation status:** Confirmed - code. Cross-view interaction outcomes were not exhaustively replayed.

### UX-02 - A valid procedure investigation can raise an unhandled schema error

- **Category / principle:** Investigation, recovery; H5, H9, ISO effectiveness.
- **Severity:** High.
- **Issue / component:** The sidebar investigation passes the raw contract table to a helper expecting a different procedure-column name.
- **Location / evidence:** [Caller](../../streamlit_app/streamlit_app.py#L2151), [contract lookup](../../streamlit_app/drill_through.py#L56). Raw contracts contain `nro procedimiento`; the helper accesses `número procedimiento`. A valid adjudication identifier reproduced the resulting KeyError.
- **User impact:** The intended transaction-chain journey cannot complete for that path; the uncaught call precedes normal report rendering.
- **Recommended improvement:** Reconcile the schema at the shared boundary; handle unavailable related records distinctly from invalid input; retain a usable dashboard after failure.
- **Expected benefit:** Reliable investigation and actionable recovery instead of an exception.
- **Validation status:** Confirmed - code and focused runtime; not a browser-submitted lookup test.

### UX-03 - The text report can contradict the dashboard it exports

- **Category / principle:** Reporting fidelity; H4, H5, analytical traceability.
- **Severity:** High.
- **Issue / component:** Report generation receives `anomalies=None` and top-procedure columns that do not match the names expected by the formatter.
- **Location / evidence:** [Production caller](../../streamlit_app/streamlit_app.py#L2325), [formatter](../../streamlit_app/export_reporting.py#L181). An in-memory caller-shaped fixture returned a zero anomaly count and a top row with `N/A`, zero amount, and `N/A` supplier.
- **User impact:** Shared reporting can omit or misrepresent information available on screen.
- **Recommended improvement:** Use a validated shared result contract; export the same computed values; represent unevaluated metrics as unavailable; include scope and source period.
- **Expected benefit:** Downloads become trustworthy evidence rather than a separate interpretation.
- **Validation status:** Confirmed - code and focused runtime. No file was downloaded or persisted.

### UX-04 - Legal references and procedure thresholds contradict each other

- **Category / principle:** Domain language and help; H2, H4, H10.
- **Severity:** High.
- **Issue / component:** The regulatory introduction identifies LGCP as 8764, while the curated legislation catalog labels Ley 9986 as Ley General de Contratacion Publica. The glossary's year/object-specific threshold table also differs from the static ranges used in the legal benchmark/glossary definitions.
- **Location / evidence:** [Regulatory introduction](../../streamlit_app/streamlit_app.py#L3798), [catalog](../../streamlit_app/data/sinalevi_sample.csv#L6), [static benchmark ranges](../../streamlit_app/legal_benchmarks.py#L18), [term definitions](../../streamlit_app/interpretation_guidance.py#L307), [year-specific table](../../streamlit_app/streamlit_app.py#L5326).
- **User impact:** Users receive incompatible explanations for interpreting the same procedure.
- **Recommended improvement:** Have the accountable domain owner validate references and applicability; maintain a single versioned definition source with year, regime, object, source citation, and clear benchmark/legal distinction.
- **Expected benefit:** Consistent guidance and less risk of unsupported compliance interpretations.
- **Validation status:** Confirmed - repository contradiction. This assessment does not determine the legally correct thresholds or constitute legal advice.

### UX-05 - Detailed cycle labels describe an endpoint not present in the calculation

- **Category / principle:** Metric interpretation; H2, H4, analytical clarity.
- **Severity:** High.
- **Issue / component:** Timing explanations describe publication-to-purchase-order completion, but the cycle helper leaves purchase-order date empty and calculates total days through contract notification.
- **Location / evidence:** [Cycle calculation](../../streamlit_app/timeline_analysis.py#L153), [timing presentation](../../streamlit_app/streamlit_app.py#L4139), [benchmark explanation](../../streamlit_app/streamlit_app.py#L4206).
- **User impact:** Users could mistake a partial cycle for full operational completion or a legally established delay.
- **Recommended improvement:** Label the actual endpoint and unavailable stages; distinguish configured reference durations from verified legal limits.
- **Expected benefit:** Timing conclusions match available dates.
- **Validation status:** Confirmed - code-level semantic mismatch; not proof that the detailed visual currently renders successfully for every dataset.

### UX-06 - Not evaluated, failed to load, zero, and missing are not consistently distinct

- **Category / principle:** Status and error interpretation; H1, H9.
- **Severity:** High.
- **Issue / component:** Executive anomaly values start at zero and remain zero below the ten-positive-record evaluation threshold. Legal source-count failures return three zeros. Currency formatting also renders a true zero with the same dash as missing data.
- **Location / evidence:** [Anomaly preconditions](../../streamlit_app/streamlit_app.py#L1601), [legal count fallback](../../streamlit_app/streamlit_app.py#L1720), [executive cards](../../streamlit_app/streamlit_app.py#L2364), [currency formatter](../../streamlit_app/streamlit_app.py#L1487).
- **User impact:** Absence of evidence can look like evidence of no anomalies, no legal records, or no value.
- **Recommended improvement:** Use explicit states: zero, unavailable, insufficient sample, and source error; retain sample size and recovery guidance with the metric.
- **Expected benefit:** Users can distinguish a reassuring result from a result that could not be established.
- **Validation status:** Confirmed - code. The anomaly detail screen and assistant already provide more cautious handling; use them as internal prior art.

### UX-07 - Muted subtitle text falls below minimum contrast

- **Category / principle:** Accessibility and readability; WCAG 1.4.3.
- **Severity:** High.
- **Issue / component:** The header subtitle uses the muted foreground token on a white panel.
- **Location / evidence:** [Color tokens](../../streamlit_app/streamlit_app.py#L49), [header text style](../../streamlit_app/streamlit_app.py#L96). Browser: `rgb(119,118,140)`, 13.76px, white background. Calculated contrast: **4.417:1**, not rounded up to a passing 4.5:1.
- **User impact:** Important institutional/context text is harder to read, particularly for people with low vision.
- **Recommended improvement:** Adjust the shared foreground/background pair and test every use of the token, including interactive states.
- **Expected benefit:** Readable supporting information and correction of the measured contrast failure.
- **Validation status:** Confirmed - browser and numerical contrast check for the sampled text.

### UX-08 - The page declares English despite predominantly Spanish content

- **Category / principle:** Accessibility; WCAG 3.1.1.
- **Severity:** High.
- **Issue / component:** The local root document has `lang=en`; the dashboard's main content and navigation are Spanish.
- **Location / evidence:** Browser DOM language inspection; [application initialization](../../streamlit_app/streamlit_app.py#L38). The English root attribute is framework output, not an authored Spanish-language setting identified in this source.
- **User impact:** Assistive technologies may use inappropriate pronunciation and language rules.
- **Recommended improvement:** Establish a supported framework/localization approach that declares the primary document language correctly; validate generated output and any embedded guide separately.
- **Expected benefit:** Correct language interpretation for assistive technology.
- **Validation status:** Confirmed - local browser. Production output and screen-reader pronunciation were not tested.

### UX-09 - Clearing the year filter means different things in different views

- **Category / principle:** Filter predictability; H3, H4, H5.
- **Severity:** Medium.
- **Issue / component:** An empty year selection removes the SICOP year restriction but gives CGR no selected-year data. SICOP filters also intentionally retain missing dates/dimensions.
- **Location / evidence:** [Year control](../../streamlit_app/streamlit_app.py#L1204), [SICOP filtering](../../streamlit_app/streamlit_app.py#L1405), [CGR selection handling](../../streamlit_app/cgr_budget_view.py#L233).
- **User impact:** The same control can produce all-time procurement results and an empty fiscal view.
- **Recommended improvement:** Agree a consistent empty-selection contract or explicitly distinguish All from None; disclose unknown-date inclusion and offer a deliberate choice where appropriate.
- **Expected benefit:** Fewer unexpected results after clearing or narrowing selections.
- **Validation status:** Confirmed - code; empty-year UI sequence not exercised.

### UX-10 - Active analytical context is harder to recognize than to change

- **Category / principle:** Filter discoverability/control; H1, H3, H6.
- **Severity:** Medium.
- **Issue / component:** Master filters start in a collapsed sidebar. The main status bar reports counts and a timestamp, not a complete active-filter summary. No shared reset control appears in the inspected filter/save-view section.
- **Location / evidence:** [Initial page configuration](../../streamlit_app/streamlit_app.py#L38), [controls](../../streamlit_app/streamlit_app.py#L1172), [status bar](../../streamlit_app/streamlit_app.py#L2110). Collapsed sidebar confirmed in Edge.
- **User impact:** Users must reopen controls or remember selections when interpreting and sharing a view.
- **Recommended improvement:** Show concise active-filter chips with scope and a clearly scoped reset action; keep defaults and unknown-value behavior explicit.
- **Expected benefit:** Better context recognition and faster recovery from unsuitable selections.
- **Validation status:** Confirmed - code and browser; no claim that users actually forgot their selections.

### UX-11 - Saved-view controls promise more restoration and safety than they provide

- **Category / principle:** User control and efficiency; H3, H5, H7.
- **Severity:** Medium.
- **Issue / component:** Cargar vista guardada shows metadata and instructs manual filter changes. Saving an existing name overwrites its entry; deletion is immediate. The optional description field is not passed to storage.
- **Location / evidence:** [Saved-view UI](../../streamlit_app/streamlit_app.py#L1240), [load instructions](../../streamlit_app/streamlit_app.py#L1290), [storage actions](../../streamlit_app/export_reporting.py#L82).
- **User impact:** Users must recreate a supposedly loaded view and can lose saved selections without an explicit confirmation.
- **Recommended improvement:** Either accurately rename the current reference-only function or implement real restoration later; provide overwrite/delete protection or undo, and store or remove the description field.
- **Expected benefit:** Predictable reuse and fewer accidental losses.
- **Validation status:** Confirmed - code. Save/delete actions were not executed, to avoid changing application data.

### UX-12 - Secondary actions and detail density compete with the executive overview

- **Category / principle:** Hierarchy/cognitive load; H7, H8.
- **Severity:** Medium.
- **Issue / component:** Export controls precede the executive cards. Dense detail tables and repeated card/gauge representations add substantial vertical content.
- **Location / evidence:** [Export-first layout](../../streamlit_app/streamlit_app.py#L2297), [first cards](../../streamlit_app/streamlit_app.py#L2364), [Top-50 table](../../streamlit_app/streamlit_app.py#L2896). First metric y approximately 696 at 1280 x 900 and 1113 at 320 x 800.
- **User impact:** Users scroll before reaching core indicators on narrow layouts, and must distinguish summary signals from secondary actions.
- **Recommended improvement:** Place priority KPIs first; make export a secondary action; progressively disclose long tables while retaining access to all data.
- **Expected benefit:** Faster orientation without removing analytical detail.
- **Validation status:** Confirmed - code and browser layout; no measured user task-time claim.

### UX-13 - Typography optimization favors density over chart readability

- **Category / principle:** Readability; H8, visualization practice.
- **Severity:** Medium.
- **Issue / component:** Shared Plotly styling forces axis/legend text to 9px and constrains annotations; some custom labels use approximately 0.7rem.
- **Location / evidence:** [Plotly font overrides](../../streamlit_app/streamlit_app.py#L539), [compact card styles](../../streamlit_app/streamlit_app.py#L49).
- **User impact:** Comparing labels and interpreting dense charts may require zoom or additional effort.
- **Recommended improvement:** Remove overly small universal overrides; use readable responsive defaults, shorter labels, and layouts sized for the actual content.
- **Expected benefit:** Easier scanning and less reliance on hover or zoom.
- **Validation status:** Confirmed - code; this is a readability finding, not a minimum-font-size WCAG violation.

### UX-14 - Main navigation requires substantial horizontal discovery on narrow screens

- **Category / principle:** Navigation/information architecture; H6, H7.
- **Severity:** Medium.
- **Issue / component:** Eight long tab names exceed the available width, followed by additional nested tab structures.
- **Location / evidence:** [Tab scrolling CSS](../../streamlit_app/streamlit_app.py#L208), [main tabs](../../streamlit_app/streamlit_app.py#L2140). At 320px, the main tablist had approximately 284px client width and 1207px scroll width.
- **User impact:** Most destinations are outside the initial visible strip, making navigation less self-revealing.
- **Recommended improvement:** Validate a compact responsive navigation pattern or explicit overflow affordance; retain the selected destination and understandable hierarchy.
- **Expected benefit:** Easier discovery of budget, legal, glossary, and operational views.
- **Validation status:** Confirmed - code and browser geometry; not independently classified as a WCAG reflow failure.

### UX-15 - Stable-looking KPI labels can change meaning or reporting basis

- **Category / principle:** Terminology/consistency; H2, H4.
- **Severity:** Medium.
- **Issue / component:** The Proveedores card changes between a provider count and a Top-10 percentage according to availability. Gasto is procurement-derived rather than paid fiscal execution. Several charts independently toggle annualization.
- **Location / evidence:** [Supplier card branches](../../streamlit_app/streamlit_app.py#L2364), [amount label helper](../../streamlit_app/streamlit_app.py#L1564), [chart controls](../../streamlit_app/streamlit_app.py#L2620), [independent control keys](../../streamlit_app/streamlit_app.py#L5510).
- **User impact:** Users must read changing subtitles and retain different calculation bases across nearby comparisons.
- **Recommended improvement:** Use stable specific labels and units; separate provider count from concentration; show each chart's annualized/raw basis and distinguish procurement value from CGR execution.
- **Expected benefit:** Comparisons remain understandable across institutions and chart selections.
- **Validation status:** Confirmed - code. No assertion that independent annualization itself changes the shared business calculations incorrectly.

### UX-16 - Diagnostic labels and risk classifications lack a consistent analytical contract

- **Category / principle:** Analytical decision support; H2, H4.
- **Severity:** High.
- **Issue / component:** The category HHI routine squares order-row shares without first aggregating by supplier, despite its supplier-concentration context. Executive risk thresholds also differ from peer benchmark thresholds; a timing-anomaly condition compares a currency amount to a mean computed in days.
- **Location / evidence:** [Category HHI](../../streamlit_app/streamlit_app.py#L3298), [executive thresholds](../../streamlit_app/streamlit_app.py#L2378), [peer definitions](../../streamlit_app/legal_benchmarks.py#L87), [timing flag](../../streamlit_app/streamlit_app.py#L3162).
- **User impact:** Identically named risk concepts may convey different meanings, and flags can appear more authoritative than their calculation basis warrants.
- **Recommended improvement:** Have analysts validate supplier-level concentration, compatible units, and each threshold's purpose; publish the approved definitions and clearly distinguish statistical flags from compliance findings.
- **Expected benefit:** More coherent interpretation of exceptions and fewer unsupported decisions.
- **Validation status:** Confirmed - code-level calculation/definition observations; not a full statistical validation or a legal finding.

### UX-17 - A local file timestamp is presented as data freshness

- **Category / principle:** Provenance/system status; H1, analytical traceability.
- **Severity:** Medium.
- **Issue / component:** The header and glossary calculate freshness from the latest local SICOP Parquet modification time. That is not a unified source refresh or coverage date for SICOP, budgets, and legal datasets.
- **Location / evidence:** [Header timestamp](../../streamlit_app/streamlit_app.py#L2099), [glossary freshness](../../streamlit_app/streamlit_app.py#L5260), [more explicit assistant wording](../../streamlit_app/streamlit_app.py#L2127).
- **User impact:** Users may overestimate recency or assume all source families share the same reporting date.
- **Recommended improvement:** Label local file time accurately; show source-specific coverage/retrieval timestamps where available and Unknown otherwise.
- **Expected benefit:** Better-informed period comparisons and confidence in provenance.
- **Validation status:** Confirmed - code. Actual source staleness was not measured.

### UX-18 - Trust-related labels and the policy destination are inconsistent

- **Category / principle:** Help/standards; H4, H10.
- **Severity:** Medium.
- **Issue / component:** Leer politica completa points to `#`. The interface disclaims an audit, but the text-download help and report title describe an audit report.
- **Location / evidence:** [Legal notice](../../streamlit_app/streamlit_app.py#L2085), [download wording](../../streamlit_app/streamlit_app.py#L2344), [report heading](../../streamlit_app/export_reporting.py#L181).
- **User impact:** Users cannot open the promised policy and may misrepresent the status of an exported descriptive analysis.
- **Recommended improvement:** Provide a real accessible policy destination or remove the link; use consistent descriptive-analysis wording in exports.
- **Expected benefit:** Clearer expectations about authority and appropriate use.
- **Validation status:** Confirmed - code; placeholder link also confirmed in the browser.

### UX-19 - Summary-to-procedure investigation requires manual identifier transfer

- **Category / principle:** Analytical navigation; H6, H7.
- **Severity:** Medium.
- **Issue / component:** The available investigation route is an exact-ID text input in a sidebar expander, separate from the tables users inspect.
- **Location / evidence:** [Investigation control](../../streamlit_app/streamlit_app.py#L1225), [panel invocation](../../streamlit_app/streamlit_app.py#L2148), [detailed spending table](../../streamlit_app/streamlit_app.py#L2896).
- **User impact:** Users must locate/copy an identifier and discover a separate control before accessing related records.
- **Recommended improvement:** After repairing UX-02, provide an explicit supported row/detail action that passes the identifier and preserves the analytical context; keep manual lookup as an alternative.
- **Expected benefit:** A shorter, more recognizable overview-to-detail path.
- **Validation status:** Confirmed - code-level navigation design. This does not claim that a promised row-click interaction was browser-tested and failed.

### UX-20 - Assistant recovery wording is less helpful than its traceability

- **Category / principle:** Conversational recovery; H2, H9.
- **Severity:** Low.
- **Issue / component:** The Spanish dashboard uses an English launcher and fixed English unavailable sentence. Unknown vocabulary can trigger that generic answer, while local filter metadata can expose technical widget keys.
- **Location / evidence:** [Unavailable wording](../../streamlit_app/dashboard_assistant.py#L14), [trace and vocabulary validation](../../streamlit_app/dashboard_assistant.py#L208), [dialog labels](../../streamlit_app/dashboard_assistant_ui.py#L64), [local filter keys](../../streamlit_app/streamlit_app.py#L5507).
- **User impact:** Users may not know whether to rephrase, select a supported metric, or change the view.
- **Recommended improvement:** Preserve deterministic fail-closed behavior and any required canonical refusal; add localized recovery guidance, readable filter labels, and direct suggestions from the allowed catalog.
- **Expected benefit:** More understandable next steps without expanding data access or inventing answers.
- **Validation status:** Confirmed - code. The current launcher opens a working panel; the previously reported visibility defect is not an outstanding finding at this revision.

### UX-21 - Chart accessibility equivalents need assistive-technology validation

- **Category / principle:** Accessibility; WCAG 1.1.1 / analytical alternatives.
- **Severity:** High, provisional.
- **Issue / component:** Four sampled executive Plotly wrappers and their first SVG elements had no accessible name/role. Some displayed values have equivalent cards or tables, so missing wrapper attributes alone do not prove inaccessible information.
- **Location / evidence:** Browser DOM sample; [executive gauge rendering](../../streamlit_app/streamlit_app.py#L2390), [chart styling](../../streamlit_app/streamlit_app.py#L539).
- **User impact:** Potential difficulty obtaining chart trends, comparisons, or interactions without visual inspection.
- **Recommended improvement:** Test meaningful tasks with a screen reader and keyboard; document each chart's equivalent summary/table and add alternatives only where needed.
- **Expected benefit:** Equal access to analytical meaning rather than merely chart decoration.
- **Validation status:** **Potential risk, not a confirmed WCAG failure.** Screen-reader output and equivalence were not evaluated.

### UX-22 - Main-tab changes rerun processing/rendering beyond the selected view

- **Category / principle:** Interaction efficiency/system feedback; H1, H7.
- **Severity:** Medium.
- **Issue / component:** Main and analytical tabs trigger reruns; tab bodies still execute without active-tab gating of their processing/rendering. Active-tab checks near the end limit assistant publication, not all dashboard computation.
- **Location / evidence:** [Main tab rerun](../../streamlit_app/streamlit_app.py#L2140), [Gasto tab bodies](../../streamlit_app/streamlit_app.py#L2606), [timing processing](../../streamlit_app/streamlit_app.py#L4158), [assistant publication](../../streamlit_app/streamlit_app.py#L5342), [assistant fragment](../../streamlit_app/dashboard_assistant_ui.py#L69).
- **User impact:** Navigation can perform unnecessary work; the extent of user-visible delay depends on data volume, caching, and hosting.
- **Recommended improvement:** Profile representative main-tab/filter journeys; reuse shared results and lazily render active detail views where safe; provide clear busy feedback for measured slow paths.
- **Expected benefit:** Lower avoidable interaction cost while preserving existing calculations.
- **Validation status:** Confirmed - code execution structure; production latency, scalability, and time savings are not established.

## 8. Critical and High-Priority Issues

No Critical finding is established. Resolve these High issues before adding more analytical features:

| Order | Findings | Why prioritize |
|---|---|---|
| 1 | UX-02, UX-03 | A supported investigation path fails; a report can publish values different from its source dashboard |
| 2 | UX-01, UX-06 | Users need to distinguish populations and unavailable results before trusting summaries |
| 3 | UX-04, UX-05, UX-16 | Legal guidance, cycle endpoints, and diagnostic meanings require accountable domain validation |
| 4 | UX-07, UX-08 | Two specific accessibility failures are established in the local build |
| Validation track | UX-21 | Potential High impact; verify equivalent access before treating it as a confirmed defect |

The order balances impact, recurring workflow exposure, and likely complexity. It is not a security severity assessment.

## 9. Recommended UX Improvements

1. **Establish a presentation contract for every important metric.** Include name, unit, source, applicable filters, numerator/denominator, reporting period, availability state, and benchmark provenance. Reuse existing calculations rather than building competing ones. Addresses UX-01, 03-06, 09, 15-17.
2. **Make analytical state visible and recoverable.** Keep institution/period/filter context near results; add a scoped reset; make saved views actually restore state or accurately describe their reference-only behavior. Addresses UX-09-11.
3. **Repair the investigation and sharing journeys end to end.** Validate schema boundaries and export shapes, then introduce explicit detail actions and consistent descriptive-report wording. Addresses UX-02, 03, 18, 19.
4. **Prioritize summary comprehension.** Put KPIs before exports, improve chart typography, and progressively reveal lengthy detail. Validate responsive navigation rather than assuming a redesign is necessary. Addresses UX-12-15.
5. **Treat accessibility as observable behavior.** Fix the measured color/language issues; then verify keyboard, zoom, focus visibility, target size, status announcements, and chart equivalents across real tasks. Addresses UX-07, 08, 21.
6. **Keep the assistant bounded and contextual.** Preserve read-only catalog execution, source/filter traces, explicit unavailable responses, and context invalidation. Improve localized recovery and display labels, not unsupported reasoning. Addresses UX-20.

## 10. Quick Wins

These are recommendations only; none were implemented.

| Quick win | Finding | Benefit / caution |
|---|---|---|
| Darken the muted foreground token and check affected states | UX-07 | Correct the measured contrast deficit; verify all token backgrounds |
| Replace the `#` policy link or remove its affordance | UX-18 | Deliver the promised help destination |
| Rename the text export as descriptive analysis | UX-18 | Align with the existing disclaimer |
| Use specific stable supplier/concentration labels | UX-15 | Avoid count-to-percentage semantic switching |
| Label the timestamp as local SICOP file modification time | UX-17 | Avoid implying a unified source refresh |
| Make reference-only saved-view behavior explicit | UX-11 | Honest immediate wording while true restoration is designed |
| Display insufficient-sample / unavailable states | UX-06 | Prevent unevaluated values looking reassuringly zero |
| Put export actions after the priority KPI area | UX-12 | Reduce distance to the summary without a dashboard redesign |
| Add readable assistant filter labels and recovery suggestions | UX-20 | Improve comprehension while retaining the required refusal and deterministic boundary |

Legal corrections are not categorized as simple copy edits: they require domain-owner validation.

## 11. Prioritized Improvement Backlog

Complexity is a relative estimate, not a delivery commitment. Low: localized presentation/contract work; Medium: cross-component state or integration work; High: domain validation or substantial analytical/accessibility integration. P1 = next remediation cycle; P2 = subsequent improvement cycle; P3 = refinement. No P0 is assigned on current evidence.

| Priority / ID | Issues | Proposed improvement | User benefit | Complexity | Affected components | Suggested acceptance criteria |
|---|---|---|---|---|---|---|
| P1 / B01 | UX-02 | Repair schema boundary and isolate lookup failures | Complete investigations without losing the dashboard | Medium | Main lookup, drill-through helper | Valid known IDs show available chain records; missing related tables and unknown IDs show distinct recoverable messages; overview remains usable |
| P1 / B02 | UX-03, 18 | Align text export with published metrics and descriptive scope | Trustworthy shared results | Medium | Export caller/formatter | Same filtered dataset produces equal displayed/exported KPI values; populated top rows retain ID/amount/provider; unevaluated anomalies are not zero; report contains period/scope and descriptive disclaimer |
| P1 / B03 | UX-01, 09 | Publish and enforce the approved filter contract | Comparable, predictable views | High | Shared filters, executive, CGR, legal, timing, open stages | Each major component states applicable filters; empty-year behavior is approved and explicit; unknown-date inclusion is visible; numerator/denominator tests cover mixed-scope metrics |
| P1 / B04 | UX-06 | Separate zero, missing, insufficient sample, and failure | Interpret availability correctly | Medium | Cards, source counts, formatters | Below-threshold anomaly samples show Not evaluated; source-load errors do not become zero counts; genuine zero and missing amount render differently |
| P1 / B05 | UX-04, 05, 16 | Validate legal/timing/diagnostic contracts with owners | Avoid unsupported regulatory and risk interpretations | High | Benchmarks, glossary, timeline, anomaly logic | Owner-approved references and applicability agree across views; each duration states actual endpoints; unit checks pass; supplier concentration is invariant to splitting a supplier's identical total across rows when that is the approved metric |
| P1 / B06 | UX-07 | Remediate shared text contrast | Readable context | Low | CSS tokens/header | Normal sampled text reaches at least 4.5:1 against every applicable background; relevant states are recorded and rechecked |
| P1 / B07 | UX-08 | Correct primary document language through a supported approach | Appropriate assistive interpretation | Medium | Streamlit-generated document/localization | Rendered main document identifies Spanish; embedded content declares its own language; verify with DOM and screen-reader language behavior |
| P1 / B08 | UX-21 | Validate chart equivalence before prescribing fixes | Accessible analytical meaning | Medium | Executive and analytical charts | Representative screen-reader/keyboard tasks can obtain values, trends, comparisons, and relevant interactions through chart or equivalent content; confirmed gaps become scoped remediation items |
| P2 / B09 | UX-10, 11 | Visible filter summary/reset and true safe saved-view reuse | Less recall and repeated work | Medium | Sidebar, session state, saved-view UI/storage | Reset scope is explicit; saved-view apply restores all supported selections; overwrite/delete requires confirmation or undo; description is persisted or removed; storage errors are visible |
| P2 / B10 | UX-12, 13, 14 | Prioritize KPIs and improve responsive readability/navigation | Faster orientation | Medium | Header/summary, chart styles, tab navigation | KPIs precede exports; at 320px users have an explicit path to every main destination; representative charts remain legible at tested zoom levels without loss of meaning; detail remains available |
| P2 / B11 | UX-15, 17 | Stable metric names, chart bases, and source-specific freshness | More trustworthy comparisons | Medium | Cards, annualization controls, status/glossary | Provider count never masquerades as concentration; each chart identifies raw/annualized basis; SICOP/CGR/legal coverage dates are distinct or explicitly Unknown |
| P2 / B12 | UX-19 | Add a supported procedure detail action | Reduce manual identifier transfer | Medium | Detail tables, investigation panel | From a visible procedure row, users can open its details and return with selections preserved; keyboard equivalent exists; manual lookup remains available |
| P2 / B13 | UX-22 | Measure and remove avoidable inactive-view work | More efficient navigation | Medium | Main/subtab execution and caching | Record representative baseline timings; approved target is set from that baseline; inactive detail views avoid unnecessary processing; KPI/filter regression tests remain equivalent |
| P3 / B14 | UX-20 | Improve assistant recovery and readable metadata | Clearer next steps | Low | Assistant UI/trace labels | Unsupported questions retain the canonical safe refusal plus localized guidance; suggested questions reference only the current allowed catalog; technical widget keys are replaced in display text |
| P3 / B15 | UX-18 | Complete the policy/help destination | Clear authority boundaries | Low | Legal notice and policy content | Policy link opens a real accessible destination containing the scope/limitations; no placeholder target remains |

Dependencies: B12 depends on B01. Export/label refinements must follow the approved definitions from B03/B05 where semantics are disputed. B08 is a validation item, not permission to assume every chart needs replacement.

## 12. Overall UX Assessment

The dashboard offers meaningful analytical breadth and useful internal building blocks. It is better characterized as **feature-rich with substantial interpretation and workflow friction** than as a minimal or unfinished prototype.

The most important improvement is a consistent relationship between **selection -> population -> calculation -> label -> exported evidence**. Visual modernization alone would not resolve the highest-impact findings. Conversely, existing native controls, tables, help, and deterministic assistant should be retained where they work.

The 51.9/100 estimate reflects these observed risks and positive capabilities. It does not imply a validated user-satisfaction level, legal compliance judgment, WCAG conformance percentage, or production reliability statistic.

## 13. Recommended Next Steps

1. Review the High findings with the product owner, data owner, developer, and regulatory/domain reviewer. Confirm intended populations, definitions, and authoritative benchmark sources.
2. Reproduce B01/B02 in the normal application test suite, then prioritize corrections. Add regression cases for unavailable data, empty selections, and exported/displayed equality.
3. Resolve the measured contrast/language failures and perform task-based accessibility checks with keyboard, screen reader, zoom, and representative mobile devices.
4. Evaluate representative tasks with consenting users from leadership, operational, analyst, and public-interest audiences. Suggested tasks: explain a filtered KPI, compare a CGR period, investigate a procedure, identify a supplier driver, and export a result with its limitations.
5. Measure completion, errors, assistance, time, and comprehension in those future sessions; collect satisfaction feedback. Establish baselines before setting improvement targets.
6. Re-score after validated remediation and browser verification of the deployed revision. Keep confirmed fixes, remaining hypotheses, and production-only observations separate.

No recruitment, user sessions, application fixes, commits, or deployment were performed for this assessment.

## 14. Assessment Limitations

- Source inspection was recursive but not a line-by-line audit of every historical script or every data record. Conclusions target the active application and its relevant dependencies.
- Browser findings describe the locally served assessed revision, not a verified production rollout. No authentication or hosting controls were bypassed.
- Browser inspection sampled the default institution, desktop and narrow CSS viewports, and the assistant interaction. It did not exhaust every institution, filter combination, page interaction, download, or external reference.
- Runtime checks used real local schema for the lookup and a synthetic in-memory fixture for export shape. They are not end-to-end production tests, and did not modify source records.
- No real mobile-device, full zoom, complete keyboard-cycle, screen-reader, automated accessibility suite, or all-color-pair audit was completed. Positive samples are not global accessibility passes.
- No user testing, user analytics, interviews, satisfaction measurement, or statistical UX study was performed. Audiences, impacts, and benefits are interpretation-based where identified.
- Legal correctness, audit validity, financial completeness, and statistical model validity require accountable specialist review. Repository contradictions are reported rather than silently resolved.
- Main-tab execution inefficiency is supported by code, but no production performance profile or representative latency benchmark establishes its practical magnitude.
- No security penetration test, authorization audit, data-quality audit, or deployment assessment is claimed.
- Only this assessment report was created. Application functionality, business calculations, data, configuration, and dependencies were not changed.
