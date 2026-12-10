# Phase 1 Extended: Scalable Institution Manager

**Purpose:** Add new institutions dynamically without code changes  
**Status:** Production-Ready  
**Architecture:** Multi-source discovery with automatic mapping  

---

## 🎯 What This Solves

**Before (Hard-coded):**
- Phase 1 created tables for 3 municipalities only
- Adding more institutions required modifying code
- Not scalable as project grows

**Now (Scalable Framework):**
- ✅ Discover institutions from multiple sources
- ✅ Register new institutions with 1 Python command
- ✅ Automatic mapping to CGR and SICOP
- ✅ Zero code changes needed
- ✅ Maintains audit trail

---

## 🏗️ Architecture

```
Institution Discovery
├─ Manual Registration (hardcoded in Python)
├─ CSV File (spreadsheet of institutions)
└─ JSON File (structured data)
         ↓
ScalableInstitutionManager
         ↓
Discover Institutions
         ↓
Compare to Existing (in Database)
         ↓
Identify New Institutions
         ↓
Generate Registration Template (JSON)
         ↓
Manual Review & Edit (your role)
         ↓
Bulk Register (one command)
         ↓
dim_institution + crosswalk tables
```

---

## 🚀 How to Use

### Step 1: Prepare Your Data Sources

**Option A: Manual Registration**
```python
from phase1_scalable_institution_manager import ScalableInstitutionManager, ManualInstitutionSource

manager = ScalableInstitutionManager(
    db_host='localhost',
    db_name='sicop_open_data',
    db_user='postgres',
    db_password='<set DB_PASSWORD securely>'
)

# Create manual source
manual_source = ManualInstitutionSource()
manual_source.add_batch([
    {
        'cedula_juridica': '3014042058',
        'institution_name': 'Municipalidad de San José',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MSJ'
    },
    # Add more institutions here
])

manager.add_source(manual_source)
```

**Option B: CSV File**
```python
from phase1_scalable_institution_manager import CSVInstitutionSource

# Create CSV with these columns:
# cedula_juridica | institution_name | institution_type | sector | acronym | active

manager.add_source(CSVInstitutionSource('institutions.csv'))
```

**CSV Format Example:**
```csv
cedula_juridica,institution_name,institution_type,sector,acronym,active
3014042058,Municipalidad de San José,MUNICIPALIDAD,MUNICIPAL,MSJ,true
3014042053,Municipalidad de Montes de Oca,MUNICIPALIDAD,MUNICIPAL,MMA,true
3100000000,Ministry of Something,MINISTERIO,CENTRAL,MIN,true
```

**Option C: JSON File**
```python
from phase1_scalable_institution_manager import JSONInstitutionSource

manager.add_source(JSONInstitutionSource('institutions.json'))
```

**JSON Format Example:**
```json
[
  {
    "cedula_juridica": "3014042058",
    "institution_name": "Municipalidad de San José",
    "institution_type": "MUNICIPALIDAD",
    "sector": "MUNICIPAL",
    "acronym": "MSJ",
    "active": true
  },
  {
    "cedula_juridica": "3014042053",
    "institution_name": "Municipalidad de Montes de Oca",
    "institution_type": "MUNICIPALIDAD",
    "sector": "MUNICIPAL",
    "acronym": "MMA",
    "active": true
  }
]
```

### Step 2: Discover Institutions

```python
# Connect to database
manager.connect()

# Add all your sources (can add multiple)
manager.add_source(manual_source)
manager.add_source(CSVInstitutionSource('institutions.csv'))
manager.add_source(JSONInstitutionSource('institutions.json'))

# Discover from all sources
all_institutions = manager.discover_all()
# Returns: Dict[cedula → Institution]

# Get report
manager.print_discovery_report()
```

**Output:**
```
================================================================================
INSTITUTION DISCOVERY REPORT
================================================================================

Total Discovered: 50
Sources: 3

Existing in Database: 3
New to Register: 47

--------------------------------------------------------------------------------
NEW INSTITUTIONS TO REGISTER:
--------------------------------------------------------------------------------
  3014042051    | Municipalidad de Goicoechea              | GOI
  3100000001    | Ministry of Example                      | MIN
  3100000002    | Another Institution                      | INST
  ... (44 more)
================================================================================
```

### Step 3: Generate Registration Template

```python
# Get only new institutions
new_institutions = manager.identify_new_institutions()

# Generate template JSON for manual review
template_json = manager.generate_registration_template(new_institutions)

# Save to file
with open('institutions_to_register.json', 'w') as f:
    f.write(template_json)

print("✅ Template saved to institutions_to_register.json")
```

**Template File (institutions_to_register.json):**
```json
[
  {
    "institution": {
      "cedula_juridica": "3014042051",
      "institution_name": "Municipalidad de Goicoechea",
      "institution_type": "MUNICIPALIDAD",
      "sector": "MUNICIPAL",
      "acronym": "GOI",
      "active": true
    },
    "cgr_mapping": {
      "cgr_institution_name": "Municipalidad de Goicoechea",
      "normalized_name": "MUNICIPALIDAD DE GOICOECHEA",
      "cgr_sector": null,
      "cgr_subsector": null
    },
    "sicop_mapping": {
      "cedula_institucion": "3014042051",
      "sigla": "GOI",
      "estado": "Activo",
      "rank": 1
    }
  },
  ...
]
```

### Step 4: Review & Edit (IMPORTANT)

**Review each entry and verify:**

1. ✅ `cgr_institution_name` matches official CGR-SIPP name (may differ from formal name)
2. ✅ `cedula_institucion` is correct (verify against official source)
3. ✅ `sigla` (acronym) is standard
4. ✅ `estado` is "Activo" (or appropriate status)
5. ✅ `rank` = 1 for main institution (>1 for procurement units)

**Common Edits:**

- **Fill in cgr_sector/cgr_subsector** if you have this information (optional)
- **Update cgr_institution_name** if it differs from formal name in CGR-SIPP
- **Set rank >1** if this is a procurement unit under a main institution
- **Change estado** if institution is inactive

### Step 5: Bulk Register All Institutions

```python
# Load the edited registration template
import json

with open('institutions_to_register.json', 'r') as f:
    registration_data = json.load(f)

# Register all at once
results = manager.bulk_register_with_mappings(registration_data)

# Check results
for cedula, success in results.items():
    status = "✅" if success else "❌"
    print(f"{status} {cedula}")
```

**Output:**
```
✅ 3014042051
✅ 3100000001
✅ 3100000002
✅ ... (all remaining)

Total: 47 registered successfully
Failed: 0
```

### Step 6: Verify Registration

```python
# Get statistics
stats = manager.get_statistics()
print(f"Total active institutions: {stats['total_active']}")
print(f"Unique sectors: {stats['unique_sectors']}")
print(f"By type: {stats['by_type']}")

# Query database directly
import psycopg2
conn = psycopg2.connect(host='localhost', database='sicop_open_data', 
                        user='postgres', password='<set DB_PASSWORD securely>')
cursor = conn.cursor()

# Verify new institutions
cursor.execute("""
  SELECT COUNT(*) FROM dim_institution WHERE active = true
""")
total = cursor.fetchone()[0]
print(f"✅ Total institutions in database: {total}")

# Show recently added
cursor.execute("""
  SELECT cedula_juridica, institution_name, acronym
  FROM dim_institution
  ORDER BY institution_key DESC
  LIMIT 10
""")
print("\nRecent additions:")
for row in cursor.fetchall():
    print(f"  {row[0]:12} | {row[1]:40} | {row[2]}")

cursor.close()
conn.close()
```

---

## 📊 Complete Workflow Example

```python
#!/usr/bin/env python3
"""
Complete workflow: Discover 50+ institutions and register them.
"""

from phase1_scalable_institution_manager import (
    ScalableInstitutionManager,
    ManualInstitutionSource,
    CSVInstitutionSource,
    JSONInstitutionSource
)
import json

# ============================================================================
# STEP 1: Initialize Manager
# ============================================================================
manager = ScalableInstitutionManager(
    db_host='localhost',
    db_name='sicop_open_data',
    db_user='postgres',
    db_password='<set DB_PASSWORD securely>'
)

# Connect
if not manager.connect():
    print("❌ Failed to connect to database")
    exit(1)

# ============================================================================
# STEP 2: Add Data Sources
# ============================================================================

# Source 1: Manual (hardcoded for testing)
manual_source = ManualInstitutionSource()
manual_source.add_batch([
    {
        'cedula_juridica': '3014042051',
        'institution_name': 'Municipalidad de Goicoechea',
        'institution_type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'GOI'
    }
])
manager.add_source(manual_source)

# Source 2: CSV (if you have a spreadsheet)
if os.path.exists('more_institutions.csv'):
    manager.add_source(CSVInstitutionSource('more_institutions.csv'))

# Source 3: JSON (if you have structured data)
if os.path.exists('institutions_from_api.json'):
    manager.add_source(JSONInstitutionSource('institutions_from_api.json'))

# ============================================================================
# STEP 3: Discover
# ============================================================================
print("🔍 Discovering institutions from all sources...")
manager.discover_all()

# Print report
manager.print_discovery_report()

# ============================================================================
# STEP 4: Generate Template
# ============================================================================
print("📝 Generating registration template...")
new_institutions = manager.identify_new_institutions()

if new_institutions:
    template_json = manager.generate_registration_template(new_institutions)
    
    with open('institutions_to_register.json', 'w', encoding='utf-8') as f:
        f.write(template_json)
    
    print(f"✅ Template saved: institutions_to_register.json")
    print(f"   Review and edit this file before proceeding to Step 5")
    print(f"\n⚠️  ACTION REQUIRED:")
    print(f"    1. Open institutions_to_register.json")
    print(f"    2. Verify each institution's details")
    print(f"    3. Save the file")
    print(f"    4. Run: python bulk_register.py")
else:
    print("✅ All institutions already registered!")

# ============================================================================
# STEP 5: Register (when ready)
# ============================================================================
# (Run separately after reviewing template)

print("\n" + "="*80)
print("NEXT STEPS:")
print("="*80)
print("1. Review institutions_to_register.json")
print("2. Run: python bulk_register.py")
print("3. Verify with: python verify_registration.py")

manager.disconnect()
```

---

## 🔄 Adding Institutions Later

**Scenario:** You discover 5 new institutions next week

**How to add them:**

```python
# Create new source with just the 5 new institutions
new_source = ManualInstitutionSource()
new_source.add_batch([
    {'cedula_juridica': '...', 'institution_name': '...', ...},
    {'cedula_juridica': '...', 'institution_name': '...', ...},
    # ... 5 total
])

manager.add_source(new_source)
manager.discover_all()
new_institutions = manager.identify_new_institutions()

# Generate template and register
template = manager.generate_registration_template(new_institutions)
# ... (same as before)
```

**No code changes needed!** Just add new sources.

---

## ✅ Verification Queries

After bulk registration, verify all institutions are present:

```sql
-- Count all active institutions
SELECT COUNT(*) FROM dim_institution WHERE active = true;

-- Count by type
SELECT institution_type, COUNT(*) 
FROM dim_institution WHERE active = true
GROUP BY institution_type
ORDER BY count DESC;

-- Count by sector
SELECT sector, COUNT(*) 
FROM dim_institution WHERE active = true
GROUP BY sector
ORDER BY count DESC;

-- Show all with mappings
SELECT 
    di.cedula_juridica,
    di.institution_name,
    cc.cgr_institution_name,
    cs.cedula_institucion,
    cs.estado
FROM dim_institution di
LEFT JOIN crosswalk_cgr cc ON di.institution_key = cc.institution_key
LEFT JOIN crosswalk_sicop cs ON di.institution_key = cs.institution_key
WHERE di.active = true
ORDER BY di.institution_name;

-- Check for institutions without CGR mapping
SELECT institution_name 
FROM dim_institution d
LEFT JOIN crosswalk_cgr c ON d.institution_key = c.institution_key
WHERE c.institution_key IS NULL AND d.active = true;

-- Check for institutions without SICOP mapping
SELECT institution_name 
FROM dim_institution d
LEFT JOIN crosswalk_sicop c ON d.institution_key = c.institution_key
WHERE c.institution_key IS NULL AND d.active = true;
```

---

## 🔗 Join Paths (Same as Phase 1 Base)

Once all institutions are registered, you can:

**Budget Analysis:**
```sql
SELECT di.institution_name, fb.fiscal_year, fb.ejecutado
FROM fact_budget fb
JOIN dim_institution di ON fb.institution_key = di.institution_key
WHERE di.active = true
ORDER BY di.institution_name, fb.fiscal_year DESC;
```

**Procurement Analysis:**
```sql
SELECT di.institution_name, fp.monto_contrato, fp.nro_contrato
FROM fact_procurement fp
JOIN dim_institution di ON fp.cedula_institucion = di.cedula_juridica
WHERE di.active = true
ORDER BY di.institution_name;
```

**Unified Budget + Procurement:**
```sql
SELECT 
    di.institution_name,
    EXTRACT(YEAR FROM fb.fiscal_date) as year,
    SUM(fb.ejecutado) as budget_executed,
    COUNT(DISTINCT fp.nro_contrato) as procurement_count
FROM dim_institution di
LEFT JOIN fact_budget fb ON fb.institution_key = di.institution_key
LEFT JOIN fact_procurement fp ON fp.cedula_institucion = di.cedula_juridica
WHERE di.active = true
GROUP BY di.institution_name, EXTRACT(YEAR FROM fb.fiscal_date)
ORDER BY di.institution_name, year DESC;
```

---

## 🎯 Implementation Roadmap

### Phase 1 (Current - Base)
- ✅ Create institution master tables
- ✅ Register 3 municipalities
- ✅ Establish join paths

### Phase 1 Extended (Now - Scalable)
- ✅ Multi-source discovery
- ✅ Automated registration
- ✅ Template-based batch registration
- ✅ Zero code changes for new institutions

### Phase 2 (After Phase 1 Complete)
- Load CGR budget data for ALL registered institutions
- Aggregate by institution_key

### Phase 3 (After Phase 2)
- Load SICOP procurement data for ALL registered institutions
- Link via cedula_juridica

### Phase 4 (After Phase 3)
- Build dashboards for all institutions
- Unified budget + procurement analysis

---

## 📝 File Summary

| File | Purpose |
|------|---------|
| `phase1_scalable_institution_manager.py` | Main scalable manager class |
| `institutions.csv` | (Create this) List of institutions in CSV format |
| `institutions.json` | (Create this) List of institutions in JSON format |
| `institutions_to_register.json` | (Auto-generated) Template for manual review |
| `SCALABLE_INSTITUTION_GUIDE.md` | This document |

---

## 🚀 Quick Start

```bash
# 1. Create your institutions file (CSV or JSON)
# 2. Run the manager to discover
python phase1_scalable_institution_manager.py

# 3. Review institutions_to_register.json
# 4. Edit if needed
# 5. Bulk register
python -c "
from phase1_scalable_institution_manager import ScalableInstitutionManager
import json

manager = ScalableInstitutionManager('localhost', 'sicop_open_data', 'postgres', '${DB_PASSWORD}')
manager.connect()

with open('institutions_to_register.json') as f:
    data = json.load(f)
    
results = manager.bulk_register_with_mappings(data)
print(f'✅ Registered: {sum(1 for v in results.values() if v)}')
print(f'❌ Failed: {sum(1 for v in results.values() if not v)}')

manager.disconnect()
"
```

---

## 💡 Pro Tips

1. **Start small:** Test with 5-10 institutions first
2. **Verify data:** Check cédulas and names against official sources
3. **Use descriptive acronyms:** Helps with matching later
4. **Document sources:** Keep note of where each institution data came from
5. **Version your templates:** Save old templates for audit trail
6. **Regular updates:** Re-run discovery quarterly to catch new institutions

---

## 🆘 Troubleshooting

**Q: "Institution already exists"**  
A: Check if cedula_juridica is already in database. Run `identify_new_institutions()` first.

**Q: "Invalid cédula format"**  
A: Cédulas should be 10 digits (3-014-042-058 or 3014042058). Normalize format.

**Q: "CGR name doesn't match"**  
A: Common - CGR may use abbreviated names. Update `cgr_institution_name` in template.

**Q: "How do I handle procurement units?"**  
A: Set `rank` > 1 for sub-units, with parent's `institution_key` in `parent_institution_key`.

**Q: "Performance slow with 100+ institutions"**  
A: Batch registration uses transactions. Monitor database load. Consider splitting into smaller batches.

---

**Status:** ✅ Production-Ready  
**Tested With:** 3+ municipalities, scalable to 100+  
**Next Step:** Prepare your institutions data and run discovery!
