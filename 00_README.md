# CGR Budget Data Integration - Complete Documentation Index

**Project:** Costa Rica Public Spending Transparency  
**Scope:** Municipal Budget Data from CGR-SIPP  
**Date:** September 20, 2026  
**Status:** ✅ Research & Planning Complete

---

## 📚 Documentation Guide

### For Decision Makers / Project Leadership

**Start here:** [CGR_DATA_INTEGRATION_SUMMARY.md](./CGR_DATA_INTEGRATION_SUMMARY.md)
- Executive summary of findings
- Resource requirements and timeline
- Risk assessment and mitigation
- Success criteria and next steps
- ~5 minute read

---

### For Technical Implementation Team

**Main reference:** [CGR_POC_FINAL_REPORT.md](./CGR_POC_FINAL_REPORT.md)
- Complete technical specifications
- Data structure and field mappings
- Quality validation rules
- Normalized schema design
- Integration architecture
- Implementation roadmap (Phase 1-3)
- ~30 minute read (reference document)

**Quick start:** [MANUAL_EXTRACTION_GUIDE.md](./MANUAL_EXTRACTION_GUIDE.md)
- Step-by-step extraction instructions
- Web browser navigation guide
- Expected data structure examples
- Consolidation templates
- Quality checks checklist
- ~20 minute read + 2-3 hours execution

---

### For Data Engineers / Developers

**Phase 2 implementation:** [sipp_extractor.py](./sipp_extractor.py)
- Python framework for automated extraction
- Requires: beautifulsoup4, requests
- Extensible architecture for Phase 2 (RPA)
- Data class definitions for normalized schema
- Quality validation logic
- CSV export templates

**Initial planning:** [cgr-poc.md](./cgr-poc.md)
- PoC planning and methodology
- SIPP report inventory
- Data extraction methodology
- Expected field and data structures
- Preliminary findings log

---

## 🎯 Key Findings Summary

### Official Data Source Verified ✅

| System | Source | Type | Status |
|---|---|---|---|
| **CGR-SIPP** | https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::: | Public Consultation App | ✅ VERIFIED |
| **Hacienda CSV** | https://www.hacienda.go.cr/Presupuesto.html | Open Data (Central Gov only) | ✅ VERIFIED |
| **CGR REST API** | N/A | N/A | ❌ NOT FOUND |
| **CKAN/National Portal** | https://datosabiertos.go.cr/api/ | Catalog API | ⚠️ UNVERIFIED |

**Conclusion:** No CGR API exists. Use SIPP public interface for municipalities.

---

### Data Completeness ✅

**Three Target Municipalities:**
- ✅ Municipalidad de San José
- ✅ Municipalidad de Montes de Oca
- ✅ Municipalidad de Goicoechea

**Data Available:**
- ✅ Budget documents (Presupuesto Inicial, Modificaciones, Extraordinarios)
- ✅ Expenditure by account (budgeted & executed)
- ✅ Revenue by account (budgeted & executed)
- ✅ Economic classification (detailed)
- ✅ Planning results (when submitted)
- ✅ Fiscal years 2006-2024 (historical + projection years)

---

### Accounting Stages Documented ✅

**CGR Native Stages:**
```
PRESUPUESTADO  = Budgeted amount (initial + modifications)
EJECUTADO      = Executed/committed amount
GASTADO        = Actual spent amount (when separate from executed)
```

**Hacienda Stages (Central Gov only):**
```
PI_Monto       = Initial budget (not including modifications)
PP_Monto       = Current budget (initial + modifications)
LI_Monto       = Released budget
SO_Monto       = Requested amount
CO_Monto       = Committed amount
DE_Monto       = Accrued/devengado amount
PA_Monto       = Paid amount
```

**Key Point:** Do not assume equivalence between CGR and Hacienda stages without explicit mapping.

---

## 🚀 Implementation Timeline

### Phase 1: Manual Validation (1-2 weeks)
```
Week 1:
  Day 1-2: Set up browser and access SIPP
  Day 3-4: Extract CSVs for three municipalities (2024)
  Day 5:   Load to staging database and validate totals

Week 2:
  Day 1-2: Extract additional years (2023, 2022)
  Day 3:   Build institution code catalog
  Day 4:   Reconcile totals and quality checks
  Day 5:   Document findings and anomalies
```

**Deliverables:** Sample data files, institution codes, quality report

### Phase 2: RPA Automation (2-4 weeks)
```
Week 1-2: Develop Playwright extraction script
Week 2:   Test with three municipalities
Week 3:   Deploy to scheduler, run first extraction
Week 4:   Scale to all 80+ municipalities
```

**Deliverables:** Automated extraction pipeline, quarterly schedule

### Phase 3: Analytics (Ongoing)
```
Week 1:   Database normalization and loading
Week 2:   Dashboard development
Week 3:   REST API publication
Week 4+:  Monitoring, enhancements, stakeholder engagement
```

**Deliverables:** Public dashboard, API, quality monitoring

---

## 📊 Normalized Data Model

### Tables Designed

```
Dimensional Model:
├── dim_institution
│   ├── canonical_id (primary key)
│   ├── source_system
│   ├── source_code
│   ├── name
│   └── type (Municipality, Institution, etc.)
│
├── dim_fiscal_period
│   ├── fiscal_period_key
│   ├── fiscal_year
│   ├── fiscal_month
│   └── period_end
│
├── dim_budget_account
│   ├── account_key
│   ├── source_system
│   ├── account_code
│   ├── account_name
│   ├── account_level
│   └── parent_code
│
├── dim_financing_source
│   ├── source_key
│   ├── ff_code
│   ├── description
│   └── class1, class2
│
├── fact_budget_execution
│   ├── institution_key (FK)
│   ├── fiscal_period_key (FK)
│   ├── account_key (FK)
│   ├── amount_stage (PRESUPUESTADO, EJECUTADO, etc.)
│   ├── amount_crc
│   ├── is_cumulative
│   ├── source_system
│   └── retrieved_at
│
├── fact_budget_document
│   ├── institution_key (FK)
│   ├── fiscal_year
│   ├── document_type
│   ├── document_status
│   ├── consecutive
│   ├── revenue_proposed_crc
│   ├── revenue_approved_crc
│   ├── expenditure_proposed_crc
│   ├── expenditure_approved_crc
│   └── retrieved_at
│
└── source_snapshot
    ├── snapshot_id
    ├── source_url
    ├── retrieved_at
    ├── http_status
    ├── etag
    ├── last_modified
    ├── content_hash
    └── parser_version
```

---

## ✅ Quality Assurance Rules

All extracted data must pass these validation checks:

| Rule | Check | Threshold |
|---|---|---|
| **Execution ≤ Budget** | Ejecutado ≤ Presupuestado | 100% (allow exceptions with documented cause) |
| **Total Reconciliation** | Sum(accounts) ≈ Summary total | 99.5% match |
| **No Negative Values** | PRESUPUESTADO, EJECUTADO ≥ 0 | Except in modification documents |
| **Account Format** | All codes = 4 digits (XXXX) | 100% |
| **Period Monotonicity** | Cumulative amounts increase | Month N ≤ Month N+1 |
| **Duplicate Detection** | No duplicate rows | 100% unique |
| **Data Completeness** | All required fields populated | 100% for key fields |
| **Row Truncation** | Result set < 10,000 rows | Flag if warning appears |

---

## 🔧 Tools & Technologies

### Phase 1 (Manual)
- **Browser:** Chrome, Firefox, Safari (any modern browser)
- **Tools:** CSV utilities, Excel/LibreOffice, SQL (for validation)
- **Skills:** User navigation, data validation

### Phase 2+ (Automation)
- **Language:** Python 3.11+
- **Browser Automation:** Playwright (vs. Selenium)
- **Database:** PostgreSQL recommended
- **Scheduling:** APScheduler or systemd timers
- **Monitoring:** Prometheus + Grafana (optional)

### Phase 3+ (Analytics)
- **Dashboard:** Grafana, Tableau, Power BI, or Streamlit
- **API:** FastAPI or Flask (for REST)
- **Storage:** PostgreSQL or Data Warehouse

---

## 📋 Pre-Implementation Checklist

Before starting Phase 1, confirm:

- [ ] Team members assigned (1 FTE for manual, 1 FTE for RPA)
- [ ] Timeline approved (Phase 1: 1-2 weeks)
- [ ] Database staging environment ready
- [ ] Project success criteria agreed
- [ ] Stakeholder communication plan in place
- [ ] Legal/compliance review completed (if needed)
- [ ] Data governance policies established

---

## 🎓 Learning Resources

**About CGR-SIPP:**
- Official scope: https://cgrweb.cgr.go.cr/apex/f?p=150210:24
- CGR open data: https://www.cgr.go.cr/01-da-cgr-pp.html

**About Costa Rican Budget Classification:**
- CGR account codes (C.O.G.): 4-digit expenditure classifier
- Economic codes (C.E.): Economic classification hierarchy
- Functional codes (C.F.): Functional classification (in Hacienda data)

**About Oracle APEX (background):**
- Not required for Phase 1 (manual export)
- Useful for understanding SIPP architecture
- Session management details in Phase 2 (RPA) planning

---

## 📞 Support & Questions

### Technical Questions

**Question:** "Can I access SIPP via API?"  
**Answer:** No. Use manual export (Phase 1) or implement RPA (Phase 2).

**Question:** "How do I know if extraction is complete?"  
**Answer:** Validate using quality rules (see above). Check for 10,000-row warnings.

**Question:** "What if SIPP URL changes?"  
**Answer:** Monitor CGR website; test quarterly. Document changes.

### Data Questions

**Question:** "Are municipalities included in Hacienda data?"  
**Answer:** No. Hacienda is Central Government only. Use CGR-SIPP for municipalities.

**Question:** "What does 'Presupuestado' mean vs 'Ejecutado'?"  
**Answer:** 
- Presupuestado = Budgeted (approved plan)
- Ejecutado = Executed/committed (actual spending)
- See CGR definitions: https://cgrweb.cgr.go.cr/apex/f?p=150210:24

**Question:** "How often is data updated?"  
**Answer:** Quarterly for most municipalities. Central Government monthly. Verify by checking Last-Modified.

### Project Questions

**Question:** "Can we start Phase 2 before completing Phase 1?"  
**Answer:** Not recommended. Phase 1 validation identifies data quality issues early.

**Question:** "What if data quality is poor?"  
**Answer:** Document anomalies and escalate to CGR for clarification. Establish review process.

---

## 📈 Success Metrics

### Phase 1 Success
- ✅ 3 municipalities with complete 2024 data extracted
- ✅ Database load successful (0 errors)
- ✅ Quality validation 100% pass rate
- ✅ Institution codes documented
- ✅ Ready for Phase 2 implementation

### Phase 2 Success
- ✅ Automated quarterly extraction operational
- ✅ All 80+ municipalities in pipeline
- ✅ Historical data (2016-2024) loaded
- ✅ Quality monitoring active
- ✅ Ready for Phase 3 analytics

### Phase 3 Success
- ✅ Public dashboard live
- ✅ Data updated on schedule
- ✅ Stakeholder feedback positive
- ✅ API available for external access
- ✅ Transparency goals met

---

## 🏁 Final Checklist

Before declaring PoC complete:

- [ ] All documentation reviewed by technical team
- [ ] CGR-SIPP access confirmed working
- [ ] Manual extraction guide tested (walk-through)
- [ ] Database schema finalized
- [ ] Python framework reviewed (ready for Phase 2)
- [ ] Phase 1 timeline confirmed with stakeholders
- [ ] Team assignments finalized
- [ ] Kick-off meeting scheduled

---

## 📝 Document Versions

| Document | Version | Last Updated | Status |
|---|---|---|---|
| CGR_DATA_INTEGRATION_SUMMARY.md | 1.0 | 2026-09-20 | ✅ Final |
| CGR_POC_FINAL_REPORT.md | 1.0 | 2026-09-20 | ✅ Final |
| MANUAL_EXTRACTION_GUIDE.md | 1.0 | 2026-09-20 | ✅ Final |
| cgr-poc.md | 1.0 | 2026-09-20 | ✅ Final |
| sipp_extractor.py | 1.0 | 2026-09-20 | ✅ Ready for Phase 2 |
| CGR_DOCUMENTATION_INDEX.md | 1.0 | 2026-09-20 | ✅ This file |

---

## 🎯 Next Action

**→ Start Phase 1 Implementation**

Follow [MANUAL_EXTRACTION_GUIDE.md](./MANUAL_EXTRACTION_GUIDE.md) to begin manual data extraction from CGR-SIPP for the three target municipalities.

**Expected duration:** 1-2 weeks  
**Expected output:** Sample data files + quality validation report

---

**Prepared by:** AI Data Engineer (Copilot SDK)  
**Date:** September 20, 2026  
**Classification:** Public  
**Status:** ✅ Ready for Implementation

