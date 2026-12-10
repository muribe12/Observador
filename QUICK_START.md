# ⚡ Phase 1: Quick Start (5 Minutes)

**Goal:** Execute Phase 1 to create the institution master tables.  
**Time:** 2-4 hours (execution time depends on your environment)  
**Result:** 3 tables with 9 records (3 municipalities × 3 tables)

---

## 🎯 One-Command Execution

**Copy and paste this into your terminal/PowerShell:**

```bash
cd "C:\Users\melaniauribe\Favorites\Municipalidad de San Jose" && python phase1_institution_master.py --db-password "${DB_PASSWORD}"
```

**That's it!** The script will:
1. ✅ Connect to PostgreSQL
2. ✅ Create all 3 tables
3. ✅ Load all 3 municipalities
4. ✅ Verify everything worked
5. ✅ Show you the results

---

## ✅ Expected Output

If successful, you'll see:

```
✅ Database connection established
✅ Tables created successfully
✅ Institution data loaded
✅ CGR mappings loaded
✅ SICOP mappings loaded

PHASE 1 VERIFICATION
====================
✅ Institutions in dim_institution: 3 (expected: 3)
✅ CGR crosswalk mappings: 3 (expected: 3)
✅ SICOP crosswalk mappings: 3 (expected: 3)

Institutions loaded:
  3014042058 | Municipalidad de San José (MSJ) | ✅ ACTIVE
  3014042053 | Municipalidad de Montes de Oca (MMA) | ✅ ACTIVE
  3014042051 | Municipalidad de Goicoechea (GOI) | ✅ ACTIVE

✅ PHASE 1 IMPLEMENTATION COMPLETE
```

---

## ❌ If It Fails

### Error: "Database connection refused"
**PostgreSQL is not running**
```bash
net start PostgreSQL  # Windows
# or
brew services start postgresql  # macOS
# or
sudo systemctl start postgresql  # Linux
```

### Error: "Database does not exist"
**Create the database first**
```sql
CREATE DATABASE sicop_open_data;
```

### Error: "Password authentication failed"
**Check your password in .env or pass it correctly**
```bash
python phase1_institution_master.py --db-password "YOUR_CORRECT_PASSWORD"
```

### Still stuck? 
**Use SQL directly instead:**
```bash
psql -U postgres -d sicop_open_data -f sql/02_institution_master_tables.sql
```

---

## 📊 What You Get

After running Phase 1:

| Table | Rows | Purpose |
|-------|------|---------|
| `dim_institution` | 3 | Master institution reference |
| `crosswalk_cgr` | 3 | CGR budget system mappings |
| `crosswalk_sicop` | 3 | SICOP procurement mappings |

**Total:** 9 records ready for Phase 2 (budget integration)

---

## 🔗 Ready to Test the Joins?

After Phase 1 completes, run this to verify everything works:

```sql
SELECT 
    di.cedula_juridica,
    di.institution_name,
    di.acronym
FROM dim_institution di
ORDER BY di.cedula_juridica;
```

**Expected result:** 3 rows with your 3 municipalities

---

## 📚 What's Next?

After Phase 1 succeeds:

1. **Phase 2 (Budget):** Extract CGR-SIPP budget data
   - See: `MANUAL_EXTRACTION_GUIDE.md`
   - Takes: 8-12 hours

2. **Phase 3 (Procurement):** Link SICOP data
   - See: `IMPLEMENTATION_GUIDE.md` Phase 3
   - Takes: 4-8 hours

3. **Phase 4 (Analytics):** Build dashboard
   - See: `IMPLEMENTATION_GUIDE.md` Phase 4
   - Takes: 16-20 hours

---

## ⏱️ Timeline

- **Phase 1:** Now (execute with command above)
- **Phase 2:** Tomorrow (8-12 hours work)
- **Phase 3:** Day 3 (4-8 hours work)
- **Phase 4:** Days 4-5 (16-20 hours work)

**Total:** ~1 week to full implementation

---

## 📖 Need More Details?

- **Execution help:** See `PHASE_1_EXECUTION_GUIDE.md`
- **Full overview:** See `PHASE_1_SUMMARY.md`
- **All phases:** See `IMPLEMENTATION_GUIDE.md`
- **Research:** See `CGR_SICOP_INSTITUTION_MAPPING.md`

---

## 🚀 Ready? Execute Now!

```bash
cd "C:\Users\melaniauribe\Favorites\Municipalidad de San Jose" && python phase1_institution_master.py --db-password "${DB_PASSWORD}"
```

✅ **That's all you need!**
