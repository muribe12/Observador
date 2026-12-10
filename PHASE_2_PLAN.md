# PHASE 2 IMPLEMENTATION PLAN (Near-term: 4 weeks)
## Observador de Gasto Público (SICOP) Dashboard

**Status:** Ready for Implementation  
**Priority:** High (Medium-term strategic value)  
**Effort Estimate:** 4 weeks of development  
**Target Completion:** July 20, 2026

---

## 🎯 PHASE 2 OBJECTIVES

Build on Phase 1's legal/transparency foundation to add **interpretive guidance**, **contextual benchmarks**, and **transaction-level drill-through** capabilities. This transforms the dashboard from descriptive analysis to decision-support tool.

---

## 📋 PHASE 2 TASKS (6 deliverables)

### **TASK 1: Regulatory Benchmark Context Panel** (1 week)
**Goal:** Help users understand if procurement patterns comply with Costa Rican law thresholds and peer norms.

**What to Add:**
1. **New Tab: "⚖️ Marco Legal y Contexto"** (between "Anomalías" and "Adjudicaciones abiertas")
   - Section 1: **Montos de Ley**
     - Display applicable threshold bands from Ley General de Contratación Pública (LGCP)
     - Show breakdown by procedimiento type (Directa, Abreviada, Mayor, Menor, Reducida, por Excepción, Especiales)
     - Link to official LGCP articles
     - Include year-specific thresholds (adjust for inflation/legal changes)
   
   - Section 2: **Contexto de Pares**
     - Comparison bench: Show distribution of concentration, cycle time, anomaly rates across Costa Rican municipalities
     - Display current institution vs. peer median/percentile
     - Create mini cards: "Esta institución está en percentil 72 de concentración de proveedores"
     - Data source: Historical SICOP aggregation (if available) or estimated baselines
   
   - Section 3: **Indicadores de Riesgo Legal**
     - Red flags per LGCP compliance: excepción procedures without justification, cycling between directa/abreviada, patterns
     - Mapping to audit findings (CGR historical patterns)
     - Guidance on when to escalate to legal

**Implementation Details:**
- Add markdown sections with LGCP article citations
- Create comparison dataframe from historical SICOP data (or use Costa Rican gov benchmarks)
- Use Plotly box plots to show distribution comparisons
- Add citations/links to official sources (Hacienda, LGCP, CGR resolutions)

**Files to Modify:**
- `streamlit_app.py`: Add new tab after anomalies
- Create `legal_benchmarks.py` helper module for threshold lookups
- Consider creating `data/costarica_procurements_benchmark.csv` with peer data

---

### **TASK 2: Transaction-Level Drill-Through** (1.5 weeks)
**Goal:** Allow users to click from summary view → see underlying transaction details and documentation.

**What to Add:**
1. **Interactive Procedure Summary Table** (improve existing "📊 Adjudicaciones" tab)
   - Make "Número de Pliego" column clickable (hyperlink style, blue underline)
   - On click → expand row or open modal with transaction details:
     - **Adjudicación Details:** Awarded amount, awarded to, date, justification (if excepción)
     - **Contrato Details:** Contract amount, start date, end date, contract type
     - **Orden de Pedido Details:** PO amount, PO date, delivery schedule
     - **Proveedores Details:** Company name, cedula, address, history with this institution
   
2. **Modal/Expander Interface**
   - Use Streamlit expander or `st.modal()` (if available in version)
   - Show timeline: Pliego Publicado → Adjudicación → Contrato Firmado → Orden de Pedido
   - Display any legal documents/PDFs (if stored in data)
   - Compare to similar procedures (same category + type) for benchmarking
   
3. **Document Attachment Support** (Phase 2B - optional)
   - Link to resolution/decision PDFs (if available in SICOP export)
   - Fallback: Link to external SICOP portal for document retrieval

**Implementation Details:**
- Add `st.click_handler()` or use selectbox as intermediary (limitation of Streamlit's callback model)
- Workaround: Use session state to track selected procedure
- Create `expand_procedure_detail()` function to fetch and format transaction details
- Build horizontal timeline chart using Plotly for stage progression

**Files to Modify:**
- `streamlit_app.py`: Modify "📊 Adjudicaciones" subtab to add interactivity
- Create `transaction_detail.py` helper module
- Possibly migrate to Streamlit 1.20+ if modal support needed

---

### **TASK 3: "How to Interpret This Dashboard" Guidance Panel** (1 week)
**Goal:** Teach users the correct mental model for reading procurement data without misinterpreting anomalies as fraud.

**What to Add:**
1. **New Sidebar Module: "❓ Guía de Lectura"** (collapsible section in left sidebar)
   - **Section 1: "¿Qué tipo de información hay aquí?"**
     - What the dashboard shows (descriptive analysis of SICOP data)
     - What it does NOT show (legal conclusions, audit results, criminal activity)
     - Analogy: "Like a medical X-ray—shows patterns, doesn't diagnose disease"
   
   - **Section 2: "¿Cómo interpretar cada sección?"**
     - "Anomalías": Statistical outliers, not fraud indicators
     - "Concentración": May reflect specialization, not monopoly
     - "Ciclos Acelerados": May reflect efficiency or real urgency
     - "Etapas": Shows workflow stage, not legal status
   
   - **Section 3: "¿Cuándo escalar a autoridades?"**
     - Checklists for when to investigate further
     - Links to CGR, SINALEVI, Nexus (corruption reporting channels)
     - When to involve legal counsel
   
   - **Section 4: "Glosario Interactivo"**
     - Searchable terms (upgrade from static table to `st.selectbox()` + details)
     - Include usage examples for each term

2. **"Tips" Callout Cards**
   - Rotate through interpretation tips in sidebar
   - E.g., "Concentración alta no siempre indica corrupción. Analiza contexto: especialización técnica, mercado reducido, o relaciones comerciales legítimas."
   - Add "✅ Lo hiciste bien" feedback when user makes correct interpretations

**Implementation Details:**
- Add sidebar expander with multi-section markdown + interactive elements
- Build searchable glossary using Streamlit columns + conditional display
- Create `interpretation_guidance.py` helper module with tip rotation logic
- Use `st.session_state` to track tip rotation across sessions

**Files to Modify:**
- `streamlit_app.py`: Add sidebar guidance module
- Create `interpretation_guidance.py` helper
- Upgrade glossary from static table to interactive search component

---

### **TASK 4: Stage-Time SLA Metrics & Control Charts** (1.5 weeks)
**Goal:** Show procurement cycle performance and detect delayed procedures (workflow bottlenecks).

**What to Add:**
1. **New Tab: "⏱️ Duración de Procesos"** (after legal context tab)
   - Section 1: **Timeline Analysis by Stage**
     - Calculate days from:
       - Pliego publicado → Adjudicación
       - Adjudicación → Contrato
       - Contrato → Orden de Pedido
       - Pliego → Orden de Pedido (total)
     - Display as Plotly box plots grouped by procedimiento type
     - Show median + IQR + outliers
   
   - Section 2: **SLA Performance**
     - Define SLAs per procedure type (based on LGCP + best practices):
       - Directa: 7-14 days
       - Abreviada: 21-30 days
       - Mayor: 45-60 days
       - Menor: 30-45 days
       - Reducida: 14-21 days
     - Show % compliant vs. delayed
     - Create semáforo gauge: Verde (✅ On-time), Amarillo (⚠️ At-risk), Rojo (❌ Delayed)
   
   - Section 3: **Control Charts**
     - Plot cycle time trend over months (line chart)
     - Add control limits (mean ± 2σ) to detect shifts
     - Highlight months with unusual delays
   
   - Section 4: **Bottleneck Analysis**
     - Which stage takes longest (by % of total time)?
     - Which stage has most variance?
     - Recommendations: "64% del tiempo se invierte en etapa Adjudicación. Considera simplificar requisitos de evaluación."

2. **Procedure Backlog Report**
   - Procedures stuck at each stage for >SLA days
   - List with ages (e.g., "23 días sin adjudicación")
   - Risk assessment: "Procedimiento a riesgo de cancelación si no se resuelve en 7 días"

**Implementation Details:**
- Calculate timestamp differences using pandas
- Build Plotly box plots, line charts, and gauge charts
- Create `timeline_analysis.py` helper module with SLA definitions
- Use `st.metric()` for KPI summary cards
- Add warning threshold logic for backlog escalation

**Files to Modify:**
- `streamlit_app.py`: Add new "⏱️ Duración de Procesos" tab
- Create `timeline_analysis.py` helper module
- Ensure timestamp data is accurate in parquet files (may need data validation)

---

### **TASK 5: Interactive Glossary Upgrade** (0.5 weeks)
**Goal:** Transform static glossary table into searchable, contextual reference tool.

**What to Add:**
1. **Searchable Glossary Module** (replace "📖 Glosario" tab behavior)
   - Add search box: `st.text_input("Buscar término...")`
   - Real-time filtering of glossary dataframe
   - Display matching terms with definitions + related links
   - Add usage examples for each term ("Ejemplo en dashboard: ...")
   
2. **Contextual Links**
   - In each glossary entry, add links to relevant dashboard sections
   - E.g., "Anomalía" → links to "🚨 Procedimientos Estadísticamente Inusuales" section
   - E.g., "Concentración" → links to "🔎 Proveedores" section
   
3. **Tip Injection**
   - When user searches for term, show associated interpretation tip
   - E.g., Search "Concentración" → "💡 Recuerda: Concentración alta no siempre = corrupción"

**Implementation Details:**
- Add search box above glossary table
- Use `df[df['Término'].str.contains(search_term, case=False)]` for filtering
- Build `GlossaryManager` class to handle term-to-section mapping
- Store usage examples in glossary dataframe (add column)

**Files to Modify:**
- `streamlit_app.py`: Upgrade glossary tab with search interactivity
- Create `glossary_manager.py` helper module
- Enhance glossary dataframe with examples + section links

---

### **TASK 6: Export & Reporting Features** (1 week)
**Goal:** Allow users to save analysis results and create custom reports.

**What to Add:**
1. **Export Functionality**
   - Add "⬇️ Exportar" button on each major section
   - Export options:
     - CSV (for further analysis in Excel)
     - PDF report (with charts, filters applied, date stamp)
     - Summary email (send filtered report to stakeholders)
   
2. **Saved Filters & Views**
   - "Guardar Vista" button → Save current filter state (institution, years, category, procedure type)
   - Display list of saved views in sidebar
   - Allow users to quickly switch between saved analysis scenarios
   
3. **Audit Report Template**
   - Pre-built report structure for auditors/investigators
   - Include: KPI summary, anomalies list, concentration analysis, legal context, glossary
   - Add timestamps and filter metadata
   - Generate as PDF with official-looking branding

**Implementation Details:**
- Use Streamlit's download button: `st.download_button()`
- For PDF: Integrate `reportlab` or `weasyprint` library
- For email: Use `smtplib` (require SMTP configuration)
- Store saved views in `streamlit_app/saved_views.json` or cloud storage (optional)
- Create `report_generator.py` helper module

**Files to Modify:**
- `streamlit_app.py`: Add export buttons across sections
- Create `report_generator.py` helper module
- Update `requirements.txt` with new dependencies (reportlab, weasyprint if needed)
- Consider `streamlit_app/saved_views.json` for state persistence

---

## 📊 PHASE 2 IMPLEMENTATION TIMELINE

| Week | Task | Deliverable | Status |
|------|------|-------------|--------|
| 1 | Regulatory Benchmarks | New "⚖️ Marco Legal" tab with LGCP context, peer comparison | Not Started |
| 2-2.5 | Drill-Through | Interactive procedure details, modal/expander views | Not Started |
| 3 | Guidance Panel | Sidebar "❓ Guía de Lectura", searchable glossary upgrade, interpretation tips | Not Started |
| 3.5-4 | Timeline & SLA | "⏱️ Duración de Procesos" tab, control charts, backlog reports | Not Started |
| 4 | Polish & Export | Export features, saved views, audit report template, final testing | Not Started |

---

## ✅ PHASE 2 SUCCESS CRITERIA

- [ ] All new tabs render without errors
- [ ] Regulatory context is accurate per LGCP 8764
- [ ] Drill-through loads procedure details in <2 seconds
- [ ] SLA metrics correctly calculate cycle times
- [ ] Glossary search is responsive (<500ms)
- [ ] Export PDF includes all filtered data
- [ ] Live dashboard deployment successful
- [ ] User acceptance testing passes with no critical issues

---

## 🔧 TECHNICAL PREREQUISITES

- [ ] Verify timestamp columns in SICOP parquet files (need adjudicación date, contrato date, orden fecha)
- [ ] Review Costa Rican LGCP thresholds for current year (2026)
- [ ] Decide on peer benchmarking data source (CGR reports, other municipalities, estimated)
- [ ] Confirm Streamlit version supports modal/expander features needed for drill-through
- [ ] Plan database/storage for saved views (JSON file, PostgreSQL, or cloud option)
- [ ] Test PDF generation library compatibility with Streamlit Cloud deployment

---

## 📝 NOTES FOR IMPLEMENTATION

1. **Legal Compliance:** All regulatory content in Phase 2 Task 1 must be verified against current LGCP amendments (last amendment: 2023)
2. **Performance:** Monitor dashboard load times as we add more tabs/calculations; consider data caching
3. **Localization:** All new text must follow Spanish procurement terminology standards
4. **Accessibility:** Ensure all new charts/tables meet WCAG 2.1 AA standards for color contrast and keyboard navigation
5. **Feedback Loop:** Consider adding user feedback form at bottom of dashboard to gather interpretation insights

---

## 🚀 NEXT STEPS (If Approved)

1. **Finalize Scope:** Review this plan with stakeholders; adjust priorities as needed
2. **Create Sprint Plan:** Break tasks into 1-2 week sprints with daily stand-ups
3. **Data Validation:** Confirm timestamp accuracy in SICOP parquet files
4. **Begin Task 1:** Start regulatory benchmark research (LGCP thresholds, peer data sources)
5. **Deploy & Monitor:** Each task deploys to live dashboard; monitor for issues

---

**Questions for User Before Proceeding:**
1. Which task should we prioritize first? (Suggested: Task 1 → Task 4 → others)
2. What is the source for peer benchmarking data (Task 1)? Do you have historical SICOP aggregations?
3. Should export features (Task 6) include email integration, or just CSV/PDF?
4. Any specific audit report template format you'd like to follow (CGR format, etc.)?
