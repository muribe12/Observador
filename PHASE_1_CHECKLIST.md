# ✅ Phase 1 Implementation Checklist

**Phase:** Institution Master Tables  
**Status:** Ready for Execution  
**Institutions:** 3 municipalities  
**Est. Time:** 2-4 hours  

---

## 📋 Pre-Execution Checklist

Before starting, verify these prerequisites:

### ✓ Environment Setup

- [ ] PostgreSQL installed
  ```bash
  psql --version
  ```
  Expected: PostgreSQL 12.0 or higher

- [ ] Database created
  ```bash
  createdb sicop_open_data
  ```
  Or verify it exists:
  ```bash
  psql -l | grep sicop_open_data
  ```

- [ ] Can connect to database
  ```bash
  psql -U postgres -d sicop_open_data -c "SELECT 1"
  ```
  Expected: Returns `1` with no errors

### ✓ Files Present

- [ ] Python script exists: `phase1_institution_master.py`
- [ ] SQL script exists: `sql/02_institution_master_tables.sql`
- [ ] Configuration file: `.env` (if using Python script)
- [ ] Working directory correct: `C:\Users\melaniauribe\Favorites\Municipalidad de San Jose`

### ✓ Dependencies

- [ ] Python 3.7+ installed (if using Python method)
  ```bash
  python --version
  ```

- [ ] psycopg2 installed (if using Python method)
  ```bash
  pip install psycopg2-binary
  ```

### ✓ Credentials

- [ ] PostgreSQL username: `postgres` (or your username)
- [ ] PostgreSQL password: Known and accessible
- [ ] .env file has correct password
- [ ] No typos in credentials

---

## 🚀 Execution Checklist

### Choose Your Method

- [ ] **Method 1 (Python - Recommended):** Will execute `python phase1_institution_master.py --db-password "${DB_PASSWORD}"`
- [ ] **Method 2 (SQL Direct):** Will execute `psql -U postgres -d sicop_open_data -f sql/02_institution_master_tables.sql`
- [ ] **Method 3 (GUI):** Will copy-paste SQL into DBeaver/pgAdmin

### Pre-Execution

- [ ] Close all other database connections to this DB (if any)
- [ ] Have a terminal/command prompt open and ready
- [ ] Working directory set to: `C:\Users\melaniauribe\Favorites\Municipalidad de San Jose`
- [ ] Know your PostgreSQL password
- [ ] Have documentation available for reference

### During Execution

- [ ] Script starts without connection errors
- [ ] See "creating tables..." messages
- [ ] See "loading institutions..." messages
- [ ] See "verifying..." messages
- [ ] No critical errors appear
- [ ] Execution completes (shows completion message)

### Capture Output

- [ ] Copy full execution output
- [ ] Save to file: `phase1_execution_log.txt` (for audit trail)
- [ ] Note any warnings (may be harmless)
- [ ] Note any errors (should be none)

---

## ✅ Post-Execution Verification

### Immediate Verification

- [ ] Script reports "✅ PHASE 1 COMPLETE"
- [ ] No "ERROR" messages visible
- [ ] Record counts shown: 3, 3, 3
- [ ] All 3 institutions listed:
  - [ ] Municipalidad de San José (3014042058)
  - [ ] Municipalidad de Montes de Oca (3014042053)
  - [ ] Municipalidad de Goicoechea (3014042051)
- [ ] All institutions marked "✅ ACTIVE"

### SQL Verification Queries

Run these queries to verify tables created correctly:

#### Query 1: Count Records
```sql
SELECT 
  (SELECT COUNT(*) FROM dim_institution) AS dim_institution,
  (SELECT COUNT(*) FROM crosswalk_cgr) AS crosswalk_cgr,
  (SELECT COUNT(*) FROM crosswalk_sicop) AS crosswalk_sicop;
```
- [ ] Expected result: 3, 3, 3

#### Query 2: Show All Institutions
```sql
SELECT 
    di.cedula_juridica,
    di.institution_name,
    di.acronym,
    cc.cgr_institution_name,
    cs.cedula_institucion,
    cs.estado
FROM dim_institution di
LEFT JOIN crosswalk_cgr cc ON di.institution_key = cc.institution_key
LEFT JOIN crosswalk_sicop cs ON di.institution_key = cs.institution_key
ORDER BY di.cedula_juridica;
```
- [ ] Expected: 3 rows
- [ ] Expected fields populated: cedula_juridica, institution_name, acronym, cgr_institution_name, cedula_institucion, estado
- [ ] No NULL values in critical fields
- [ ] All cédulas correct: 3014042058, 3014042053, 3014042051

#### Query 3: Verify Indexes
```sql
SELECT indexname FROM pg_indexes WHERE tablename = 'dim_institution';
```
- [ ] Expected: At least 2 indexes (pk + cedula unique)

#### Query 4: Verify Views
```sql
SELECT * FROM information_schema.views 
WHERE table_name LIKE 'vw_%';
```
- [ ] Expected: 3 views
  - [ ] vw_active_institutions
  - [ ] vw_cgr_mappings_full
  - [ ] vw_sicop_mappings_full

#### Query 5: Test Join Path (Budget)
```sql
SELECT 
    di.institution_key,
    di.cedula_juridica,
    di.institution_name
FROM dim_institution di
WHERE di.active = true
ORDER BY di.institution_name;
```
- [ ] Expected: 3 rows
- [ ] All institutions have institution_key (1, 2, 3)
- [ ] All institutions have cedula_juridica

#### Query 6: Test Join Path (Procurement)
```sql
SELECT 
    di.cedula_juridica,
    cs.cedula_institucion,
    cs.estado
FROM dim_institution di
LEFT JOIN crosswalk_sicop cs ON di.institution_key = cs.institution_key;
```
- [ ] Expected: 3 rows
- [ ] cedula_juridica matches cedula_institucion
- [ ] All estados = "Activo"

### Data Quality Checks

- [ ] No NULL cedula_juridica values
- [ ] No NULL institution_name values
- [ ] No NULL institution_key values
- [ ] No duplicate cédulas (should be unique)
- [ ] All institutions active = true
- [ ] All CGR names match institution names
- [ ] All SICOP cédulas match dim_institution cédulas

### Compare Expected vs Actual

| Item | Expected | Actual | ✓ |
|------|----------|--------|---|
| dim_institution rows | 3 | ? | |
| crosswalk_cgr rows | 3 | ? | |
| crosswalk_sicop rows | 3 | ? | |
| MSJ cédula | 3014042058 | ? | |
| MMA cédula | 3014042053 | ? | |
| GOI cédula | 3014042051 | ? | |
| Total records | 9 | ? | |
| Indexes | ≥2 | ? | |
| Views | 3 | ? | |

---

## 🎯 Success Criteria

**Phase 1 is COMPLETE when:**

- [x] All queries in "Post-Execution Verification" return expected results
- [x] All 9 records loaded (3 institutions × 3 tables)
- [x] No critical errors during execution
- [x] All three municipalities present and marked ACTIVE
- [x] All cédulas correct: 3014042058, 3014042053, 3014042051
- [x] Join paths work (can query across tables)
- [x] No NULL values in critical fields
- [x] Views created and accessible

---

## 🐛 Troubleshooting

If execution fails, use this troubleshooting flowchart:

### Issue: Connection Refused

**Symptom:** `connection to server at "localhost"...refused`

**Steps:**
1. [ ] Check PostgreSQL is running: `pg_isready`
2. [ ] Start PostgreSQL:
   - [ ] Windows: `net start PostgreSQL`
   - [ ] macOS: `brew services start postgresql`
   - [ ] Linux: `sudo systemctl start postgresql`
3. [ ] Retry execution

**If still fails:**
- [ ] Check PostgreSQL port (default: 5432)
- [ ] Check for firewall blocking
- [ ] See PHASE_1_EXECUTION_GUIDE.md → Troubleshooting

### Issue: Database Does Not Exist

**Symptom:** `database "sicop_open_data" does not exist`

**Steps:**
1. [ ] Create database: `createdb sicop_open_data`
2. [ ] Verify: `psql -l | grep sicop_open_data`
3. [ ] Retry execution

**If still fails:**
- [ ] Check permissions: Can you create databases?
- [ ] Try specifying host: `-h localhost`
- [ ] Try default database first: `-d postgres`

### Issue: Authentication Failed

**Symptom:** `password authentication failed for user "postgres"`

**Steps:**
1. [ ] Check password is correct in .env file
2. [ ] Try connecting manually: `psql -U postgres -d sicop_open_data`
3. [ ] Update password if needed
4. [ ] Retry execution

**If still fails:**
- [ ] Reset PostgreSQL password:
   ```bash
   psql -U postgres -c "ALTER USER postgres WITH PASSWORD 'newpassword';"
   ```
- [ ] Try without password: `psql -U postgres` (if trusted)

### Issue: Table Already Exists

**Symptom:** `relation "dim_institution" already exists`

**Steps:**
1. [ ] Script tries to drop tables first - may need time
2. [ ] Check existing tables: `\dt` in psql
3. [ ] Drop manually if needed:
   ```sql
   DROP TABLE IF EXISTS public.crosswalk_sicop CASCADE;
   DROP TABLE IF EXISTS public.crosswalk_cgr CASCADE;
   DROP TABLE IF EXISTS public.dim_institution CASCADE;
   ```
4. [ ] Retry execution

**If still fails:**
- [ ] Check other users haven't locked tables
- [ ] Verify you're in correct database
- [ ] Try SQL method instead of Python

### Issue: Permission Denied

**Symptom:** `permission denied for schema public`

**Steps:**
1. [ ] Check user permissions: `\du` in psql
2. [ ] Grant permissions if needed:
   ```sql
   GRANT ALL PRIVILEGES ON SCHEMA public TO postgres;
   ```
3. [ ] Retry execution

**If still fails:**
- [ ] May need superuser role
- [ ] Contact database administrator

### Issue: Python Dependencies Missing

**Symptom:** `ModuleNotFoundError: No module named 'psycopg2'`

**Steps:**
1. [ ] Install psycopg2: `pip install psycopg2-binary`
2. [ ] Verify: `python -c "import psycopg2"`
3. [ ] Retry execution

**If still fails:**
- [ ] Try: `pip install psycopg2`
- [ ] Use SQL method instead

### Issue: Script Runs but Queries Return Wrong Results

**Symptom:** Execution completes but record counts wrong or data missing

**Steps:**
1. [ ] Check execution log for warnings
2. [ ] Run manual verification queries
3. [ ] Check if data was actually loaded
4. [ ] Drop tables and retry:
   ```sql
   DROP TABLE IF EXISTS public.crosswalk_sicop CASCADE;
   DROP TABLE IF EXISTS public.crosswalk_cgr CASCADE;
   DROP TABLE IF EXISTS public.dim_institution CASCADE;
   ```

---

## 📝 Execution Log Template

**Date:** [_______________]  
**Time Started:** [_______________]  
**Time Completed:** [_______________]  
**Duration:** [_______________]  
**Method Used:** [ ] Python [ ] SQL Direct [ ] GUI  

### Output Summary

```
[Paste full script output here]
```

### Verification Results

| Check | Result | Status |
|-------|--------|--------|
| Tables created | ? | [ ] ✓ [ ] ✗ |
| Records loaded | ? | [ ] ✓ [ ] ✗ |
| Institutions present | ? | [ ] ✓ [ ] ✗ |
| Join queries work | ? | [ ] ✓ [ ] ✗ |
| No NULL values | ? | [ ] ✓ [ ] ✗ |

### Issues Encountered

[ ] No issues  
[ ] Minor warnings (harmless):
```
[Describe here]
```
[ ] Errors encountered:
```
[Describe here]
```

### Resolution

[ ] Phase 1 COMPLETE - Ready for Phase 2  
[ ] Issues resolved - Ready for Phase 2  
[ ] Issues pending - Defer Phase 2 until resolved  

---

## 🎯 Next Steps After Phase 1

After successful Phase 1 execution:

- [ ] **Immediate:** Save execution log for audit trail
- [ ] **Hour 1:** Review IMPLEMENTATION_GUIDE.md for Phase 2-4
- [ ] **Day 2:** Begin Phase 2 (Budget Integration)
  - [ ] Read MANUAL_EXTRACTION_GUIDE.md
  - [ ] Extract CGR-SIPP budget data
  - [ ] Create fact_budget table
  - [ ] Load budget data
- [ ] **Day 3:** Begin Phase 3 (Procurement)
  - [ ] Load SICOP tables
  - [ ] Link to institution master
- [ ] **Days 4-5:** Begin Phase 4 (Analytics)
  - [ ] Build dashboards
  - [ ] Test reconciliation

---

## 📚 Documentation Reference

| Document | Purpose | Read When |
|----------|---------|-----------|
| QUICK_START.md | 5-minute execution guide | Before executing |
| PHASE_1_EXECUTION_GUIDE.md | Complete execution + troubleshooting | If issues arise |
| PHASE_1_SUMMARY.md | Technical overview | For understanding |
| IMPLEMENTATION_GUIDE.md | Phases 2-4 roadmap | After Phase 1 success |

---

## ✨ Final Status

**Before Execution:**
```
☐ Prerequisites verified
☐ Files present
☐ Credentials ready
☐ Ready to execute
```

**After Execution:**
```
☐ Script completed
☐ Verification queries passed
☐ Record counts correct
☐ Phase 1 COMPLETE ✓
```

---

## 🚀 Ready?

When all pre-execution items are checked:

```bash
cd "C:\Users\melaniauribe\Favorites\Municipalidad de San Jose" && python phase1_institution_master.py --db-password "${DB_PASSWORD}"
```

Good luck! 🎯
