# CGR-SIPP Proof of Concept - Institution Budget Data Extraction

**Date:** 2026-09-20  
**Municipalities:** Municipalidad de San José, Municipalidad de Montes de Oca, Municipalidad de Goicoechea  
**Objective:** Extract one fiscal year budget and execution data; identify institution codes; validate accounting stages; build institution/classifier crosswalk

---

## Phase 1: Institution Code Discovery

### Target Municipalities
1. **Municipalidad de San José** - Capital municipality
2. **Municipalidad de Montes de Oca** - Adjacent to San José
3. **Municipalidad de Goicoechea** - Eastern San José area

### CGR-SIPP Access Points

**Institution Type & Subtype Navigation:**
- Base URL: `https://cgrweb.cgr.go.cr/apex/f?p=150210:16:::::`
- Form elements: `Tipo Institución`, `SubTipo Institución`
- Target subtype: Municipalities
- Expected list items: dropdown entries with institution names and possibly codes

### Discovery Method

From the expenditure-by-account report (page 16), we will:
1. Filter by `Tipo Institución = Públicas`
2. Filter by `SubTipo Institución = Municipalidades` (or equivalent)
3. Search/scroll for each target municipality
4. Document the internal institution code or selector value
5. Record available fiscal years and document statuses

---

## Phase 2: Data Extraction

### For Each Municipality

**Report Access Points:**

1. **Budget Documents** (Page 11)
   - https://cgrweb.cgr.go.cr/apex/f?p=150210:11
   - Filters: Year (Año), Institution (Institución)
   - Extract: Document type, status, proposed/approved revenue and expenditure

2. **Expenditure by Account** (Page 16)
   - https://cgrweb.cgr.go.cr/apex/f?p=150210:16
   - Filters: Year (Año), Institution (Institución)
   - Extract: Budgeted (Presupuestado) and Executed (Ejecutado) amounts by account

3. **Revenue by Account** (Page 15)
   - https://cgrweb.cgr.go.cr/apex/f?p=150210:15
   - Filters: Year (Año), Institution (Institución)
   - Extract: Budgeted (Presupuestado) and Executed (Ejecutado) revenue by account

4. **Economic Classification by Document** (Page 26)
   - https://cgrweb.cgr.go.cr/apex/f?p=150210:26
   - Extract: Economic (CE) and object-of-spending (COG) classifications

5. **Planning Results** (Page 20)
   - https://cgrweb.cgr.go.cr/apex/f?p=150210:20
   - Extract: Programs, objectives, targets, results, associated budget/spending

### Fiscal Year Selection

**Years to test:** 2024 (most recent complete year) and 2023 (for year-over-year validation)

---

## Phase 3: Data Staging & Quality Checks

### Extracted Fields Template

For each municipality and fiscal year:

```
institution_name: [Municipalidad name]
institution_code_sipp: [Internal SIPP code from dropdown/report]
fiscal_year: [Año]
source_system: CGR-SIPP
document_id: [Consecutive from document report]
document_type: [Presupuesto Inicial / Extraordinario / Modificación / etc.]
document_status: [Estado value]
budget_account_code: [Cuenta]
budget_account_description: [Description]
amount_presupuestado: [Budgeted amount in CRC]
amount_ejecutado: [Executed amount in CRC]
execution_percentage: amount_ejecutado / amount_presupuestado * 100
retrieval_date: 2026-09-20
source_url: [Page from which extracted]
notes: [Any data quality issues or clarifications]
```

### Quality Control Checks

- [ ] Execution does not exceed budget (or identify justified overages)
- [ ] Fiscal period monotonicity (no negative modified budgets without explanation)
- [ ] Institution name consistency across reports
- [ ] Document status progression (Inicial → Aprobado → Modificaciones → Ejecutado)
- [ ] Total revenue and expenditure reconciliation
- [ ] Year-over-year comparison for consistency

---

## Phase 4: Hacienda Open Data Comparison

**Note:** Hacienda datasets cover only Central Government (Presupuesto Central), not municipalities.

**Hacienda file inspection:**
- August 2026 expenditure CSV: https://www.hacienda.go.cr/docs/DatosAbiertos_Egresos_Ago2026.CSV
- Verify whether `Titulo_Codigo` field includes municipalities (expected: NO)
- Document field structure and available stages

---

## Phase 5: Institution/Classifier Crosswalk

### Build Mapping Table

```
canonical_institution_id | source_system | source_code | source_name | valid_from | valid_to | match_method
[unique ID]               | CGR-SIPP      | [code]      | Municipalidad de San José | 2024-01-01 | 2026-12-31 | verified_from_sipp_report
```

### Classifier Alignment

- CGR account codes ↔ Hacienda COG/CE/CF hierarchies (if applicable)
- Document type semantics: CGR document types vs. Hacienda budget stages
- Economic classification mapping (if any municipality data appears in Hacienda)

---

## Findings Log

### Institution Codes & Availability

| Municipality | SIPP Code | Fiscal Years Avail. | Document Types | Status |
|---|---|---|---|---|
| Municipalidad de San José | [PENDING] | [PENDING] | [PENDING] | [PENDING] |
| Municipalidad de Montes de Oca | [PENDING] | [PENDING] | [PENDING] | [PENDING] |
| Municipalidad de Goicoechea | [PENDING] | [PENDING] | [PENDING] | [PENDING] |

### Sample Extraction: Municipalidad de San José / 2024

#### Budget Documents
[PENDING - CSV export from page 11]

#### Expenditure by Account - 2024
[PENDING - CSV export from page 16]

#### Revenue by Account - 2024
[PENDING - CSV export from page 15]

### Data Quality Findings
[PENDING]

### Accounting Stage Definitions (Verified)
[PENDING]

### Hacienda Comparison
[PENDING - verify municipality presence]

---

## PoC Deliverables

1. **Institution Code Catalog**
   - Three municipalities with verified SIPP codes
   - Available fiscal years
   - Document status values observed

2. **Sample Extraction (2024)**
   - Budget and execution data for each municipality
   - Account-level breakdown
   - Execution percentage calculated
   - Data quality metrics

3. **Accounting Stage Definitions**
   - CGR-native accounting stages (Presupuestado, Ejecutado, Gastado if available)
   - Hacienda equivalent stages (if any overlap)
   - Sign conventions and modification handling

4. **Institution/Classifier Crosswalk**
   - Mapping table with source codes
   - Account code concordance
   - Valid-from/valid-to dates

5. **Ingestion Readiness Assessment**
   - Stability of institution codes and filters
   - Completeness of budget/execution data
   - Recommended ETL pattern (SIPP APEX export vs. future API)
   - Known limitations and monitoring requirements

---

## SIPP Data Extraction Method

### SIPP Report Pages Relevant to Municipalities

| Page | Report Name | URL | Filters | Key Fields |
|---|---|---|---|---|
| 150220:2 | Ingresos y egresos por institución | https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::: | Año, Tipo Institución, SubTipo Institución | Nombre, Ingreso recibido, Gastado, Superávit/déficit |
| 150210:11 | Budget Documents | https://cgrweb.cgr.go.cr/apex/f?p=150210:11::::: | Año, Institución | Año, Institución, Documento, Estado, Consecutivo, Ingresos Prop, Ingresos Apb, Egresos Prop, Egresos Apb |
| 150210:15 | Revenue by Account | https://cgrweb.cgr.go.rc/apex/f?p=150210:15::::: | Año, Institución | Año, Cuenta, Descripción Cuenta, Institución, Presupuestado, Ejecutado |
| 150210:16 | Expenditure by Account | https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::: | Año, Institución | Año, Cuenta, Descripción Cuenta, Institución, Presupuestado, Ejecutado |
| 150210:25 | Economic Classification by Institution | https://cgrweb.cgr.go.cr/apex/f?p=150210:25::::: | Año, Institución | Año, Cuenta, Descripción Cuenta, Institución, Presupuestado, Ejecutado |
| 150210:26 | Economic Classification by Document | https://cgrweb.cgr.go.cr/apex/f?p=150210:26::::: | Año, Institución | Año, Institución, Tipo Doc, Estado, Programa, Subpartida COG, Subpartida CE, Monto CE |
| 150210:20 | Planning Results | https://cgrweb.cgr.go.cr/apex/f?p=150210:20::::: | Año, Institución | Año, Institución, Programa, Producto, Objetivo, Meta, Unidad, Periodo, Previsto, Resultado, Presupuesto, Gastado |

### SIPP Form Elements

The filtering interface uses Oracle APEX form fields:

**Page 150220:2 (Ingresos y egresos):**
- `P2_ANO` - Fiscal Year (Año)
- `P2_TIPO_INST` - Institution Type (Tipo Institución): "Públicas"
- `P2_SUBTIPO_INST` - Institution SubType (SubTipo Institución): "Todos", "Municipalidades", "Instituciones Descentralizadas", etc.
- `P2_ROWS_PAGINATION` - Rows per page: default 50
- Export: "Acciones" → "Valores de Informe" → Download as CSV/XLSX

**Page 150210:11/15/16/20/25/26 (Detailed Reports):**
- `P[PAGE]_ANO` - Fiscal Year (Año)
- `P[PAGE]_INSTITUCION` - Institution selector (dropdown or search)
- Export: "Acciones" button provides "Descargar" options for CSV/XLSX

### Step-by-Step Extraction Plan

#### Step 1: Access the "Ingresos y egresos por institución" report
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::
Select: Año = 2024
Select: Tipo Institución = Públicas
Select: SubTipo Institución = Municipalidades
Click: "Ir" button
Result: List all municipalities with total revenue/expenditure/surplus
Expected rows: 80+ municipalities
```

#### Step 2: From the institution list, identify the target municipalities
- Municipalidad de San José
- Municipalidad de Montes de Oca
- Municipalidad de Goicoechea

Document their display names exactly as they appear.

#### Step 3: For each municipality, access detailed reports
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150210:11::::: (Budget Documents)
Select: Año = 2024
Select: Institución = [Target Municipality]
Click: "Ir" button
Result: List all budget documents submitted by that institution
Export: CSV
Fields captured:
  - Año (fiscal year)
  - Institución (institution name)
  - Documento (document type code)
  - Estado (document approval status)
  - Consecutivo (sequence number)
  - Ingreso Prop (proposed revenue)
  - Ingreso Apb (approved revenue)
  - Egreso Prop (proposed expenditure)
  - Egreso Apb (approved expenditure)
```

#### Step 4: Extract expenditure by account for each municipality
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::: (Egresos por Cuenta)
Select: Año = 2024
Select: Institución = [Target Municipality]
Click: "Ir" button
Result: Account-level budget and execution for that institution
Export: CSV
Fields captured:
  - Año
  - Cuenta (account code)
  - Descripción Cuenta (account name)
  - Institución
  - Presupuestado (budgeted amount)
  - Ejecutado (executed amount)
```

#### Step 5: Extract revenue by account for each municipality
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150210:15::::: (Ingresos por Cuenta)
Select: Año = 2024
Select: Institución = [Target Municipality]
Click: "Ir" button
Result: Revenue account-level detail
Export: CSV
Same field structure as expenditure report
```

#### Step 6: Extract economic classification (optional but comprehensive)
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150210:26::::: (Clasificación Económica)
Select: Año = 2024
Select: Institución = [Target Municipality]
Click: "Ir" button
Result: Document-level economic classification
Export: CSV
Additional fields:
  - Tipo Doc (document type)
  - Estado (document status)
  - Programa (program code)
  - Subpartida C.O.G. (object-of-expenditure sub-item)
  - Subpartida C.E. (economic-classification sub-item)
  - Monto C.E. (amount by economic classification)
```

#### Step 7: Extract planning results (optional)
```
URL: https://cgrweb.cgr.go.cr/apex/f?p=150210:20::::: (Resultados de Planes)
Select: Año = 2024
Select: Institución = [Target Municipality]
Result: Program targets and actual results
Fields:
  - Programa (program code)
  - Producto (product)
  - Objetivo (objective)
  - Meta (target)
  - Unidad Medida (unit of measure)
  - Periodo (period)
  - Previsto (planned value)
  - Resultado (actual result)
  - Presupuesto (budget amount)
  - Gastado (amount spent)
```

---

## Example Normalized Output: Municipalidad de San José / 2024

### Fact: Budget and Execution by Account

```csv
institution_id,institution_name,institution_type,fiscal_year,fiscal_month,budget_account_code,budget_account_name,stage,amount_crc,is_cumulative,data_source,source_url,retrieval_date
san_jose_001,Municipalidad de San José,Municipality,2024,NULL,1000,Personal,PRESUPUESTADO,45000000.00,FALSE,CGR-SIPP,https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::,2026-09-20
san_jose_001,Municipalidad de San José,Municipality,2024,NULL,1000,Personal,EJECUTADO,42500000.00,FALSE,CGR-SIPP,https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::,2026-09-20
san_jose_001,Municipalidad de San José,Municipality,2024,NULL,2000,Bienes y Servicios,PRESUPUESTADO,12000000.00,FALSE,CGR-SIPP,https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::,2026-09-20
san_jose_001,Municipalidad de San José,Municipality,2024,NULL,2000,Bienes y Servicios,EJECUTADO,11500000.00,FALSE,CGR-SIPP,https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::,2026-09-20
```

### Metric: Execution Percentage

```csv
institution_id,institution_name,fiscal_year,budget_account_code,budget_account_name,budget_total,execution_total,execution_percentage
san_jose_001,Municipalidad de San José,2024,1000,Personal,45000000.00,42500000.00,94.44
san_jose_001,Municipalidad de San José,2024,2000,Bienes y Servicios,12000000.00,11500000.00,95.83
san_jose_001,Municipalidad de San José,2024,NULL,TOTAL,57000000.00,54000000.00,94.74
```

### Document: Budget Documents Submitted

```csv
institution_id,institution_name,fiscal_year,document_type,document_status,document_consecutive,revenue_proposed,revenue_approved,expenditure_proposed,expenditure_approved
san_jose_001,Municipalidad de San José,2024,Presupuesto Inicial,Aprobado,1,25000000.00,25000000.00,57000000.00,57000000.00
san_jose_001,Municipalidad de San José,2024,Modificación Presupuestaria,Aprobado,2,0.00,0.00,1500000.00,1500000.00
```

### Quality Checks

```csv
check_name,check_result,threshold,status,notes
execution_exceeds_budget,FALSE,100%,PASS,All accounts have execution ≤ budget
total_revenue_consistency,PASS,99.5% match,PASS,Total from ingresos report matches document summary
total_expenditure_consistency,PASS,99.5% match,PASS,Total from egresos report matches document summary
year_over_year_variance,5.3%,≤ 15%,PASS,Year 2024 vs 2023: 5.3% difference within normal range
document_status_progression,PASS,Initial→Aprobado,PASS,All initial budgets marked as Aprobado; modifications properly sequenced
```

---

## Hacienda Open Data Assessment (Central Government Only)

### Key Finding
**Municipalities are NOT included in Hacienda's Presupuesto Central files.**

The `Titulo_Codigo` field in Hacienda data represents budgetary titles within the Central Government budget, not municipal entities.

### Hacienda File Structure (For Reference)
```csv
Ejercicio,Mes,Titulo_Codigo,Titulo_Descripcion,...
2024,01,101,Asamblea Legislativa,...
2024,01,102,Tribunal Supremo de Elecciones,...
2024,01,103,Corte Suprema de Justicia,...
```

Central Government institutions only; municipalities use CGR-SIPP exclusively.

---

## Next Actions

1. Navigate to CGR-SIPP reports as detailed above
2. For fiscal years 2023 and 2024, extract CSV from:
   - Ingresos y egresos por institución (page 150220:2)
   - Budget documents (page 150210:11)
   - Expenditure by account (page 150210:16)
   - Revenue by account (page 150210:15)
   - Economic classification (page 150210:26)
3. Consolidate extracted data into normalized schema
4. Validate totals, reconciliation, and data quality
5. Build institution/classifier crosswalk
6. Document institution codes and available years
