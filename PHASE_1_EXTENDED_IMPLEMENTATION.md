# Phase 1 Extended: Implementation Checklist

**Objective:** Scale from 3 municipalities to unlimited institutions  
**Timeline:** 1-2 weeks  
**Effort:** 4-6 hours total  

---

## ✅ Pre-Implementation Checklist

### Environment & Database
- [ ] Phase 1 Base successfully executed (3 municipalities in database)
- [ ] PostgreSQL/MySQL running
- [ ] Can connect to sicop_open_data database
- [ ] No errors in Phase 1 base tables

### Files Present
- [ ] `phase1_institution_master.py` (base Phase 1) exists
- [ ] `sql/02_institution_master_tables.sql` exists
- [ ] `phase1_scalable_institution_manager.py` (new - scalable version) exists
- [ ] `.env` file with correct credentials

### Knowledge
- [ ] Understand Phase 1 base architecture (dim_institution, crosswalk tables)
- [ ] Know the institution cédula format (10 digits)
- [ ] Familiar with CSV or JSON format
- [ ] Understand the discovery → review → register workflow

---

## 📋 Week 1: Setup & Preparation

### Day 1-2: Data Preparation

**Task 1.1: Identify All Institutions**

- [ ] List all institutions you want to add
- [ ] Source: Observador dashboard, SICOP, CGR-SIPP, or other
- [ ] Collect for each:
  - [ ] Cédula jurídica (legal ID)
  - [ ] Official name
  - [ ] Institution type (MUNICIPALIDAD, MINISTERIO, etc.)
  - [ ] Sector (MUNICIPAL, CENTRAL, etc.)
  - [ ] Acronym (short code)

**Task 1.2: Create institutions.csv**

- [ ] Create file: `C:\...\Municipalidad de San Jose\institutions.csv`
- [ ] Add header row:
  ```
  cedula_juridica,institution_name,institution_type,sector,acronym,active
  ```
- [ ] Add all institutions (one per row)
- [ ] Save file

**Example (institutions.csv):**
```csv
cedula_juridica,institution_name,institution_type,sector,acronym,active
3014042058,Municipalidad de San José,MUNICIPALIDAD,MUNICIPAL,MSJ,true
3014042053,Municipalidad de Montes de Oca,MUNICIPALIDAD,MUNICIPAL,MMA,true
3014042051,Municipalidad de Goicoechea,MUNICIPALIDAD,MUNICIPAL,GOI,true
3100000001,Ministerio de Educación,MINISTERIO,CENTRAL,MINEDU,true
3100000002,Universidad de Costa Rica,UNIVERSIDAD,EDUCACION,UCR,true
3100000003,Instituto Tecnológico,INSTITUTO,EDUCACION,TEC,true
```

- [ ] Verify:
  - [ ] No empty rows
  - [ ] All cédulas are 10 digits
  - [ ] No duplicate cédulas
  - [ ] All active = true (for now)
  - [ ] UTF-8 encoding (accents preserved)

**Task 1.3: Verify Data Quality**

- [ ] Spot-check 10 institutions for accuracy
- [ ] Verify cédulas against official sources (MEIC, SICOP, CGR-SIPP)
- [ ] Check institution names match official names
- [ ] Confirm acronyms are standard

- [ ] Save clean institutions.csv

### Day 3: Documentation Review

- [ ] Read: `PHASE_1_EXTENDED_SUMMARY.md` (20 minutes)
- [ ] Read: `SCALABLE_INSTITUTION_GUIDE.md` (30 minutes)
- [ ] Understand: The workflow (discover → template → register)
- [ ] Review: The code in `phase1_scalable_institution_manager.py`

---

## 🚀 Week 2: Discovery & Registration

### Day 1-2: Run Discovery

**Task 2.1: Execute Discovery Script**

```bash
# Navigate to project directory
cd "C:\Users\melaniauribe\Favorites\Municipalidad de San Jose"

# Run discovery
python phase1_scalable_institution_manager.py
```

**Expected Output:**
```
INSTITUTION DISCOVERY REPORT
================================================================================

Total Discovered: 50
Sources: 1

Existing in Database: 3
New to Register: 47

NEW INSTITUTIONS TO REGISTER:
─────────────────────────────────────────────────────────────────────────
  3100000001    | Ministerio de Educación                  | MINEDU
  3100000002    | Universidad de Costa Rica                | UCR
  ... (45 more)

DATABASE STATISTICS:
─────────────────────────────────────────────────────────────────────────
  Active Institutions: 3
  Unique Sectors: 1
  By Type: {'MUNICIPALIDAD': 3}

================================================================================
```

**Verification:**
- [ ] Script runs without errors
- [ ] Discovered count matches institutions.csv
- [ ] Existing count = 3 (from Phase 1 base)
- [ ] New count = total - 3
- [ ] `institutions_to_register.json` file created

**Task 2.2: Review Generated Template**

- [ ] Open: `institutions_to_register.json`
- [ ] It contains all new institutions
- [ ] Each has structure:
  ```json
  {
    "institution": {...},
    "cgr_mapping": {...},
    "sicop_mapping": {...}
  }
  ```

**Example snippet:**
```json
{
  "institution": {
    "cedula_juridica": "3100000001",
    "institution_name": "Ministerio de Educación",
    "institution_type": "MINISTERIO",
    "sector": "CENTRAL",
    "acronym": "MINEDU",
    "active": true
  },
  "cgr_mapping": {
    "cgr_institution_name": "Ministerio de Educación",
    "normalized_name": "MINISTERIO DE EDUCACION",
    "cgr_sector": null,
    "cgr_subsector": null
  },
  "sicop_mapping": {
    "cedula_institucion": "3100000001",
    "sigla": "MINEDU",
    "estado": "Activo",
    "rank": 1
  }
}
```

### Day 2-3: Manual Review & Editing

**Task 2.3: Verify Each Institution (Critical)**

- [ ] Open institutions_to_register.json
- [ ] For each institution, verify:

  **A. Institution Level:**
  - [ ] cedula_juridica: matches official records
  - [ ] institution_name: matches official name
  - [ ] institution_type: correct category
  - [ ] sector: correct sector classification
  - [ ] acronym: standard abbreviation

  **B. CGR Mapping Level:**
  - [ ] cgr_institution_name: matches CGR-SIPP name (may differ slightly)
  - [ ] normalized_name: uppercase, accents preserved
  - [ ] cgr_sector: optional (fill if you know)
  - [ ] cgr_subsector: optional (fill if you know)

  **C. SICOP Mapping Level:**
  - [ ] cedula_institucion: matches institution.cedula_juridica
  - [ ] sigla: matches acronym
  - [ ] estado: should be "Activo"
  - [ ] rank: 1 for main institution, >1 for procurement units

**Common Issues to Fix:**
- [ ] CGR name doesn't match official name → Update cgr_institution_name
- [ ] Acronym is non-standard → Correct in all 3 places
- [ ] Estado should be "Inactivo"? → Change if appropriate
- [ ] This is a procurement unit → Set rank = 2 (or higher)
- [ ] This is under a parent institution → Set parent_institution_key

**Task 2.4: Save Reviewed Template**

- [ ] Save edited institutions_to_register.json
- [ ] Keep backup: `institutions_to_register_BACKUP_2026_09_20.json`
- [ ] Log any changes you made

### Day 4-5: Bulk Registration

**Task 2.5: Execute Bulk Registration**

Create file: `bulk_register.py`

```python
from phase1_scalable_institution_manager import ScalableInstitutionManager
import json
import os

# Initialize
manager = ScalableInstitutionManager(
    db_host=os.getenv('DB_HOST', 'localhost'),
    db_name=os.getenv('DB_NAME', 'sicop_open_data'),
    db_user=os.getenv('DB_USER', 'postgres'),
    db_password=os.getenv('DB_PASSWORD'),
    db_port=int(os.getenv('DB_PORT', 5432))
)

# Connect
if not manager.connect():
    print("❌ Failed to connect to database")
    exit(1)

print("📝 Loading registration template...")
with open('institutions_to_register.json', 'r', encoding='utf-8') as f:
    registration_data = json.load(f)

print(f"📋 Registering {len(registration_data)} institutions...")

# Register all
results = manager.bulk_register_with_mappings(registration_data)

# Report
success = sum(1 for v in results.values() if v)
failed = sum(1 for v in results.values() if not v)

print("\n" + "="*80)
print("REGISTRATION RESULTS")
print("="*80)
print(f"✅ Successfully registered: {success}")
print(f"❌ Failed: {failed}")

if failed > 0:
    print("\nFailed institutions:")
    for cedula, result in results.items():
        if not result:
            print(f"  ❌ {cedula}")

# Get statistics
stats = manager.get_statistics()
print("\n" + "="*80)
print("DATABASE STATISTICS AFTER REGISTRATION")
print("="*80)
print(f"Total active institutions: {stats['total_active']}")
print(f"Unique sectors: {stats['unique_sectors']}")
print(f"By type:")
for inst_type, count in stats['by_type'].items():
    print(f"  {inst_type:20} {count:3} institutions")

manager.disconnect()

print("\n✅ Registration complete!")
```

**Run it:**
```bash
python bulk_register.py
```

**Expected Output:**
```
📝 Loading registration template...
📋 Registering 47 institutions...

================================================================================
REGISTRATION RESULTS
================================================================================
✅ Successfully registered: 47
❌ Failed: 0

================================================================================
DATABASE STATISTICS AFTER REGISTRATION
================================================================================
Total active institutions: 50
Unique sectors: 5
By type:
  MUNICIPALIDAD         3 institutions
  MINISTERIO           20 institutions
  UNIVERSIDAD          15 institutions
  INSTITUTO             9 institutions
  OTRO                  3 institutions

✅ Registration complete!
```

**Verification Checklist:**
- [ ] No errors during registration
- [ ] All institutions registered successfully
- [ ] Success count = expected count
- [ ] Failed count = 0
- [ ] Total now = 50 (or your expected total)

### Day 5: Database Verification

**Task 2.6: Verify in Database**

Run these SQL queries in PostgreSQL:

```sql
-- 1. Verify count
SELECT COUNT(*) as total_institutions
FROM dim_institution WHERE active = true;
-- Expected: 50 (or your total)

-- 2. Show by type
SELECT institution_type, COUNT(*) as count
FROM dim_institution WHERE active = true
GROUP BY institution_type
ORDER BY count DESC;

-- 3. Show by sector
SELECT sector, COUNT(*) as count
FROM dim_institution WHERE active = true
GROUP BY sector
ORDER BY count DESC;

-- 4. Spot check (show first 10)
SELECT 
    di.cedula_juridica,
    di.institution_name,
    di.acronym,
    cc.cgr_institution_name,
    cs.cedula_institucion
FROM dim_institution di
LEFT JOIN crosswalk_cgr cc ON di.institution_key = cc.institution_key
LEFT JOIN crosswalk_sicop cs ON di.institution_key = cs.institution_key
WHERE di.active = true
LIMIT 10;

-- 5. Verify no NULL critical fields
SELECT COUNT(*) as null_cedulas
FROM dim_institution WHERE cedula_juridica IS NULL;
-- Expected: 0

SELECT COUNT(*) as null_keys
FROM dim_institution WHERE institution_key IS NULL;
-- Expected: 0

-- 6. Verify all have mappings
SELECT COUNT(DISTINCT d.institution_key) as institutions,
       COUNT(DISTINCT c.institution_key) as with_cgr_mapping,
       COUNT(DISTINCT s.institution_key) as with_sicop_mapping
FROM dim_institution d
LEFT JOIN crosswalk_cgr c ON d.institution_key = c.institution_key
LEFT JOIN crosswalk_sicop s ON d.institution_key = s.institution_key
WHERE d.active = true;
-- Expected: Same count in all 3 columns
```

**Document Results:**

- [ ] Save query results to file: `verification_results_2026_09_20.txt`
- [ ] Confirm:
  - [ ] Total count correct
  - [ ] All types present
  - [ ] All sectors represented
  - [ ] No NULL critical fields
  - [ ] All have CGR mapping
  - [ ] All have SICOP mapping

**Task 2.7: Testing Joins**

Test the join paths that will be used in Phases 2-4:

```sql
-- Budget join (Phase 2)
SELECT 
    di.institution_key,
    di.institution_name,
    di.cedula_juridica
FROM dim_institution di
WHERE di.active = true
ORDER BY di.institution_name;
-- Expected: All 50 institutions with valid institution_key

-- Procurement join (Phase 3)
SELECT 
    di.cedula_juridica,
    cs.cedula_institucion,
    di.institution_name
FROM dim_institution di
LEFT JOIN crosswalk_sicop cs ON di.institution_key = cs.institution_key
WHERE di.active = true
ORDER BY di.institution_name;
-- Expected: All cedulas should match
```

- [ ] Both joins work without errors
- [ ] Results show all institutions
- [ ] No NULL values in join keys

---

## ✅ Final Verification

### Complete Checklist

**Phase 1 Base Status:**
- [ ] 3 municipalities in database
- [ ] Base tables created: dim_institution, crosswalk_cgr, crosswalk_sicop
- [ ] Base indexes created
- [ ] Base views created

**Phase 1 Extended Status:**
- [ ] Additional institutions discovered: 47+
- [ ] Template reviewed and edited
- [ ] Bulk registration successful
- [ ] All institutions in database
- [ ] All mappings present

**Data Quality:**
- [ ] No duplicate cédulas
- [ ] No NULL critical fields
- [ ] All cédulas verified
- [ ] All names verified
- [ ] All institutions marked active
- [ ] Join paths work

**Documentation:**
- [ ] institutions.csv saved
- [ ] institutions_to_register.json saved (backup)
- [ ] Verification results saved
- [ ] Changes logged

**Ready for Next Phase:**
- [ ] Phase 2 can now load budget data for ALL institutions
- [ ] Phase 3 can link procurement data for ALL institutions
- [ ] Phase 4 can build dashboards for ALL institutions

---

## 📋 Post-Implementation

### Ongoing Maintenance

**Quarterly (Every 3 months):**
- [ ] Check for new institutions
- [ ] Add to institutions.csv
- [ ] Re-run discovery
- [ ] Bulk register new ones

**When Adding Institutions:**
- [ ] No code changes needed
- [ ] Just add to CSV
- [ ] Re-run script
- [ ] Follow Day 2-5 workflow above

**Documentation:**
- [ ] Keep institutions.csv current
- [ ] Archive old templates
- [ ] Log all changes
- [ ] Maintain audit trail

---

## 🎯 Success Criteria

✅ Implementation is successful when:

1. **Discovery Phase:**
   - [ ] Discovered all institutions from CSV
   - [ ] Correctly identified existing (3) vs new (47+)
   - [ ] Generated complete template

2. **Review Phase:**
   - [ ] Reviewed all institutions
   - [ ] Corrected any issues
   - [ ] Saved reviewed template

3. **Registration Phase:**
   - [ ] All institutions registered without errors
   - [ ] No NULL values
   - [ ] All mappings created

4. **Verification Phase:**
   - [ ] Database count matches expected
   - [ ] All types represented
   - [ ] All sectors represented
   - [ ] Join queries work

5. **Documentation Phase:**
   - [ ] All changes logged
   - [ ] Backup saved
   - [ ] Audit trail complete

---

## 📅 Timeline Summary

| Week | Task | Est. Hours | Checklist |
|------|------|-----------|-----------|
| 1 | Data prep + documentation | 4-5 | Day 1-3 items |
| 2 | Discovery + review | 1-2 | Day 1-3 items |
| 2 | Registration + verification | 1-2 | Day 4-5 items |
| **TOTAL** | | **6-9** | **All items** |

---

## 🆘 If Something Goes Wrong

**Discovery fails:**
- [ ] Check institutions.csv format
- [ ] Verify UTF-8 encoding
- [ ] Check file path
- [ ] See SCALABLE_INSTITUTION_GUIDE.md → Troubleshooting

**Registration fails:**
- [ ] Check database connection
- [ ] Verify credentials in .env
- [ ] Check for duplicate cédulas
- [ ] See SCALABLE_INSTITUTION_GUIDE.md → Troubleshooting

**Verification fails:**
- [ ] Check database query syntax
- [ ] Verify tables exist
- [ ] Check record counts
- [ ] Run individual queries

**Can't find error?**
- [ ] Review logs from registration script
- [ ] Check database transaction logs
- [ ] Retry with smaller batch (5-10 institutions)

---

## 📞 Support

- **Code:** `phase1_scalable_institution_manager.py`
- **Guide:** `SCALABLE_INSTITUTION_GUIDE.md`
- **Summary:** `PHASE_1_EXTENDED_SUMMARY.md`

All have complete documentation and examples.

---

**Ready to implement? 🚀**

Follow this checklist week by week. You'll go from 3 municipalities to 50+ with zero code changes!

**Estimated completion: 1-2 weeks**

Good luck! 🎉
