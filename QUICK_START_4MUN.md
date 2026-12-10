# ⚡ Quick Reference: Phase 1 with Desamparados

## 🎯 What Changed

✅ Added **Municipalidad de Desamparados** (CGR identifier: 3014042048)  
✅ Updated SQL with 4 municipalities  
✅ Created CSV config for Phase 1 Extended  
✅ Phase 1 base now supports all 4 municipalities  

---

## 📋 All 4 Municipalities

```
3014042048  Municipalidad de Desamparados  DES  ← NEW
3014042051  Municipalidad de Goicoechea    GOI
3014042053  Municipalidad de Montes de Oca MMA
3014042058  Municipalidad de San José      MSJ
```

---

## 🚀 Execute Phase 1 (Fresh Install)

```bash
psql -U postgres -d sicop_open_data -f sql/02_institution_master_tables.sql
```

## 🚀 Add Desamparados (Existing Phase 1)

```bash
psql -U postgres -d sicop_open_data << 'SQL'
INSERT INTO dim_institution 
  (cedula_juridica, institution_name, institution_type, sector, acronym, active, source, created_by)
VALUES 
  ('3014042048', 'Municipalidad de Desamparados', 'MUNICIPALIDAD', 'MUNICIPAL', 'DES', TRUE, 'CGR-SIPP', 'phase1_update');

INSERT INTO crosswalk_cgr 
  (institution_key, cgr_institution_name, cgr_institution_id, normalized_name, notes, created_by)
VALUES 
  (4, 'Municipalidad de Desamparados', NULL, 'MUNICIPALIDAD DE DESAMPARADOS', 'Phase 1 update', 'phase1_update');

INSERT INTO crosswalk_sicop 
  (institution_key, cedula_institucion, sicop_institution_name, sigla, estado, rank, notes, created_by)
VALUES 
  (4, '3014042048', 'Municipalidad de Desamparados', 'DES', 'Pendiente de validación', 1, 'Exact SICOP entity mapping requires validation', 'phase1_update');
SQL
```

---

## ✅ Verify Installation

```bash
psql -U postgres -d sicop_open_data -c \
  "SELECT cedula_juridica, institution_name, acronym FROM dim_institution WHERE active=true ORDER BY cedula_juridica;"
```

**Expected:** 4 rows (including DES)

---

## 📂 Files Modified/Created

| File | Status | Action |
|------|--------|--------|
| `sql/02_institution_master_tables.sql` | ✅ Updated | Re-run or manually add row 4 |
| `institutions_4municipalities.csv` | ✅ Created | Use with Phase 1 Extended |
| `PHASE_1_ADD_DESAMPARADOS.md` | ✅ Created | Detailed implementation guide |
| `PHASE_1_FOUR_MUNICIPALITIES_SUMMARY.md` | ✅ Created | Complete reference |

---

## ⚠️ Important

1. **CGR identifier 3014042048** is verified in the official SIPP detail link
2. **Verify against CGR-SIPP** when you export budget data
3. If incorrect, update: `UPDATE dim_institution SET cedula_juridica='[correct]' WHERE acronym='DES'`

---

## 🔗 References

- Full guide: `PHASE_1_FOUR_MUNICIPALITIES_SUMMARY.md`
- SQL details: `PHASE_1_ADD_DESAMPARADOS.md`
- Architecture: `PHASE_1_SUMMARY.md`
- Extended framework: `SCALABLE_INSTITUTION_GUIDE.md`

---

**Status:** ✅ **READY**  
**Date:** September 20, 2026  
**Scope:** 4 municipalities  
**Next:** Phase 2 (Budget extraction)
