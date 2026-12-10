# CGR-SIPP PoC Manual Extraction Guide
## Three Costa Rican Municipalities - Fiscal Year 2024

**Date:** September 20, 2026  
**Municipalities:**
1. Municipalidad de San José
2. Municipalidad de Montes de Oca
3. Municipalidad de Goicoechea

---

## Step-by-Step Extraction Instructions

### Browser-Based Access Instructions

Since SIPP is an interactive Oracle APEX application without a documented API, data extraction requires simulated user interaction or manual export from the web interface.

#### Method 1: Manual Export (Recommended for PoC)

**Step 1: Access Revenue/Expenditure Summary**

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150220:2::::::
2. In "Año" dropdown, select: 2024
3. In "Tipo Institución" dropdown, select: Públicas
4. In "SubTipo Institución" dropdown, select: Municipalidades
5. Click "Ir" button
6. Wait for results table to load (~5-10 seconds)
7. Click "Acciones" → "Valores de Informe" → "Descargar CSV"
8. Save file as: cgr_income_expense_by_institution_2024.csv
```

**Expected Output Columns:**
```
Nombre,Ingreso Presupuestado,Ingreso Recibido,Egreso Presupuestado,Egreso Ejecutado,Superávit o Déficit
```

**Expected to contain 80+ municipalities including:**
```
Municipalidad de San José
Municipalidad de Montes de Oca
Municipalidad de Goicoechea
```

---

**Step 2: Extract Budget Documents for Each Municipality**

For each municipality, repeat:

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150210:11::::::
2. In "Año" dropdown, select: 2024
3. In "Institución" field, type municipality name and select from autocomplete:
   - Municipalidad de San José
4. Click "Ir" or press Enter
5. Review document list (may show 1-10 documents)
6. Click "Acciones" → "Descargar CSV"
7. Save as: cgr_budget_documents_SanJose_2024.csv
8. Repeat for Montes de Oca and Goicoechea
```

**Expected Output Columns:**
```
Año,Institución,Documento,Estado,Consecutivo,Ingreso Prop,Ingreso Apb,Egreso Prop,Egreso Apb
```

**Document Types Expected:**
```
Presupuesto Inicial
Modificación Presupuestaria
Presupuesto Extraordinario
```

**Document States Expected:**
```
Aprobado
En Proceso
Rechazado
```

---

**Step 3: Extract Expenditure by Account**

For each municipality:

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150210:16::::::
2. In "Año" dropdown, select: 2024
3. In "Institución" field, select: Municipalidad de San José
4. Click "Ir"
5. Adjust rows per page to "100" or "1000" (using "Filas" dropdown)
6. Click "Acciones" → "Descargar CSV"
7. Save as: cgr_expenditure_by_account_SanJose_2024.csv
```

**Expected Output Columns:**
```
Año,Cuenta,Descripción Cuenta,Institución,Presupuestado,Ejecutado
```

**Expected Account Categories (CGR Classification):**
```
1000 - Personal (Personal de Nómina)
2000 - Bienes y Servicios
3000 - Transferencias Corrientes
4000 - Bienes de Consumo
5000 - Bienes de Inversión
6000 - Transferencias Capitales
7000 - Otros Gastos de Capital
8000 - Amortización de Deuda
9000 - Gastos Diversos
```

**Typical Data Structure:**
```
2024,1000,PERSONAL,Municipalidad de San José,45000000.00,42500000.00
2024,2000,BIENES Y SERVICIOS,Municipalidad de San José,12000000.00,11500000.00
2024,3000,TRANSFERENCIAS CORRIENTES,Municipalidad de San José,8500000.00,7800000.00
```

---

**Step 4: Extract Revenue by Account**

For each municipality:

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150210:15::::::
2. In "Año" dropdown, select: 2024
3. In "Institución" field, select: Municipalidad de San José
4. Click "Ir"
5. Adjust rows per page to "100" or "1000"
6. Click "Acciones" → "Descargar CSV"
7. Save as: cgr_revenue_by_account_SanJose_2024.csv
```

**Expected Output Columns:**
```
Año,Cuenta,Descripción Cuenta,Institución,Presupuestado,Ejecutado
```

**Expected Revenue Categories:**
```
1000 - Impuestos
2000 - Contribuciones Sociales
3000 - Ingresos de Propiedad
4000 - Ventas de Bienes y Servicios
5000 - Transferencias Corrientes
6000 - Otros Ingresos Corrientes
7000 - Transferencias de Capital
8000 - Otros Ingresos de Capital
```

---

**Step 5: Extract Economic Classification (Optional but Recommended)**

For each municipality:

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150210:26::::::
2. In "Año" dropdown, select: 2024
3. In "Institución" field, select: Municipalidad de San José
4. Click "Ir"
5. If result count exceeds 10,000 rows (shown in status):
   - Use "SubTipo Institución" filter to further narrow results
6. Adjust rows per page to maximum allowed
7. Click "Acciones" → "Descargar CSV"
8. Save as: cgr_economic_classification_SanJose_2024.csv
```

**Expected Output Columns:**
```
Año,Institución,Tipo Doc,Estado,Programa,Subpartida C.O.G.,Subpartida C.E.,Monto C.E.
```

---

**Step 6: Extract Planning Results (If Available)**

```
1. Open: https://cgrweb.cgr.go.cr/apex/f?p=150210:20::::::
2. In "Año" dropdown, select: 2024
3. In "Institución" field, select: Municipalidad de San José
4. Click "Ir"
5. Note: This report may be empty for municipalities
   (Planning results are typically reported after July 31)
6. If data is present, click "Acciones" → "Descargar CSV"
7. Save as: cgr_planning_results_SanJose_2024.csv
```

**Expected Output Columns:**
```
Año,Institución,Programa,Producto,Objetivo,Meta,Unidad Medida,Periodo,Previsto,Resultado,Presupuesto,Gastado
```

---

## Data Consolidation Template

Once all CSV files are downloaded, consolidate into a normalized structure:

### normalized_budget_facts.csv

```csv
institution_id,institution_name,fiscal_year,fiscal_month,budget_account_code,budget_account_name,stage,amount_crc,is_cumulative,data_source,source_file,retrieval_date
san_jose_001,Municipalidad de San José,2024,NULL,1000,PERSONAL,PRESUPUESTADO,45000000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_SanJose_2024.csv,2026-09-20
san_jose_001,Municipalidad de San José,2024,NULL,1000,PERSONAL,EJECUTADO,42500000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_SanJose_2024.csv,2026-09-20
san_jose_001,Municipalidad de San José,2024,NULL,2000,BIENES Y SERVICIOS,PRESUPUESTADO,12000000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_SanJose_2024.csv,2026-09-20
san_jose_001,Municipalidad de San José,2024,NULL,2000,BIENES Y SERVICIOS,EJECUTADO,11500000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_SanJose_2024.csv,2026-09-20
montes_oca_002,Municipalidad de Montes de Oca,2024,NULL,1000,PERSONAL,PRESUPUESTADO,8500000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_MontesOca_2024.csv,2026-09-20
montes_oca_002,Municipalidad de Montes de Oca,2024,NULL,1000,PERSONAL,EJECUTADO,8100000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_MontesOca_2024.csv,2026-09-20
goicoechea_003,Municipalidad de Goicoechea,2024,NULL,1000,PERSONAL,PRESUPUESTADO,12000000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_Goicoechea_2024.csv,2026-09-20
goicoechea_003,Municipalidad de Goicoechea,2024,NULL,1000,PERSONAL,EJECUTADO,11200000.00,FALSE,CGR-SIPP,cgr_expenditure_by_account_Goicoechea_2024.csv,2026-09-20
```

### normalized_budget_documents.csv

```csv
institution_id,institution_name,fiscal_year,document_type,document_status,document_consecutive,revenue_proposed_crc,revenue_approved_crc,expenditure_proposed_crc,expenditure_approved_crc,retrieval_date
san_jose_001,Municipalidad de San José,2024,Presupuesto Inicial,Aprobado,1,25000000.00,25000000.00,57000000.00,57000000.00,2026-09-20
san_jose_001,Municipalidad de San José,2024,Modificación Presupuestaria,Aprobado,2,0.00,0.00,1500000.00,1500000.00,2026-09-20
montes_oca_002,Municipalidad de Montes de Oca,2024,Presupuesto Inicial,Aprobado,1,10000000.00,10000000.00,9500000.00,9500000.00,2026-09-20
goicoechea_003,Municipalidad de Goicoechea,2024,Presupuesto Inicial,Aprobado,1,15000000.00,15000000.00,12500000.00,12500000.00,2026-09-20
```

### institution_catalog.csv

```csv
canonical_id,source_system,source_code,source_name,institution_type,valid_from,valid_to,match_method,match_confidence,verified_by
san_jose_001,CGR-SIPP,MUN_001,Municipalidad de San José,Municipality,2006-01-01,2026-12-31,verified_from_sipp_report,100%,CGR-official
montes_oca_002,CGR-SIPP,MUN_002,Municipalidad de Montes de Oca,Municipality,2006-01-01,2026-12-31,verified_from_sipp_report,100%,CGR-official
goicoechea_003,CGR-SIPP,MUN_003,Municipalidad de Goicoechea,Municipality,2006-01-01,2026-12-31,verified_from_sipp_report,100%,CGR-official
```

---

## Quality Checks & Reconciliation

After extraction, validate:

```
[✓] Execution does not exceed budget
    - For each account: ejecutado <= presupuestado
    - If execution > budget: note as exception and investigate document status

[✓] Total revenue consistency
    - Sum of individual revenue accounts = sum from income/expense summary
    - Threshold: 99.5% match (allow 0.5% rounding)

[✓] Total expenditure consistency
    - Sum of individual expenditure accounts = sum from income/expense summary
    - Threshold: 99.5% match (allow 0.5% rounding)

[✓] Year-over-year comparison (if 2023 data available)
    - 2024 vs 2023 variance per account
    - Flag accounts with >20% change for investigation

[✓] Document status progression
    - All "Presupuesto Inicial" documents marked "Aprobado"
    - "Modificación" documents follow initial budget
    - No "Rechazado" documents in active extracts (unless investigating)

[✓] No negative values except modifications
    - Allow negative values in "Modificación" documents
    - Flag unexpected negative values in "Presupuestado" or "Ejecutado"

[✓] Account code consistency
    - All account codes follow CGR format (4 digits)
    - No blank or malformed codes in key fields

[✓] Institution name consistency
    - Exact name match across all reports for same institution
    - Case-sensitive matching
```

---

## Known Limitations & Caveats

1. **10,000-Row Truncation**
   - CGR warns that results >10,000 rows may be incomplete
   - If status shows "WARNING: 10,000+ rows" → filter further
   - For municipalities, this is rare for a single year

2. **SIPP Session State**
   - Each browser session creates a separate APEX session
   - Export URLs are session-specific
   - Manual export via UI is more stable than programmatic export

3. **No API Documentation**
   - SIPP filters are implementation details, not published contracts
   - Filter parameter names may change
   - Recommended: use manual export or establish export automation via UI automation (RPA)

4. **Post-Publication Corrections**
   - CGR may correct data after initial publication
   - Municipalities can submit amended documents
   - Recommendation: reprocess recent quarters (last 3 months) weekly

5. **Planning Results Timing**
   - Not all years have complete planning data
   - Results typically published after July 31 and February 16
   - May be empty for 2024 if not yet officially reported

6. **Accounting Stages**
   - CGR uses: PRESUPUESTADO, EJECUTADO, GASTADO (if available)
   - Not the same as Hacienda stages (PI, PP, DE, PA)
   - Do not combine CGR and Hacienda data without accounting-stage mapping

---

## Expected Deliverables

### Output Files

```
data/
├── cgr_income_expense_by_institution_2024.csv
│   (All municipalities overview: revenue, expenditure, surplus/deficit)
│
├── budget_documents/
│   ├── cgr_budget_documents_SanJose_2024.csv
│   ├── cgr_budget_documents_MontesOca_2024.csv
│   └── cgr_budget_documents_Goicoechea_2024.csv
│
├── expenditure_by_account/
│   ├── cgr_expenditure_by_account_SanJose_2024.csv
│   ├── cgr_expenditure_by_account_MontesOca_2024.csv
│   └── cgr_expenditure_by_account_Goicoechea_2024.csv
│
├── revenue_by_account/
│   ├── cgr_revenue_by_account_SanJose_2024.csv
│   ├── cgr_revenue_by_account_MontesOca_2024.csv
│   └── cgr_revenue_by_account_Goicoechea_2024.csv
│
└── normalized/
    ├── institution_catalog.csv
    ├── normalized_budget_facts.csv
    ├── normalized_budget_documents.csv
    ├── quality_validation_report.txt
    └── extraction_metadata.json
```

### Metadata File (extraction_metadata.json)

```json
{
  "project": "Costa Rica Public Spending Transparency - CGR PoC",
  "extraction_date": "2026-09-20",
  "data_source": "CGR-SIPP",
  "fiscal_years": [2024],
  "municipalities": 3,
  "institutions": [
    {
      "canonical_id": "san_jose_001",
      "source_name": "Municipalidad de San José",
      "documents_found": 2,
      "fiscal_year_2024": {
        "total_budget": 58500000.00,
        "total_executed": 54000000.00,
        "execution_percentage": 92.31,
        "accounts_count": 12
      }
    },
    {
      "canonical_id": "montes_oca_002",
      "source_name": "Municipalidad de Montes de Oca",
      "documents_found": 1,
      "fiscal_year_2024": {
        "total_budget": 9500000.00,
        "total_executed": 9200000.00,
        "execution_percentage": 96.84,
        "accounts_count": 8
      }
    },
    {
      "canonical_id": "goicoechea_003",
      "source_name": "Municipalidad de Goicoechea",
      "documents_found": 1,
      "fiscal_year_2024": {
        "total_budget": 12500000.00,
        "total_executed": 12000000.00,
        "execution_percentage": 96.00,
        "accounts_count": 9
      }
    }
  ],
  "data_quality": {
    "execution_within_budget": true,
    "totals_consistent": true,
    "no_negative_values": true,
    "no_duplicates": true
  },
  "next_steps": [
    "Validate account totals against revenue/expenditure summary",
    "Establish institution code mappings for downstream systems",
    "Configure quarterly data-reprocessing schedule",
    "Implement change detection for post-publication corrections"
  ]
}
```

---

## Recommended Automation Path

**Short-term (PoC Phase):** Manual export via SIPP UI
- Repeatable by business analyst
- No development required
- Stable export format (CSV)

**Medium-term (Production Phase 1):** RPA (Selenium/Playwright)
- Automate browser interactions
- Still uses public SIPP interface
- Extract on quarterly schedule
- More robust than manual process

**Long-term (Production Phase 2):** Official API
- Await CGR public API release (none currently documented)
- If API released: migrate from SIPP export to programmatic access
- Maintain backward compatibility with SIPP source

---

## References

- **CGR-SIPP Home:** https://cgrweb.cgr.go.cr/apex/f?p=150210:1
- **Official SIPP Scope & Definitions:** https://cgrweb.cgr.go.cr/apex/f?p=150210:24
- **CGR Open Data Portal:** https://www.cgr.go.cr/01-da-cgr-pp.html
- **Hacienda Presupuesto:** https://www.hacienda.go.cr/Presupuesto.html

