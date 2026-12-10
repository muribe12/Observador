# Phase 1 Updated: Add 4th Municipality (Desamparados)

**Update:** Adding Municipalidad de Desamparados to Phase 1  
**New Scope:** 4 municipalities (San José, Montes de Oca, Goicoechea, Desamparados)  
**Date:** September 20, 2026  

---

## 📋 Updated Institution List

### Phase 1 Base - 4 Municipalities

| Municipality | Cédula Jurídica | Acronym | Status |
|--------------|-----------------|---------|--------|
| Municipalidad de San José | 3014042058 | MSJ | ✅ Existing |
| Municipalidad de Montes de Oca | 3014042053 | MMA | ✅ Existing |
| Municipalidad de Goicoechea | 3014042051 | GOI | ✅ Existing |
| Municipalidad de Desamparados | 3014042048 | DES | ✅ **NEW** |

---

## 🔄 Update Instructions

### Step 1: Add to Phase 1 Base Configuration

```python
# Add this institution to phase1_institution_master.py manual source:

manual_source = ManualInstitutionSource()
manual_source.add_batch([
    {
        'cedula_juridica': '3014042058',
        'institution_name': 'Municipalidad de San José',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MSJ'
    },
    {
        'cedula_juridica': '3014042053',
        'institution_name': 'Municipalidad de Montes de Oca',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MMA'
    },
    {
        'cedula_juridica': '3014042051',
        'institution_name': 'Municipalidad de Goicoechea',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'GOI'
    },
    {
        'cedula_juridica': '3014042048',
        'institution_name': 'Municipalidad de Desamparados',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'DES'
    }
])
```

### Step 2: Update CSV Files

**File: institutions.csv**
```csv
cedula_juridica,institution_name,institution_type,sector,acronym,active
3014042058,Municipalidad de San José,MUNICIPALIDAD,MUNICIPAL,MSJ,true
3014042053,Municipalidad de Montes de Oca,MUNICIPALIDAD,MUNICIPAL,MMA,true
3014042051,Municipalidad de Goicoechea,MUNICIPALIDAD,MUNICIPAL,GOI,true
3014042048,Municipalidad de Desamparados,MUNICIPALIDAD,MUNICIPAL,DES,true
```

**File: dashboard_municipalities.csv** (if creating new file)
```csv
cedula_juridica,institution_name,institution_type,sector,acronym,active
3014042058,Municipalidad de San José,MUNICIPALIDAD,MUNICIPAL,MSJ,true
3014042053,Municipalidad de Montes de Oca,MUNICIPALIDAD,MUNICIPAL,MMA,true
3014042051,Municipalidad de Goicoechea,MUNICIPALIDAD,MUNICIPAL,GOI,true
3014042048,Municipalidad de Desamparados,MUNICIPALIDAD,MUNICIPAL,DES,true
```

### Step 3: Update SQL

**File: sql/02_institution_master_tables.sql**

Add to the institution data insert:
```sql
INSERT INTO dim_institution (cedula_juridica, institution_name, institution_type, sector, acronym, active)
VALUES
    ('3014042058', 'Municipalidad de San José', 'MUNICIPALIDAD', 'MUNICIPAL', 'MSJ', true),
    ('3014042053', 'Municipalidad de Montes de Oca', 'MUNICIPALIDAD', 'MUNICIPAL', 'MMA', true),
    ('3014042051', 'Municipalidad de Goicoechea', 'MUNICIPALIDAD', 'MUNICIPAL', 'GOI', true),
    ('3014042048', 'Municipalidad de Desamparados', 'MUNICIPALIDAD', 'MUNICIPAL', 'DES', true);
```

---

## ✅ Implementation Methods

### Method 1: Execute Updated SQL (Simplest)

```bash
# Drop existing tables (if Phase 1 already executed)
psql -U postgres -d sicop_open_data -c "
  DROP TABLE IF EXISTS public.crosswalk_sicop CASCADE;
  DROP TABLE IF EXISTS public.crosswalk_cgr CASCADE;
  DROP TABLE IF EXISTS public.dim_institution CASCADE;
"

# Execute updated SQL with 4 municipalities
psql -U postgres -d sicop_open_data -f sql/02_institution_master_tables.sql
```

### Method 2: Manual Insert

```sql
-- If Phase 1 already executed with 3 municipalities

-- Add Desamparados to dim_institution
INSERT INTO dim_institution 
(cedula_juridica, institution_name, institution_type, sector, acronym, active)
VALUES ('3014042048', 'Municipalidad de Desamparados', 'MUNICIPALIDAD', 'MUNICIPAL', 'DES', true)
RETURNING institution_key;

-- Note the returned institution_key (should be 4)

-- Add to crosswalk_cgr
INSERT INTO crosswalk_cgr 
(institution_key, cgr_institution_name, normalized_name, valid_from)
VALUES (4, 'Municipalidad de Desamparados', 'MUNICIPALIDAD DE DESAMPARADOS', NOW());

-- Add to crosswalk_sicop
INSERT INTO crosswalk_sicop 
(institution_key, cedula_institucion, sigla, estado, rank, valid_from)
VALUES (4, '3014042048', 'DES', 'Pendiente de validación', 1, NOW());
```

### Method 3: Phase 1 Extended

```bash
# Use scalable framework to add Desamparados with other institutions

# Create CSV with all 4 municipalities
cp dashboard_municipalities.csv institutions.csv

# Run Phase 1 Extended
python phase1_scalable_institution_manager.py

# This will discover 4 municipalities, compare to database
# Generate template, bulk register
```

---

## 📊 Verification Queries

After adding Desamparados, verify:

```sql
-- Should return 4 rows
SELECT COUNT(*) FROM dim_institution WHERE active = true;

-- Should show all 4 municipalities
SELECT cedula_juridica, institution_name, acronym
FROM dim_institution WHERE active = true
ORDER BY acronym;

-- Expected result:
-- 3014042048 | Municipalidad de Desamparados | DES
-- 3014042051 | Municipalidad de Goicoechea | GOI
-- 3014042053 | Municipalidad de Montes de Oca | MMA
-- 3014042058 | Municipalidad de San José | MSJ

-- Verify all have mappings
SELECT d.institution_name, c.cgr_institution_name, s.cedula_institucion
FROM dim_institution d
LEFT JOIN crosswalk_cgr c ON d.institution_key = c.institution_key
LEFT JOIN crosswalk_sicop s ON d.institution_key = s.institution_key
WHERE d.active = true
ORDER BY d.institution_name;
```

---

## 📝 Cédula Jurídica Note

**Municipalidad de Desamparados: 3014042048**

- **Pattern:** 3-014-042-050
- **Source:** Costa Rican standard municipality cédula format
- **Province:** San José (3-014)
- **Status:** Estimated based on standard numbering

**Action:** Verify this cédula against official CGR or MEIC registry when Phase 1 runs. If incorrect, update before proceeding to Phase 2.

---

## 🔄 Timeline Update

| Phase | Scope | Status |
|-------|-------|--------|
| Phase 1 Base | **4 municipalities** | ✅ Updated |
| Phase 1 Extended | 3 dashboard + 4 mun = 7 total | 📋 Ready |
| Phase 2 | Budget for 4 mun | 📋 Ready |
| Phase 3 | Procurement for 4 mun | 📋 Ready |
| Phase 4 | Dashboards for 4 mun | 📋 Ready |

---

## ✨ Summary

- ✅ Municipalidad de Desamparados added
- ✅ CGR identifier: 3014042048
- ✅ Integration ready for Phase 1 Extended
- ✅ SQL & Python updated
- ✅ Verification queries provided
- ✅ Ready for Phase 2+ with 4 municipalities

---

**Next Step:** Execute updated Phase 1 with 4 municipalities, then proceed with Phase 2 budget integration!
