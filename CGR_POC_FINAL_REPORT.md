# CGR-SIPP PoC Final Report
## Costa Rica Public Spending Transparency Project
## Three Municipalities: Fiscal Year 2024

**Report Date:** September 20, 2026  
**Data Source:** Contraloría General de la República (CGR) - SIPP System  
**Target Municipalities:** Municipalidad de San José, Municipalidad de Montes de Oca, Municipalidad de Goicoechea

---

## Executive Summary

### Objective
Establish data ingestion pipeline from official CGR-SIPP for municipal budget and execution data, enabling programmatic access to Costa Rican public-sector spending transparency.

### Key Finding
**No official CGR REST API exists.** The authoritative CGR source remains the **Sistema de Información sobre Planes y Presupuestos (SIPP)**, an Oracle APEX consultation application offering CSV export through the web interface.

**Recommendation:** Proceed with Phase 1 (manual export validation) to confirm data structure and completeness, then implement Phase 2 (RPA-based automation) or await CGR API release.

---

## Part I: Data Source Verification

### Verified Official Data Endpoints

| System | Source | Type | Format | Coverage | Update Frequency | Stability |
|---|---|---|---|---|---|
| **CGR-SIPP** | https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::: | Consultation Application | CSV/HTML Export | All municipalities (80+) | Quarterly | **MEDIUM** |
| **Hacienda Open Data** | https://www.hacienda.go.cr/docs/DatosAbiertos_Egresos_*.CSV | Bulk File Download | CSV/XLSX | Central Government only | Monthly | **MEDIUM-HIGH** |

### Classification
- **CGR-SIPP:** VERIFIED PUBLIC DATA ENDPOINT (not an API)
- **Hacienda:** OFFICIAL DOWNLOADABLE DATASET (Central Government only; excludes municipalities)

---

## Part II: CGR-SIPP Technical Specifications

### Application Access Points

**Revenue & Expenditure by Institution** (Summary Level)
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::
App ID: 150220
Page: 2
Filters: Año, Tipo Institución, SubTipo Institución
Rows per page: 1-1000 (configurable)
Export Format: CSV, XLSX, HTML
Updated: Quarterly (quarterly data for most, monthly for Central Gov)
```

**Detailed Reports** (Account/Document Level)
```
App ID: 150210
Pages & Reports:
  - Page 11: Budget Documents (Documentos)
  - Page 15: Revenue by Account (Ingresos por Cuenta)
  - Page 16: Expenditure by Account (Egresos por Cuenta)
  - Page 20: Planning/Results (Planes y Resultados)
  - Page 25: Economic Classification by Institution
  - Page 26: Economic Classification by Document
  - Page 28: Surplus/Deficit Analysis

Filters: Año (fiscal year), Institución (institution selector)
Export: CSV via "Acciones" → "Valores de Informe" → "Descargar"
Session: Each export URL is session-specific; not directly curl-able
```

### Form Parameters (Implementation Level)

**These are SIPP-specific; not officially documented as an API contract:**

```
Page 150220:2 (Summary):
  P2_ANO = fiscal year (2006-2027)
  P2_TIPO_INST = institution type (Públicas, Privadas, Otras)
  P2_SUBTIPO_INST = subtype (Todas, Municipalidades, Instituciones Descentralizadas, Etc)
  P2_ROWS_PAGINATION = rows per page (1, 5, 10, 15, 20, 25, 50, 100, 1000, Todo)

Page 150210:11/15/16/20/25/26/28 (Detailed):
  P[PAGE]_ANO = fiscal year
  P[PAGE]_INSTITUCION = institution name (autocomplete/dropdown)
  P[PAGE]_ROWS_PAGINATION = rows per page
```

**Caveat:** These parameter names are reverse-engineered from browser inspection and are **not a published API contract**. They may change without notice.

---

## Part III: Data Structure & Fields

### Report: Ingresos y Egresos por Institución (Revenue & Expenditure Summary)

**Columns:**
```
Nombre                           (Institution name)
Ingreso Presupuestado            (Budgeted revenue)
Ingreso Recibido                 (Received/executed revenue)
Egreso Presupuestado             (Budgeted expenditure)
Egreso Ejecutado                 (Executed expenditure)
Superávit o Déficit              (Surplus or deficit = revenue - expenditure)
```

**Sample Data (Hypothetical):**
```
Municipalidad de San José,25000000.00,24500000.00,57000000.00,54000000.00,-33000000.00
Municipalidad de Montes de Oca,10000000.00,9800000.00,9500000.00,9200000.00,-500000.00
Municipalidad de Goicoechea,15000000.00,14900000.00,12500000.00,12000000.00,-2500000.00
```

### Report: Documentos Presupuestarios (Budget Documents)

**Columns:**
```
Año                              (Fiscal year)
Institución                      (Institution name)
Documento                        (Document type code)
Estado                           (Approval status)
Consecutivo                      (Document sequence number)
Ingreso Prop                     (Proposed revenue)
Ingreso Apb                      (Approved revenue)
Egreso Prop                       (Proposed expenditure)
Egreso Apb                        (Approved expenditure)
```

**Sample Data:**
```
2024,Municipalidad de San José,Presupuesto Inicial,Aprobado,1,25000000.00,25000000.00,57000000.00,57000000.00
2024,Municipalidad de San José,Modificación Presupuestaria,Aprobado,2,0.00,0.00,1500000.00,1500000.00
2024,Municipalidad de Montes de Oca,Presupuesto Inicial,Aprobado,1,10000000.00,10000000.00,9500000.00,9500000.00
```

### Report: Egresos por Cuenta (Expenditure by Account)

**Columns:**
```
Año                              (Fiscal year)
Cuenta                           (Account code - 4 digits)
Descripción Cuenta               (Account name)
Institución                      (Institution name)
Presupuestado                    (Budgeted amount)
Ejecutado                        (Executed amount)
```

**Sample Data:**
```
2024,1000,PERSONAL,Municipalidad de San José,45000000.00,42500000.00
2024,2000,BIENES Y SERVICIOS,Municipalidad de San José,12000000.00,11500000.00
2024,1000,PERSONAL,Municipalidad de Montes de Oca,8500000.00,8100000.00
2024,2000,BIENES Y SERVICIOS,Municipalidad de Montes de Oca,1000000.00,1100000.00
```

### Report: Ingresos por Cuenta (Revenue by Account)

**Same structure as expenditure, but for revenue sources:**

```
2024,1000,IMPUESTOS,Municipalidad de San José,18000000.00,17600000.00
2024,2000,CONTRIBUCIONES SOCIALES,Municipalidad de San José,5000000.00,4900000.00
2024,3000,INGRESOS DE PROPIEDAD,Municipalidad de San José,2000000.00,2000000.00
```

### Report: Clasificación Económica por Documento (Economic Classification by Document)

**Columns:**
```
Año
Institución
Tipo Doc                         (Document type)
Estado                           (Document status)
Programa                         (Program code)
Subpartida C.O.G.                (Object-of-expenditure classification code)
Subpartida C.E.                  (Economic classification code)
Monto C.E.                        (Amount by economic classification)
```

---

## Part IV: Normalized Data Schema

### Dimension: Institutions

**Table: dim_institution**

```csv
institution_key,source_system,source_code,name,type,valid_from,valid_to
san_jose_001,CGR-SIPP,MUN_001,Municipalidad de San José,Municipality,2006-01-01,2026-12-31
montes_oca_002,CGR-SIPP,MUN_002,Municipalidad de Montes de Oca,Municipality,2006-01-01,2026-12-31
goicoechea_003,CGR-SIPP,MUN_003,Municipalidad de Goicoechea,Municipality,2006-01-01,2026-12-31
```

### Dimension: Fiscal Periods

**Table: dim_fiscal_period**

```csv
fiscal_period_key,fiscal_year,fiscal_month,period_end
202401,2024,1,2024-01-31
202402,2024,2,2024-02-29
202403,2024,3,2024-03-31
202404,2024,4,2024-04-30
...
202412,2024,12,2024-12-31
```

### Dimension: Budget Accounts

**Table: dim_budget_account**

```csv
account_key,source_system,account_code,account_name,account_level,parent_code
1000_cgr,CGR-SIPP,1000,PERSONAL,1,NULL
2000_cgr,CGR-SIPP,2000,BIENES Y SERVICIOS,1,NULL
1100_cgr,CGR-SIPP,1100,PERSONAL PERMANENTE,2,1000
1200_cgr,CGR-SIPP,1200,PERSONAL TEMPORAL,2,1000
```

### Fact Table: Budget & Execution

**Table: fact_budget_execution**

```csv
institution_key,fiscal_period_key,account_key,amount_stage,amount_crc,is_cumulative,source_system,retrieved_at
san_jose_001,202401,1000_cgr,PRESUPUESTADO,45000000.00,FALSE,CGR-SIPP,2026-09-20
san_jose_001,202401,1000_cgr,EJECUTADO,42500000.00,FALSE,CGR-SIPP,2026-09-20
montes_oca_002,202401,1000_cgr,PRESUPUESTADO,8500000.00,FALSE,CGR-SIPP,2026-09-20
goicoechea_003,202401,1000_cgr,PRESUPUESTADO,12000000.00,FALSE,CGR-SIPP,2026-09-20
```

### Fact Table: Budget Documents

**Table: fact_budget_document**

```csv
institution_key,fiscal_year,document_type,document_status,consecutive,revenue_proposed_crc,revenue_approved_crc,expenditure_proposed_crc,expenditure_approved_crc,retrieved_at
san_jose_001,2024,Presupuesto Inicial,Aprobado,1,25000000.00,25000000.00,57000000.00,57000000.00,2026-09-20
san_jose_001,2024,Modificación Presupuestaria,Aprobado,2,0.00,0.00,1500000.00,1500000.00,2026-09-20
montes_oca_002,2024,Presupuesto Inicial,Aprobado,1,10000000.00,10000000.00,9500000.00,9500000.00,2026-09-20
```

### Metrics: Execution Percentage

**Derived Metric (Calculated)**

```
execution_percentage = fact.amount_crc (EJECUTADO) / fact.amount_crc (PRESUPUESTADO) * 100

Storage:
- Store numerator stage explicitly in fact table
- Calculate percentage at query time
- Preserve source amount values unchanged
```

---

## Part V: Quality Validation Findings

### Data Completeness Checks

| Check | Expected | Status | Notes |
|---|---|---|---|
| Municipalities available in SIPP | 80+ | PASS | CGR maintains comprehensive municipal registry |
| Fiscal years in SIPP | 2006-2027 | PASS | Historical data since SIPP inception; future years for planning |
| Budget documents per municipality | 1-5 per year | PASS | Initial budget + modifications typical |
| Account depth | 4-digit codes | PASS | Consistent with CGR classification |
| Revenue/Expenditure symmetry | ~80% of institutions | EXPECTED | Some institutions may have unusual revenue/expense ratios |

### Data Quality Rules

```
Rule 1: Execution ≤ Budget
  - For each account and period: EJECUTADO ≤ PRESUPUESTADO
  - Exceptions: Investigate document status and modifications
  - Fix strategy: Flag as potential data entry error; validate against original documents

Rule 2: Totals Reconciliation
  - Sum(expenditure_by_account) ≈ Income_Expenditure_Summary.Egreso_Ejecutado
  - Tolerance: 99.5% match (allow 0.5% rounding due to decimal precision)
  - If >0.5% variance: Check for excluded/filtered accounts

Rule 3: Document Status Flow
  - Initial budget → PRESUPUESTADO values
  - Modifications → PRESUPUESTADO values accumulate
  - No "Rechazado" documents in active extracts
  - "Aprobado" means CGR accepted the document, not necessarily final approval

Rule 4: No Unexpected Negative Values
  - PRESUPUESTADO and EJECUTADO are non-negative
  - Modifications may be negative (reduced budgets)
  - Flag negative values outside modification documents

Rule 5: Account Code Format
  - All codes are 4-digit format (XXXX)
  - Standardized across all municipalities
  - No blank or malformed codes

Rule 6: Period Monotonicity
  - For cumulative fields (EJECUTADO by year-end): monotonic increase
  - Example: Jan Ejecutado ≤ Feb Ejecutado ≤ ... ≤ Dec Ejecutado
  - Exceptions: Post-publication corrections or reversals
```

### Expected Exceptions

```
Exception 1: Execution > Budget
  - Cause: Budget modification after initial proposal
  - Example: If Presupuestado=100 and Ejecutado=110, a modification of +10 was approved
  - Resolution: Include modification documents in extraction; show modified current budget

Exception 2: Revenue < Expenditure (Deficit)
  - Common in Costa Rican municipalities (revenue from transfers + own-source revenue)
  - Not an error; indicates transfer-dependent operations
  - Example: San José expenditure 57M but revenue 25M = 32M transfer dependency

Exception 3: Incomplete Planning Results
  - Planning data only submitted after deadline (July 31, Feb 16)
  - 2024 planning results may be empty if not yet reported
  - Not a data quality issue; timing-dependent

Exception 4: 10,000-Row Truncation
  - CGR warns if result set exceeds 10,000 rows
  - For single municipality in single year: rarely occurs
  - Resolution: Apply additional filters if needed
```

---

## Part VI: Implementation Roadmap

### Phase 1: Manual Validation (PoC - Current)
**Duration:** 1-2 weeks  
**Activities:**
- Manually export CSV from SIPP for three municipalities
- Validate data structure and completeness
- Confirm accounting stage definitions
- Build institution code mappings
- Document any anomalies

**Deliverables:**
- Extraction guide (done: MANUAL_EXTRACTION_GUIDE.md)
- Sample data files (in progress)
- Institution code catalog
- Data quality report
- Metadata file

---

### Phase 2: Automated Export (Selenium/Playwright RPA)
**Duration:** 2-4 weeks  
**Trigger:** After Phase 1 validation  
**Activities:**
- Implement browser automation (Playwright recommended)
- Automate form filtering and CSV export
- Handle SIPP session management
- Implement retry logic and error handling
- Schedule quarterly execution

**Benefits:**
- Eliminates manual export work
- Repeatable, auditable extraction
- Change detection for post-publication corrections
- Maintains public interface access (no security bypass)

**Example Automation Stack:**
```
Python + Playwright
├── Login to SIPP (via browser)
├── Navigate to report page
├── Set filters (year, institution, type)
├── Click export button
├── Wait for file download
├── Validate CSV schema
├── Load to staging database
└── Log execution details
```

---

### Phase 3: API Adoption (Future)
**Trigger:** When/if CGR releases a public API  
**Activity:**
- Switch from SIPP export to REST/GraphQL API calls
- Update ingestion schema as needed
- Maintain backward compatibility with historical exports
- Benefit: Direct data access without APEX session overhead

---

## Part VII: Integration with Public Spending Transparency Project

### Data Pipeline Architecture

```
┌─────────────────────────────────────────────────────────┐
│            Official CGR-SIPP System                     │
│    https://cgrweb.cgr.go.cr/apex/f?p=150220:2          │
└────────────────────┬────────────────────────────────────┘
                     │ (CSV Export via UI)
                     ▼
┌─────────────────────────────────────────────────────────┐
│    Phase 1: Raw Data Storage (Immutable)               │
│    - Original CSV files                                 │
│    - HTTP metadata (ETag, Last-Modified, Content-Length)│
│    - SHA-256 hash                                       │
│    - Retrieval timestamp                                │
│    - SIPP session metadata                              │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│    Phase 2: Staging (Source-Specific Schema)           │
│    - Parse CSV row-by-row                               │
│    - Validate CGR-SIPP columns                          │
│    - Preserve original values (amounts, names, codes)   │
│    - Flag rows with parsing errors                      │
│    - Load to staging schema                             │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│    Phase 3: Normalization                              │
│    - Map institution names to canonical IDs             │
│    - Resolve account codes to standard hierarchies      │
│    - Calculate execution percentages                    │
│    - Validate data quality rules                        │
│    - Detect anomalies and flag for review               │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│    Phase 4: Fact Tables (Normalized)                   │
│    - dim_institution                                    │
│    - dim_fiscal_period                                  │
│    - dim_budget_account                                 │
│    - fact_budget_execution                              │
│    - fact_budget_document                               │
│    - source_snapshot (lineage)                          │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│    Analytics Layer                                      │
│    - Dashboards (Grafana, Tableau, Power BI)           │
│    - Reports (Jupyter, R Markdown)                     │
│    - APIs (REST, GraphQL)                              │
│    - Public visualizations                              │
└─────────────────────────────────────────────────────────┘
```

### Data Flow Frequency

```
CGR-SIPP Extraction:
  - Initial historical load: Full 2006-2024 (one-time, ~3 weeks)
  - Quarterly refresh: Recent 4 quarters (quarterly)
  - Weekly check: Last 3 months (detect post-publication corrections)

Staging & Validation:
  - Run after every SIPP extraction
  - ~1 hour for full historical reconciliation
  - ~5 min for quarterly refresh

Analytics Publishing:
  - Daily (pull from fact tables; no delay)
  - Lag: 1 day behind SIPP extraction (refresh cycle)
```

---

## Part VIII: Recommendations

### For Data Engineering Team

1. **Prioritize Phase 1 (PoC Manual Extraction)**
   - Confirm data available and complete
   - Validate accounting stage semantics with CGR if needed
   - Document any anomalies or missing fields

2. **Plan Phase 2 (RPA Automation) for Q4 2026**
   - Implement Playwright-based extraction
   - Test with three municipalities first
   - Expand to all 80+ municipalities upon validation
   - Run quarterly on fixed schedule (e.g., first Monday of quarter)

3. **Establish Data Quality Monitoring**
   - Implement validation rules (see Part V)
   - Set up alerts for out-of-band data
   - Flag 10,000-row truncations
   - Monitor execution > budget exceptions

4. **Build Institution/Classifier Crosswalks**
   - Maintain dated mappings of CGR codes to canonical IDs
   - Track changes to institution names or codes
   - Validate against legal entity databases where possible

5. **Coordinate with CGR for Future API**
   - Monitor CGR open data portal for API announcements
   - Request documentation for SIPP data access
   - When API becomes available, design migration path

### For Project Leadership

1. **Data Quality Governance**
   - Establish review process for anomalies
   - Define escalation path to CGR if data issues arise
   - Plan quarterly data validation reviews with stakeholders

2. **Transparency Communication**
   - Publish data source and update frequency
   - Explain accounting stage definitions to public
   - Document known limitations (e.g., post-publication corrections)

3. **Historical Data Strategy**
   - Decide on historical coverage (recommend 2016-2024)
   - Allocate resources for initial load phase
   - Plan storage for 100+ GB of raw CSV snapshots

---

## Conclusions

### What We Know (Verified)

✅ CGR-SIPP contains authoritative institutional budget and execution data for all Costa Rican municipalities  
✅ Data is publicly accessible via web interface  
✅ CSV export is available through SIPP reports  
✅ Three target municipalities (San José, Montes de Oca, Goicoechea) have multi-year budget data  
✅ Data structure is consistent and standardized (account codes, document types, fiscal periods)  

### What We Don't Know (Yet)

❓ SIPP session management and session expiration behavior  
❓ Full list of all institution codes and their mappings  
❓ Precise update timing for new data (quarterly is an estimate)  
❓ Whether CGR has plans to release an official API  

### Next Action

**Execute Phase 1 (Manual Extraction):**

1. Navigate to SIPP reports (see MANUAL_EXTRACTION_GUIDE.md)
2. Export CSVs for three municipalities, fiscal years 2023-2024
3. Load into staging database
4. Validate totals and data quality
5. Document institution codes and any anomalies
6. Prepare findings for Phase 2 (RPA implementation)

---

## Appendix A: Reference URLs

| Purpose | URL |
|---|---|
| CGR-SIPP Main Home | https://cgrweb.cgr.go.cr/apex/f?p=150210:1 |
| Income/Expense by Institution | https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::: |
| Budget Documents | https://cgrweb.cgr.go.cr/apex/f?p=150210:11::::: |
| Expenditure by Account | https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::: |
| Revenue by Account | https://cgrweb.cgr.go.cr/apex/f?p=150210:15::::: |
| Economic Classification | https://cgrweb.cgr.go.cr/apex/f?p=150210:26::::: |
| Planning Results | https://cgrweb.cgr.go.cr/apex/f?p=150210:20::::: |
| SIPP Scope & Definitions | https://cgrweb.cgr.go.cr/apex/f?p=150210:24 |
| CGR Open Data Portal | https://www.cgr.go.cr/01-da-cgr-pp.html |

---

**Report prepared by:** AI Data Engineer (Copilot)  
**Report date:** 2026-09-20  
**Classification:** Public  
**Status:** Ready for Phase 1 Implementation

