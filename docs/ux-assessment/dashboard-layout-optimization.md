# Dashboard Layout Optimization

## 1. Executive Summary

The existing Streamlit dashboard has been refined rather than redesigned.
The purple-and-white visual identity, Spanish navigation, analytical workflows,
and data sources remain in place.

The inventory covers **8 root pages, 23 root/nested navigation nodes, and
18 distinct leaf views**. Ten observed layout problem categories were addressed,
including obstructive fixed branding, clipped chart text, overlapping reference
labels, crowded supplier facets, truncated KPI context, and mobile glossary
overflow. Shared grid, spacing, control, and dialog standards also improve
consistency across the application.

The work changes presentation only. It does not redefine KPIs, legal references,
statistical thresholds, source records, filters, saved-view behavior, permissions,
or the deterministic assistant's answer logic.

Implementation baseline: application commit `be6aa06`. Application changes were
committed as `05c3e1b4d7859048ad8ffa2566e009116d2cef71`, pushed to `main`, and
verified live on November 6, 2026. This report and its screenshot evidence remain
local, excluded from the application commit at the user's request.

## 2. Views Reviewed

Root pages and nested nodes are not double-counted as independent rendered views.
For example, Gasto is a parent with five leaf layouts; Sin Adjudicar has two
additional nested layouts.

| Root page | Leaf routes reviewed | Components included |
|---|---|---|
| Resumen Ejecutivo | `executive` | Five KPI cards, export controls, three status cards and gauges, stage bar chart, navigation guide, scope/freshness captions |
| CGR Presupuesto | `cgr-overview`, `cgr-accounts` | Five shared budget cards, annual charts/table, account/year/flow/search/level controls, account bar chart, detail table, download and source controls |
| Gasto | `awards`, `anomalies`, `suppliers`, `bidders`, `awards-no-contract` | KPI rows, annualization controls, amount/category/time charts, anomaly charts and reference lines, provider treemap/facets/concentration, selected-provider detail, bidder and procedure tables, exports and collapsed details |
| Marco Legal y Contexto | `legal-context` | Context cards, explanatory content, indicators and risk disclosures |
| Duración de Procesos | `timing` | Three overview KPIs, histograms, scatter/box/time-series charts, cycle statistics, configured-reference comparison, expanded process breakdowns and tables |
| Adjudicaciones abiertas por etapa | `open-detail`, `open-recent`, `contract-no-order` | Stage and procedure filters, counts, recent/detail/contract tables, supporting charts and downloads |
| Correlaciones Legales | `laws`, `cases`, `audits`, `correlations` | Four common KPIs, local selectors, law/case/audit details and links, evidence/correlation tables and charts |
| Glosario | `glossary` | Source-reference Markdown table, freshness note, search, complete-term dataframe, procurement-threshold dataframe |

### Shared and conditional surfaces

The supplementary inventory contains **23 named states**:

- Quick Guide: opening section, five other sections, and expanded FAQ.
- Assistant: empty conversation and suggested-question response.
- Sidebar: filters, save form, load state, source coverage, Guides, Glossary,
  Escalation, expanded glossary definition, and glossary search.
- Manual procedure lookup: General Information, Timeline, Risk Flags, Related
  Procedures, and not-found recovery.

Main-view captures expand available detail/explanation disclosures. Default
supplier, law, case, and audit selections exercise their conditional details.
Native row-selection drill-through and return are additionally covered by
application integration tests.

The expanded embedded-guide menu adds one conditional state, captured at the
tablet and mobile sizes where that control is displayed.

Primary implementation evidence:
[main dashboard](../../streamlit_app/streamlit_app.py),
[CGR view](../../streamlit_app/cgr_budget_view.py),
[assistant UI](../../streamlit_app/dashboard_assistant_ui.py), and
[embedded guide](../../streamlit_app/observador_quick_start_guide.html).

## 3. Alignment Issues Identified

Counts below represent **problem categories**, not every affected label or
viewport. Preventive standardization is described separately and is not used to
inflate the corrected-issue count.

| ID | Observed issue | Evidence | Correction |
|---|---|---|---|
| L01 | Fixed FA branding overlays analytical content | Baseline screenshots and fixed-position CSS | Normal-flow, right-aligned footer |
| L02 | Padded chart wrappers exceed usable column boundaries or clip edges | Baseline mobile/CGR/provider component bounds | Remove inner chart/dataframe wrapper padding; use bounded wrappers and figure margins |
| L03 | Untitled plots render an unintended `undefined` heading | Executive baseline gauges/stage chart | Explicit empty figure-title text |
| L04 | Long chart titles extend beyond mobile chart boundaries | Baseline provider/timing chart-title bounds | Word-preserving line breaks, consistent title placement and reserved space |
| L05 | Long account/provider/procedure labels extend outside their figures | Baseline chart bounds and account-label screenshots | Wrapped display aliases, automatic axis margins and density-aware bar heights |
| L06 | Provider facets repeat unrelated providers and crowd multiline tick labels | Shared categorical axes; rendered facet crops; actual-trace density test | Independent categorical axes, label-aware facet height and proportional row/column spacing |
| L07 | Facet category headings collide on narrow screens | Baseline mobile provider plot: 27 annotation collisions | Bounded 1100px analytical surface inside its own scrolling viewport |
| L08 | Reference annotations collide with one another | Baseline cycle chart: 13 desktop/15 mobile annotation collisions; full-matrix mobile anomaly finding | Preserve the reference lines/values and move full descriptions to wrapping captions |
| L09 | KPI context is ellipsized despite available vertical space | Executive baseline KPI delta text | Wrap delta text and retain equal-height metric rows |
| L10 | Glossary source table creates mobile main-canvas overflow | Full-view mobile glossary measurement | Bound Markdown tables, preserve complete words in entity names, wrap long content and contain any necessary table scrolling |

Baseline evidence: [measured results](layout-validation/before/results.json).
Those early stitched captures repeat the fixed toolbar at some seams; this is a
capture artifact, not an additional application defect. Later capture stitching
crops the toolbar from subsequent segments.

Additional code-confirmed constraints standardized without claiming an original
browser failure: CGR's five-column-until-620px card grid, fixed-height guide
embedding, narrow dialog control ratios, and uncentered header actions.

## 4. Layout Improvements Implemented

### Canvas, rows, cards, and controls

- Retained the existing Streamlit layout framework and desktop content ratios.
- Added reusable spacing/control tokens and an auto-fitting KPI grid.
- Scoped metric-row detection to immediate metric children, so content rows
  containing nested metrics are not accidentally converted into KPI grids.
- Applied equal-height cards within metric rows, consistent padding, tabular
  numbers, and wrapping labels/deltas.
- Standardized CGR cards against the same minimum width, spacing, and padding.
- Allowed content and dialog control rows to wrap without changing widget keys
  or callback behavior.
- Centered header actions beside the title. **Guía Rápida remains above
  Preguntar al dashboard.**
- Kept branding, but removed its fixed overlay position.

### Charts and tables

- Centralized presentation in
  [style_dashboard_figure](../../streamlit_app/dashboard_presentation.py).
- Kept all plotted x/y values, selected records, hover data, calculations,
  reference positions, numeric ranges, and existing chart interactions.
- Retained distinct chart heights where appropriate. Compact gauges have their
  own readable plot-area budget rather than inheriting Cartesian-axis margins.
- Wrapped display text without shortening source names; added automatic margins
  and density-aware horizontal-bar heights.
- Prevented outside bar-value text from being cut by the axis clip region.
- Preserved the provider Top-5 data and shared amount comparison while separating
  categorical axes. Facet spacing now accommodates wrapped provider names.
- Moved crowded anomaly/cycle reference descriptions into adjacent captions.
  Their values, units, colors, line styles, and definitions remain unchanged.
- Bounded Markdown tables and retained native dataframe internal scrolling.

### Dialogs and guide

- Bounded dialogs to the available viewport with internal vertical scrolling.
- Stacked the assistant's select/action row at narrow widths instead of wrapping
  its button into a narrow vertical text column.
- Bounded conversation history and wrapped preformatted response text.
- Replaced the guide's 860/920px iframe heights with a 640px baseline and
  viewport-relative limit.
- Improved embedded guide padding, long-title wrapping, and FAQ-icon alignment.

## 5. Shared Grid and Spacing Standards

| Element | Standard |
|---|---|
| Main canvas | Maximum 1600px; centered; 1.5rem desktop horizontal padding |
| Mobile canvas | 1rem horizontal padding at widths up to 640px |
| Shared gap | `--obs-gap: 1rem` |
| Card padding | `--obs-card-padding: 1rem` |
| KPI columns | `repeat(auto-fit, minmax(min(100%, 14rem), 1fr))` |
| KPI minimum height | 118px; actual row height accommodates wrapped content |
| Status-card minimum height | 126px |
| Button minimum height | `--obs-control-height: 2.5rem` |
| Content/control rows | Existing desktop ratios; wrapping below 1100px with 24rem preferred column basis |
| Chart typography | Existing 12px readable axis/legend scale; 15px figure titles |
| Chart labels | Word-preserving title/annotation breaks; 20-character axis-label wrapping target |
| Chart spacing | Title-aware top margins, automatic axis margins, bounded horizontal legends |
| Dense provider facets | 1100px internal analytical surface; label-aware height and proportional facet gaps |
| Footer | Normal document flow; 48px logo; no content overlay |

These are shared patterns, not a rule that every chart or table must have the
same dimensions.

## 6. Responsive Design Improvements

| Requested viewport | Layout behavior reviewed |
|---|---|
| 1920 x 1080 | Centered bounded canvas, balanced desktop ratios, aligned KPI and chart rows |
| 1440 x 900 | Standard desktop grid, wrapped long labels and aligned controls |
| 1366 x 768 | Laptop density, chart boundaries and viewport-bounded dialogs |
| 768 x 1024 | Auto-fitting KPI columns, wrapping content/control rows, accessible sidebar |
| 390 x 844 | Single-column reading order, visible filter/navigation controls, wrapped KPI context, stacked dialog actions |

Necessary internal scrolling is intentional:

1. Native dataframes/Markdown tables can retain a readable wide table surface.
2. The dense three-column provider-facet plot scrolls inside its own container;
   a visible caption explains this on small screens.
3. Native tab strips retain their existing arrows/scroll behavior; the existing
   mobile view selector remains available.

These do not justify horizontal overflow of the overall document/main canvas.

## 7. Visual Validation Results

Validation uses the actual local application in a dedicated **separate Microsoft
Edge window**, not the integrated browser. The harness navigates native tabs,
scrolls the real main canvas to mount charts, captures/stitches screenshots, and
records element geometry. It checks the actual emulated CSS viewport against the
requested dimensions.

Final capture results are recorded in:

- [Main-view results](layout-validation/after/results.json)
- [Supplementary-panel results](layout-validation/panels/results.json)
- [Main-view screenshots](layout-validation/after/)
- [Panel screenshots](layout-validation/panels/)

Desktop contact sheets cover all 18 leaf layouts:
[1](layout-validation/gallery-1.png),
[2](layout-validation/gallery-2.png),
[3](layout-validation/gallery-3.png),
[4](layout-validation/gallery-4.png),
[5](layout-validation/gallery-5.png), and
[6](layout-validation/gallery-6.png).
Full-size captures and a [mobile detail sheet](layout-validation/mobile-details.png)
support closer inspection of labels and cards; the reduced desktop contact
sheets alone are not a text-readability test.

**All 207 unique rendered view/state-and-viewport combinations passed the strict
geometry checks:** 90 main-view captures and 117 supplementary captures.

| Viewport | Main views | Supplementary states | Measured defects |
|---|---:|---:|---:|
| 1920 x 1080 | 18 | 23 | 0 |
| 1440 x 900 | 18 | 23 | 0 |
| 1366 x 768 | 18 | 23 | 0 |
| 768 x 1024 | 18 | 24 | 0 |
| 390 x 844 | 18 | 24 | 0 |
| **Total** | **90** | **117** | **0** |

Both expanded guide menus expose all six navigation links without embedded
horizontal overflow. Main-view captures include the final glossary word-wrapping
refinement at all five sizes. Repeated captures replace existing matrix entries;
they are not counted as additional unique checks.

Checks include document/main overflow, component-to-column boundaries,
intersecting sibling columns, metric-row height differences over 2px, metric text
truncation, chart-title/tick/annotation/bar-value bounds, annotation collisions,
provider tick-label collisions, fixed-logo positioning, and dialog boundaries.
The intentionally scrolling provider plot is assessed within its own bounded
surface rather than incorrectly treated as page overflow.

Screenshot inspection covered all 18 desktop layouts through the regenerated
contact sheets, plus full-size/targeted mobile views and representative guide,
assistant, sidebar, and procedure-detail panels. Corrected screenshot stitching
was also checked against a simulated fixed-header canvas so that capture seams
do not erase KPI labels or values.

**All 115 regression tests passed**, including seven focused layout tests:

- Word-preserving label wrapping.
- Empty-title handling.
- Sufficient compact-gauge plot area.
- Unclipped outside bar labels.
- Plotted-value, range, hover-data and reference-line immutability.
- Idempotent shared figure styling.
- Actual supplier-facet record counts, independent categorical axes, and
  sufficient vertical space for the rendered label density.

The full suite also exercises existing filtering, saved-view safety, lazy
navigation, assistant behavior, row-selected procedure detail/return, and
data-unavailable states. Syntax compilation and Git whitespace checks supplement
the tests; there is no separate front-end build pipeline for this Streamlit app.
The seven layout tests also passed a final targeted rerun. Geometry checks are
bounded automated assertions, not a guarantee about every possible visual state.

### Production release verification

The complete 115-test suite passed again before the release commit.
After pushing `05c3e1b`, a separate Edge window verified the
[live dashboard](https://sicop-adjudicaciones-dashboard-v6gzykauvfgijxeucff2yd.streamlit.app/):

- Executive view: responsive metric grid, shared 1rem spacing, normal-flow
  branding, connected/idle runtime, and no application exception.
- CGR view: five budget cards, two rendered charts, and no main-canvas
  horizontal overflow.
- Mobile assistant at a 390 x 844 application viewport: launcher opened the
  dialog; the suggested question returned a real "Resultados disponibles"
  response without runtime errors. The test conversation was cleared afterward.

Release screenshots:
[Executive](layout-validation/release/executive-desktop.png),
[CGR](layout-validation/release/cgr-desktop.png), and
[mobile assistant](layout-validation/release/assistant-mobile.png).
These focused hosted checks are separate from the 207-case local layout matrix;
the complete matrix was not repeated against production.

## 8. Files Modified

| File | Change |
|---|---|
| [streamlit_app.py](../../streamlit_app/streamlit_app.py) | Shared CSS/grid, header/footer, guide sizing, provider facets and reference-label presentation |
| [dashboard_presentation.py](../../streamlit_app/dashboard_presentation.py) | Reusable pure figure/label presentation helpers |
| [cgr_budget_view.py](../../streamlit_app/cgr_budget_view.py) | Responsive cards and shared spacing/type scale |
| [dashboard_assistant_ui.py](../../streamlit_app/dashboard_assistant_ui.py) | Scoped history container for viewport-aware sizing |
| [observador_quick_start_guide.html](../../streamlit_app/observador_quick_start_guide.html) | Embedded responsive spacing and wrapping |
| [test_dashboard_layout.py](../../streamlit_app/test_dashboard_layout.py) | Seven presentation/data-preservation regression tests |
| [validate_dashboard_layout.py](../../streamlit_app/validate_dashboard_layout.py) | Reproducible isolated-Edge screenshot and geometry validation |
| [README.md](../../streamlit_app/README.md) | Layout standards and validation instructions |
| [requirements.txt](../../streamlit_app/requirements.txt) | Raises the existing Plotly minimum to 6.3 for bounded legend height |
| This report and linked captures | Requested implementation summary and visual evidence |

No new application dependency was added. The existing Plotly minimum was raised
for the legend-height API; validation used the already-installed Plotly 6.8.
Data snapshots, authentication configuration, source connections, and deployment
configuration were not changed.

## 9. Remaining Issues or Limitations

- Captures use local snapshots and the default Montes de Oca institution.
  They do not prove every possible institution/filter/data-length combination.
- Geometry checks and screenshot inspection are not exhaustive pixel-diff,
  screen-reader, physical-device, or human usability testing.
- Dense treemap tiles still rely on their existing hover/zoom interactions;
  all 100 supplier combinations cannot be simultaneously text-readable at 390px.
  Large tables likewise retain necessary internal scrolling.
- The guide's legacy fallback and unavailable-source branches are covered by
  source review/existing tests where applicable, not represented as browser
  reproductions of production outages.
- Saved-view forms are inspected without saving, overwriting, or deleting a
  user's persistent views.
- Native row-selection drill-through is integration-tested; the supplementary
  browser matrix uses the manual lookup to inspect the shared detail renderer.
- Streamlit test-ID/DOM selectors and Plotly rendering behavior are
  version-sensitive. Re-run the harness after framework upgrades.
- The earlier specialist-dependent UX-04, UX-16 and UX-21 remain outside this
  layout-only change. No legal/statistical redefinition or accessibility
  certification is implied.
- Only application changes were committed and deployed. This report and all
  visual-validation evidence remain local by the user's explicit release-scope
  selection.
