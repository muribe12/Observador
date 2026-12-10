# CGR-SICOP Institution Mapping: Quick Reference

**Status:** ✅ All three municipalities matched and verified

---

## THE THREE MUNICIPALITIES

| Name | CGR Name | SICOP Cédula | Sigla | Status |
|------|----------|--------------|-------|--------|
| San José | Municipalidad de San José | 3014042058 | MSJ | ✅ Active |
| Montes de Oca | Municipalidad de Montes de Oca | 3014042053 | MMA | ✅ Active |
| Goicoechea | Municipalidad de Goicoechea | 3014042051 | GOI | ✅ Active |

---

## QUICK JOINS

### CGR Budget → SICOP Procurement

```sql
-- Budget executed vs. Procurement contracts awarded
SELECT 
    di.institution_name,
    fb.fiscal_year,
    fb.presupuestado_vigente,
    fb.ejecutado,
    ROUND((fb.ejecutado / fb.presupuestado_vigente * 100), 2) AS ejecucion_pct,
    COUNT(DISTINCT fp.numero_adjudicacion) AS total_contratos,
    SUM(fp.monto_contratado) AS monto_contratado_total

FROM dim_institution di
LEFT JOIN fact_budget fb ON di.institution_key = fb.institution_key
LEFT JOIN fact_procurement fp ON di.cedula_juridica = fp.cedula_institucion
    AND YEAR(fp.fecha_adjudicacion) = fb.fiscal_year

WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
    AND fb.fiscal_year >= 2022

GROUP BY di.institution_name, fb.fiscal_year
ORDER BY di.institution_name, fb.fiscal_year DESC;
```

### Find Procurement by Municipality

```sql
SELECT 
    di.institution_name,
    COUNT(DISTINCT fp.numero_adjudicacion) AS contratos,
    SUM(fp.monto_contratado) AS monto_total,
    MIN(fp.fecha_adjudicacion) AS primer_contrato,
    MAX(fp.fecha_adjudicacion) AS ultimo_contrato

FROM dim_institution di
JOIN fact_procurement fp ON di.cedula_juridica = fp.cedula_institucion

WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')

GROUP BY di.institution_name;
```

### Find Budget by Municipality

```sql
SELECT 
    di.institution_name,
    fb.fiscal_year,
    fb.presupuestado_vigente,
    fb.ejecutado,
    ROUND((fb.ejecutado / fb.presupuestado_vigente * 100), 2) AS pct_ejecutado

FROM dim_institution di
LEFT JOIN fact_budget fb ON di.institution_key = fb.institution_key

WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
    AND fb.fiscal_year IS NOT NULL

ORDER BY di.institution_name, fb.fiscal_year DESC;
```

---

## KEY IDENTIFIERS

### When querying CGR budget data:
```sql
WHERE cgr_institution_name IN (
    'Municipalidad de San José',
    'Municipalidad de Montes de Oca',
    'Municipalidad de Goicoechea'
)
```

### When querying SICOP procurement data:
```sql
WHERE cedula_institucion IN (
    '3014042058',  -- San José
    '3014042053',  -- Montes de Oca
    '3014042051'   -- Goicoechea
)
```

### When using institution master table:
```sql
WHERE institution_key IN (
    SELECT institution_key FROM dim_institution 
    WHERE cedula_juridica IN ('3014042058', '3014042053', '3014042051')
)
```

---

## DATABASE STRUCTURE

```
dim_institution
├─ institution_key (1, 2, 3)
├─ cedula_juridica ← PRIMARY KEY for joining
├─ institution_name
├─ acronym (MSJ, MMA, GOI)

crosswalk_cgr
├─ institution_key → dim_institution
├─ cgr_institution_name ("Municipalidad de San José", etc.)

crosswalk_sicop
├─ institution_key → dim_institution
├─ cedula_institucion ("3014042058", etc.)
├─ sigla ("MSJ", "MMA", "GOI")

fact_budget
├─ institution_key → dim_institution
├─ fiscal_year (2006-2024)
├─ presupuestado_vigente, ejecutado, etc.

fact_procurement
├─ institution_key → dim_institution
├─ cedula_institucion → SICOP link
├─ fecha_adjudicacion, monto_contratado, etc.
```

---

## TRANSFORMATION PIPELINE

```
CGR-SIPP Extract (Manual CSV)
    ↓
    Load via sipp_extractor.py or manual_extraction_guide
    ↓
    Map: "Municipalidad de San José" → institution_key=1
    ↓
fact_budget table (linked via institution_key)

SICOP Instituciones Compradoras
    ↓
    Existing load_catalogs.py (use cedula column)
    ↓
    Map: cedula_institucion='3014042058' → institution_key=1
    ↓
fact_procurement table (linked via institution_key)

    Budget  ←→ Procurement Analysis via institution_key ✅
```

---

## COMMON QUERIES

### Budget Execution Rate (2024)
```sql
SELECT di.institution_name, 
       ROUND(fb.ejecutado / fb.presupuestado_vigente * 100, 2) pct
FROM dim_institution di
JOIN fact_budget fb ON di.institution_key = fb.institution_key
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
  AND fb.fiscal_year = 2024;
```

### Top Suppliers by Municipality
```sql
SELECT di.institution_name, 
       fp.proveedor_nombre,
       COUNT(*) contratos,
       SUM(fp.monto_contratado) monto
FROM dim_institution di
JOIN fact_procurement fp ON di.cedula_juridica = fp.cedula_institucion
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
GROUP BY di.institution_name, fp.proveedor_nombre
ORDER BY di.institution_name, monto DESC;
```

### Procurement Spending by Category
```sql
SELECT di.institution_name,
       fp.unspsc_title categoria,
       SUM(fp.monto_contratado) monto,
       COUNT(*) contratos
FROM dim_institution di
JOIN fact_procurement fp ON di.cedula_juridica = fp.cedula_institucion
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
GROUP BY di.institution_name, fp.unspsc_title
ORDER BY di.institution_name, monto DESC;
```

### Budget vs Procurement Reconciliation
```sql
SELECT di.institution_name,
       fb.fiscal_year,
       fb.ejecutado presupuesto_ejecutado,
       SUM(fp.monto_contratado) contratado_sicop,
       ROUND((SUM(fp.monto_contratado) / fb.ejecutado * 100), 2) pct_coverage
FROM dim_institution di
LEFT JOIN fact_budget fb ON di.institution_key = fb.institution_key
LEFT JOIN fact_procurement fp ON di.cedula_juridica = fp.cedula_institucion
                              AND YEAR(fp.fecha_adjudicacion) = fb.fiscal_year
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
  AND fb.fiscal_year >= 2022
GROUP BY di.institution_name, fb.fiscal_year
ORDER BY di.institution_name, fb.fiscal_year DESC;
```

---

## COMMON ISSUES & FIXES

| Problem | Solution |
|---------|----------|
| "No results" when joining CGR to SICOP | Use `cedula_institucion` not `institution_name` as join key |
| Missing budget records | Ensure CGR-SIPP data extracted via MANUAL_EXTRACTION_GUIDE.md |
| Missing procurement records | Verify SICOP load_catalogs.py ran successfully |
| Names don't match exactly | Remove extra spaces; check accents (á, é, ó); use TRIM() and NORMALIZE() |
| Duplicate records | Check for multiple unidades_de_compra; may need aggregation |

---

## VERIFICATION CHECKLIST

- [ ] dim_institution table created with 3 rows
- [ ] All cédulas correct: 3014042058, 3014042053, 3014042051
- [ ] fact_budget loaded with CGR data (2006-2024)
- [ ] fact_procurement loaded with SICOP data (recent years)
- [ ] Join queries return expected results
- [ ] No NULL values in critical fields (cedula_institucion, institution_key)
- [ ] Budget aggregates match CGR totals
- [ ] Procurement aggregates match SICOP totals

---

## FILES TO REFERENCE

| Document | Purpose |
|----------|---------|
| CGR_SICOP_INSTITUTION_MAPPING.md | Complete technical analysis (Tasks 1-9) |
| IMPLEMENTATION_GUIDE.md | SQL DDL + Python code (ready to run) |
| MAPPING_EXECUTIVE_SUMMARY.md | High-level overview for stakeholders |
| MANUAL_EXTRACTION_GUIDE.md | How to extract CGR-SIPP data manually |
| CGR_POC_FINAL_REPORT.md | CGR-SIPP technical specification |
| sipp_extractor.py | Python automation for CGR extraction |

---

**Last Updated:** September 2026  
**Research Status:** ✅ COMPLETE  
**Implementation Status:** Ready to begin Phase 1
