# High-Priority UX Implementation Plan

## Source and scope

- Sole source: [UX_Usability_Heuristic_Assessment.md](UX_Usability_Heuristic_Assessment.md), dated 2026-11-06, assessed revision `7cf9a81b7424435fc4649c29663c1b1e4e5bd7a1`.
- The supplied Word file could not be read because it is rights-protected. The user explicitly authorized the existing Markdown assessment as the sole source. Its content is not inferred from the Word file.
- Current application worktree is clean at the assessed revision.
- Selected inventory: UX-01 through UX-08, UX-16, UX-21: ten explicitly High findings, including the provisional accessibility risk.
- P1 backlog items B01-B08 inform acceptance criteria only for those High findings. Bundled Medium findings do not enter scope merely because they share a backlog row.
- No production configuration, dependencies, sources, credentials, deployment, commit, or business-rule changes are planned.

## Finding inventory and mapping

Classification: A = confirmed and implementable; B = already resolved; C = partially applicable; D = blocked; E = not reproducible; F = outside codebase. These initial classifications must be revisited against validation results.

| ID / severity / principle | Problem and assessment evidence | Current mapping / classification | Proposed implementation and acceptance evidence | Risks / dependencies |
|---|---|---|---|---|
| UX-01 / High / H1, H4 | Shared-looking filters govern different populations; receiving-offer numerator and broader unawarded denominator are not explicit | A: main filters, executive summary, peer context, timing, open-stage and legal views retain the assessed scopes | Add concise per-component scope captions including selected values, exclusions, local filters, and executive numerator/denominator. Preserve the existing populations and calculations. Test rendered contracts under changed selections | Must not implement Medium UX-09's change to empty-year semantics or UX-10's reset/filter-chip redesign |
| UX-02 / High / H5, H9 | Valid lookup fails because raw contracts use `nro procedimiento`, helper expects `número procedimiento` | A: `drill_through.py`, main lookup panel | Resolve documented procedure-key aliases at the shared boundary; distinguish missing related data, no match, and malformed schema; keep overview usable on a recoverable lookup failure. Add raw-schema and AppTest regression cases | Preserve returned records and current exact-ID behavior. Do not add Medium UX-19 row navigation |
| UX-03 / High / H4, H5 | Text report receives no anomaly results and incompatible top-row columns | A: `export_reporting.py`, summary export caller | Pass existing calculated anomaly values and canonical top-row fields, validate required fields instead of substituting zero, include period/filter/source context, preserve unavailable states. Compare rendered and exported results | Preserve compatible legacy helper calls. Medium UX-18's title/policy changes are excluded |
| UX-04 / High / H2, H4, H10 | Legal identifiers and year/object thresholds conflict | D: benchmark definitions, legal introduction, glossary, catalog | No change until accountable legal/domain owner supplies approved source, year, regime, object applicability, and versioning requirements | Assessment explicitly requires owner validation; cannot infer which definition is authoritative |
| UX-05 / High / H2, H4 | Detailed cycle total ends at contract notification, not purchase order; configured references are called legal maxima | A for presentation: timing view and cycle helper documentation | Label actual observed endpoints and unavailable purchase-order dates; describe configured duration comparisons as references, not verified legal compliance. Keep dates, thresholds, categories, and calculations unchanged. Add label/endpoint tests | Detailed timing may have independent data-shape limitations; do not broaden into an unapproved calculation rewrite |
| UX-06 / High / H1, H9 | Unevaluated anomalies, legal load failures, zero, and missing values collapse into reassuring values | A: summary preparation/cards/gauges, legal count loader, currency formatters, exports, assistant catalog | Reuse existing sample threshold; render insufficient sample explicitly, expose recoverable source errors without sensitive paths, distinguish zero and missing. Tests for zero, missing, <10 positive records, source failure, and export consistency | Update all directly affected consumers; no new anomaly rule or source behavior |
| UX-07 / High / WCAG 1.4.3 | Muted token has 4.417:1 contrast on white | A: shared CSS token | Darken only the muted token; numerically verify >=4.5:1 on its card/canvas/soft backgrounds and sample computed browser styles | Preserve palette and typography; no Medium readability redesign |
| UX-08 / High / WCAG 3.1.1 | Generated root document declares English on a predominantly Spanish dashboard | A: application initialization | Use the installed Streamlit 1.58 supported, non-iframed `st.html(..., unsafe_allow_javascript=True)` API with a constant trusted script setting the root language to Spanish. Verify actual rendered DOM. Never interpolate user input or modify installed packages/configuration | Initial framework loading shell may precede the application script; record that boundary and remaining screen-reader validation |
| UX-16 / High / H2, H4 | Supplier HHI basis, mixed-unit flag, and risk thresholds require an approved analytical contract | D: category concentration, timing anomaly flag, executive/peer thresholds | No calculation or threshold change without analyst approval of definitions, units, aggregation level, and intended threshold differences | Assessment asks analysts to validate before publishing approved definitions; no invented replacement rules |
| UX-21 / High provisional / WCAG 1.1.1 | Missing chart wrapper names do not establish absence of equivalent access | D pending assistive-technology validation: executive Plotly gauges and companion summaries | Inspect existing text equivalents; record observable browser/keyboard evidence. Do not replace charts or claim a full screen-reader pass without a real AT evaluation | B08 is a validation task; missing a role alone is not a confirmed failure. Owner/accessibility reviewer must validate meaningful tasks |

## Expected application files

- [Main dashboard](../../streamlit_app/streamlit_app.py): scoped presentation, lookup recovery, existing-result export wiring, availability states, token, language, timing labels.
- [Lookup helper](../../streamlit_app/drill_through.py): schema compatibility and related-source status.
- [Export helper](../../streamlit_app/export_reporting.py): validated, backward-compatible result presentation.
- [Timeline helper](../../streamlit_app/timeline_analysis.py): documentation of existing endpoint, not changed calculations.
- A focused new unittest module and, where useful, existing real-dashboard AppTest coverage. Use existing unittest/AppTest infrastructure; no framework installation.

## Excluded findings

UX-09, UX-10, UX-11, UX-12, UX-13, UX-14, UX-15, UX-17, UX-18, UX-19, UX-22 are Medium; UX-20 is Low. Their behavior changes, redesigns, P2/P3 enhancements, optional optimizations, policy link, saved-view restoration, navigation, typography, freshness relabeling, and assistant recovery improvements are excluded.

## Validation sequence

1. Reproduce current High defects with local raw schemas and focused helper checks before edits.
2. Add focused regression tests for implemented findings; use existing datasets and in-memory fixtures, never mutate source files.
3. Run focused unittest tests, Python syntax checks, and existing dashboard/assistant regression tests. Escalate only if targeted failures require it.
4. Run unchanged deployment configuration locally; inspect in a separate isolated Edge window. Validate root language, measured contrast, updated scope/availability text, valid/unknown lookup recovery, and preserved assistant keyboard behavior.
5. Explicitly mark unperformed screen-reader, production, real-device, or user validation. Do not substitute a build for UX acceptance evidence.
6. Create [implementation report](high-priority-ux-implementation-report.md) with all ten findings' final classifications, files/tests, exclusions, blockers, and remaining validation.

## Blocked or clarification required

- UX-04: legal/domain owner must approve authoritative references and contextual threshold definitions.
- UX-16: analytical owner must approve supplier-level HHI semantics, compatible timing flag units, and whether threshold differences are intentional.
- UX-21: accessibility reviewer must validate screen-reader/keyboard tasks and chart/table equivalence before prescribing a chart remediation.

The implementation will proceed with the seven clearly supported High findings rather than silently resolving those ambiguities.
