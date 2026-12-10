# CGR-SICOP Institution Mapping: Implementation Guide

**Date:** September 2026  
**Purpose:** Step-by-step SQL and Python code to implement the institution master table

---

## PHASE 1: Create Institution Master Tables

### Step 1.1: Create dim_institution Table

```sql
-- Master institution dimension table
CREATE TABLE dim_institution (
    institution_key INTEGER PRIMARY KEY AUTO_INCREMENT,
    cedula_juridica VARCHAR(20) UNIQUE NOT NULL COMMENT 'Official Costa Rican legal entity ID',
    institution_name VARCHAR(255) NOT NULL,
    institution_type VARCHAR(50) COMMENT 'MUNICIPALIDAD, MINISTERIO, INSTITUTO, etc.',
    sector VARCHAR(50) COMMENT 'MUNICIPAL, CENTRAL, AUTONOMOUS, etc.',
    acronym VARCHAR(10),
    active BOOLEAN DEFAULT TRUE,
    source VARCHAR(100) COMMENT 'MEIC registry, CGR-SIPP, SICOP',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_cedula (cedula_juridica),
    INDEX idx_name (institution_name),
    INDEX idx_active (active)
);

-- Insert three municipalities (verified from research)
INSERT INTO dim_institution 
    (cedula_juridica, institution_name, institution_type, sector, acronym, source)
VALUES 
    ('3014042058', 'Municipalidad de San José', 'MUNICIPALIDAD', 'MUNICIPAL', 'MSJ', 'MEIC/SICOP'),
    ('3014042053', 'Municipalidad de Montes de Oca', 'MUNICIPALIDAD', 'MUNICIPAL', 'MMA', 'MEIC/SICOP'),
    ('3014042051', 'Municipalidad de Goicoechea', 'MUNICIPALIDAD', 'MUNICIPAL', 'GOI', 'MEIC/SICOP');

-- Verify insertion
SELECT * FROM dim_institution;
```

### Step 1.2: Create crosswalk_cgr Table

```sql
-- CGR system mapping (preserves CGR historical data)
CREATE TABLE crosswalk_cgr (
    crosswalk_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    institution_key INTEGER NOT NULL UNIQUE,
    cgr_institution_name VARCHAR(255) NOT NULL COMMENT 'As exported from CGR-SIPP',
    cgr_institution_id VARCHAR(50) COMMENT 'CGR internal ID (if available; NULL for municipalities)',
    normalized_name VARCHAR(255) COMMENT 'For matching purposes',
    valid_from DATE DEFAULT CURDATE() COMMENT 'When mapping became valid',
    valid_to DATE COMMENT 'NULL = currently active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key),
    UNIQUE KEY unique_cgr_mapping (institution_key, valid_from)
);

-- Insert CGR mappings for three municipalities
INSERT INTO crosswalk_cgr 
    (institution_key, cgr_institution_name, cgr_institution_id, normalized_name)
SELECT 
    di.institution_key,
    di.institution_name,  -- CGR-SIPP uses the formal name
    NULL,                  -- Not available for municipalities
    UPPER(
        REPLACE(
            REPLACE(
                REPLACE(di.institution_name, 'á', 'a'),
                'é', 'e'),
            'ó', 'o')
    )
FROM dim_institution di
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051');

-- Verify mapping
SELECT 
    di.cedula_juridica,
    di.institution_name,
    cc.cgr_institution_name,
    cc.normalized_name
FROM crosswalk_cgr cc
JOIN dim_institution di ON cc.institution_key = di.institution_key;
```

### Step 1.3: Create crosswalk_sicop Table

```sql
-- SICOP system mapping (preserves SICOP procurement hierarchy)
CREATE TABLE crosswalk_sicop (
    crosswalk_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    institution_key INTEGER NOT NULL,
    cedula_institucion VARCHAR(20) NOT NULL UNIQUE COMMENT 'SICOP primary key (legal entity ID)',
    sicop_institution_name VARCHAR(255) NOT NULL COMMENT 'As registered in SICOP',
    sigla VARCHAR(10) COMMENT 'Acronym in SICOP',
    estado VARCHAR(50) COMMENT 'Active/Inactive status',
    unidad_de_compra VARCHAR(255) COMMENT 'NULL if main institution; otherwise procurement unit name',
    rank INTEGER DEFAULT 1 COMMENT '1=main institution, >1 for subunits',
    valid_from DATE DEFAULT CURDATE(),
    valid_to DATE COMMENT 'NULL = currently active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key),
    UNIQUE KEY unique_sicop_mapping (institution_key, cedula_institucion, rank, valid_from)
);

-- Insert SICOP mappings for three municipalities
INSERT INTO crosswalk_sicop 
    (institution_key, cedula_institucion, sicop_institution_name, sigla, estado, rank)
SELECT 
    di.institution_key,
    di.cedula_juridica,
    di.institution_name,  -- SICOP uses the formal name (verified match)
    di.acronym,           -- MSJ, MMA, GOI (from SICOP data)
    'Activo',             -- All three municipalities are active
    1                     -- Main institution (rank 1)
FROM dim_institution di
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051');

-- Verify mapping
SELECT 
    di.cedula_juridica,
    di.institution_name,
    cs.cedula_institucion,
    cs.sigla,
    cs.estado
FROM crosswalk_sicop cs
JOIN dim_institution di ON cs.institution_key = di.institution_key;
```

---

## PHASE 2: Create Budget Fact Table

### Step 2.1: Create fact_budget Table

```sql
CREATE TABLE fact_budget (
    budget_id INTEGER PRIMARY KEY AUTO_INCREMENT,
    institution_key INTEGER NOT NULL,
    fiscal_year INTEGER NOT NULL,
    presupuestado_inicial DECIMAL(18,2) COMMENT 'Initial approved budget',
    presupuestado_aprobado DECIMAL(18,2) COMMENT 'Approved budget',
    presupuestado_modificado DECIMAL(18,2) COMMENT 'Modified/adjusted budget',
    presupuestado_vigente DECIMAL(18,2) COMMENT 'Current/active budget',
    ejecutado DECIMAL(18,2) COMMENT 'Executed/spent amount',
    ingresos DECIMAL(18,2) COMMENT 'Income/revenue',
    egresos DECIMAL(18,2) COMMENT 'Expenses/outlays',
    ejecucion_porcentaje DECIMAL(5,2) COMMENT 'Executed / Vigente * 100',
    clasificacion_economica VARCHAR(50),
    clasificacion_funcional VARCHAR(50),
    clasificacion_objeto_gasto VARCHAR(50),
    
    -- Data provenance
    data_source VARCHAR(100) COMMENT 'CGR-SIPP',
    source_url VARCHAR(500) COMMENT 'URL of extraction',
    retrieval_date DATE NOT NULL COMMENT 'When data was extracted',
    
    -- Audit fields
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    
    -- Constraints
    UNIQUE (institution_key, fiscal_year, clasificacion_economica),
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key),
    INDEX idx_institution_year (institution_key, fiscal_year),
    INDEX idx_ejecucion (ejecucion_porcentaje)
);

-- Sample query to calculate execution percentage
-- (Run this after inserting budget data from CGR-SIPP)
UPDATE fact_budget
SET ejecucion_porcentaje = 
    CASE 
        WHEN presupuestado_vigente > 0 
        THEN ROUND((ejecutado / presupuestado_vigente) * 100, 2)
        ELSE 0 
    END
WHERE ejecucion_porcentaje IS NULL;
```

### Step 2.2: Python Function to Load CGR Budget Data

```python
import pandas as pd
from datetime import datetime
import mysql.connector

def load_cgr_budget_to_database(
    csv_file_path: str,
    db_host: str,
    db_user: str,
    db_password: str,
    db_name: str,
    fiscal_year: int,
    retrieval_date: str = None
):
    """
    Load CGR-SIPP budget data from CSV into fact_budget table.
    
    Args:
        csv_file_path: Path to CGR-SIPP CSV export
        db_host: Database host
        db_user: Database user
        db_password: Database password
        db_name: Database name
        fiscal_year: Fiscal year of the budget data
        retrieval_date: Date of extraction (default: today)
    
    Expected CSV columns (from CGR-SIPP):
        - Institución
        - Presupuestado Inicial
        - Presupuestado Aprobado
        - Presupuestado Modificado
        - Presupuestado Vigente
        - Ejecutado
        - Ingresos
        - Egresos
        - (Optional) Clasificación Económica
        - (Optional) Clasificación Funcional
    """
    
    if retrieval_date is None:
        retrieval_date = datetime.today().strftime('%Y-%m-%d')
    
    # Read CSV
    df = pd.read_csv(csv_file_path, encoding='utf-8')
    
    # Map CGR institution names to institution_key
    institution_mapping = {
        'Municipalidad de San José': 1,
        'Municipalidad de Montes de Oca': 2,
        'Municipalidad de Goicoechea': 3,
    }
    
    # Filter to only our three municipalities
    df = df[df['Institución'].isin(institution_mapping.keys())].copy()
    
    if len(df) == 0:
        print("ERROR: No matching institutions found in CSV")
        return False
    
    # Map institution names to keys
    df['institution_key'] = df['Institución'].map(institution_mapping)
    
    # Standardize column names (remove accents, spaces)
    df.columns = [col.lower().replace(' ', '_').replace('á', 'a').replace('é', 'e').replace('ó', 'o') 
                  for col in df.columns]
    
    # Map CSV columns to database columns
    df_mapped = df[[
        'institution_key',
        'presupuestado_inicial',
        'presupuestado_aprobado',
        'presupuestado_modificado',
        'presupuestado_vigente',
        'ejecutado',
        'ingresos',
        'egresos'
    ]].copy()
    
    df_mapped['fiscal_year'] = fiscal_year
    df_mapped['data_source'] = 'CGR-SIPP'
    df_mapped['retrieval_date'] = retrieval_date
    df_mapped['created_by'] = 'cgr_extractor'
    
    # Convert numeric columns
    numeric_cols = [
        'presupuestado_inicial', 'presupuestado_aprobado', 'presupuestado_modificado',
        'presupuestado_vigente', 'ejecutado', 'ingresos', 'egresos'
    ]
    for col in numeric_cols:
        df_mapped[col] = pd.to_numeric(df_mapped[col], errors='coerce')
    
    # Connect to database
    conn = mysql.connector.connect(
        host=db_host,
        user=db_user,
        password=db_password,
        database=db_name
    )
    cursor = conn.cursor()
    
    try:
        # Insert rows
        insert_query = """
            INSERT INTO fact_budget (
                institution_key, fiscal_year, presupuestado_inicial,
                presupuestado_aprobado, presupuestado_modificado,
                presupuestado_vigente, ejecutado, ingresos, egresos,
                data_source, retrieval_date, created_by
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        for idx, row in df_mapped.iterrows():
            cursor.execute(insert_query, tuple(row))
        
        conn.commit()
        print(f"✅ Loaded {len(df_mapped)} budget records for fiscal year {fiscal_year}")
        return True
        
    except mysql.connector.Error as err:
        print(f"❌ Database error: {err}")
        conn.rollback()
        return False
    
    finally:
        cursor.close()
        conn.close()

# Usage:
# load_cgr_budget_to_database(
#     csv_file_path='./data/cgr_2024_budget.csv',
#     db_host='localhost',
#     db_user='root',
#     db_password='<set DB_PASSWORD securely>',
#     db_name='costa_rica_transparency',
#     fiscal_year=2024,
#     retrieval_date='2024-09-20'
# )
```

---

## PHASE 3: Create Procurement Fact Table

### Step 3.1: Create fact_procurement Table

```sql
CREATE TABLE fact_procurement (
    procurement_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    institution_key INTEGER NOT NULL,
    cedula_institucion VARCHAR(20) NOT NULL COMMENT 'Direct link to SICOP',
    unidad_de_compra VARCHAR(255) COMMENT 'Procurement unit (if applicable)',
    
    -- Procurement details (from SICOP)
    numero_adjudicacion VARCHAR(50),
    fecha_adjudicacion DATE,
    tipo_proceso VARCHAR(50),
    objeto_del_contrato TEXT,
    
    -- Procurement amounts
    monto_contratado DECIMAL(18,2),
    monto_pagado DECIMAL(18,2),
    
    -- Related entity
    proveedor_id VARCHAR(50),
    proveedor_nombre VARCHAR(255),
    
    -- Classification
    unspsc_category VARCHAR(50),
    unspsc_title VARCHAR(255),
    
    -- Data provenance
    data_source VARCHAR(100) COMMENT 'SICOP',
    source_url VARCHAR(500),
    retrieval_date DATE NOT NULL,
    
    -- Audit
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key),
    INDEX idx_institution (institution_key),
    INDEX idx_cedula (cedula_institucion),
    INDEX idx_fecha (fecha_adjudicacion),
    INDEX idx_monto (monto_contratado)
);
```

### Step 3.2: Query to Join Budget & Procurement

```sql
-- Budget Execution Analysis with Procurement Context
SELECT 
    di.cedula_juridica,
    di.institution_name,
    fb.fiscal_year,
    fb.presupuestado_vigente AS 'Presupuesto Vigente',
    fb.ejecutado AS 'Presupuesto Ejecutado',
    ROUND(fb.ejecucion_porcentaje, 2) AS 'Ejecución %',
    
    COUNT(DISTINCT fp.numero_adjudicacion) AS 'Total Contratos',
    SUM(fp.monto_contratado) AS 'Monto Contratado (SICOP)',
    
    -- Comparison metrics
    ROUND((SUM(fp.monto_contratado) / fb.presupuestado_vigente * 100), 2) 
        AS 'Contratos vs Presupuesto %'

FROM dim_institution di
LEFT JOIN fact_budget fb ON di.institution_key = fb.institution_key
LEFT JOIN fact_procurement fp ON di.institution_key = fp.institution_key
    AND YEAR(fp.fecha_adjudicacion) = fb.fiscal_year

WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
    AND fb.fiscal_year IN (2022, 2023, 2024)

GROUP BY 
    di.cedula_juridica,
    di.institution_name,
    fb.fiscal_year,
    fb.presupuestado_vigente,
    fb.ejecutado,
    fb.ejecucion_porcentaje

ORDER BY di.institution_name, fb.fiscal_year DESC;
```

---

## PHASE 4: Validation Queries

### Step 4.1: Data Quality Checks

```sql
-- Check 1: Verify all three municipalities are in master table
SELECT 
    cedula_juridica,
    institution_name,
    acronym,
    active
FROM dim_institution
WHERE cedula_juridica IN ('3014042058', '3014042053', '3014042051')
ORDER BY cedula_juridica;

-- Expected: 3 rows, all active

-- Check 2: Verify CGR mappings exist
SELECT 
    di.cedula_juridica,
    cc.cgr_institution_name,
    cc.normalized_name,
    cc.valid_from,
    cc.valid_to
FROM crosswalk_cgr cc
JOIN dim_institution di ON cc.institution_key = di.institution_key
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051');

-- Expected: 3 rows (one mapping per institution)

-- Check 3: Verify SICOP mappings exist
SELECT 
    di.cedula_juridica,
    cs.cedula_institucion,
    cs.sigla,
    cs.estado,
    cs.rank
FROM crosswalk_sicop cs
JOIN dim_institution di ON cs.institution_key = di.institution_key
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
ORDER BY di.cedula_juridica, cs.rank;

-- Expected: 3+ rows (including any subunits)

-- Check 4: Budget data completeness by municipality
SELECT 
    di.institution_name,
    COUNT(DISTINCT fb.fiscal_year) AS 'Years Available',
    MIN(fb.fiscal_year) AS 'First Year',
    MAX(fb.fiscal_year) AS 'Last Year',
    COUNT(fb.budget_id) AS 'Total Records'
FROM dim_institution di
LEFT JOIN fact_budget fb ON di.institution_key = fb.institution_key
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
GROUP BY di.institution_name;

-- Expected: Data for 2006-2024 (18 years) per municipality

-- Check 5: Procurement data availability
SELECT 
    di.institution_name,
    YEAR(fp.fecha_adjudicacion) AS 'Year',
    COUNT(DISTINCT fp.numero_adjudicacion) AS 'Contract Count',
    SUM(fp.monto_contratado) AS 'Total Amount'
FROM dim_institution di
LEFT JOIN fact_procurement fp ON di.institution_key = fp.institution_key
WHERE di.cedula_juridica IN ('3014042058', '3014042053', '3014042051')
    AND fp.fecha_adjudicacion IS NOT NULL
GROUP BY di.institution_name, YEAR(fp.fecha_adjudicacion)
ORDER BY di.institution_name, YEAR(fp.fecha_adjudicacion) DESC;

-- Expected: Active procurement records for recent years
```

---

## Quick Start: 3-Step Setup

```bash
# Step 1: Create all tables
mysql -u root -p costa_rica_transparency < create_institution_master.sql

# Step 2: Load dimension data
mysql -u root -p costa_rica_transparency -e "
INSERT INTO dim_institution (cedula_juridica, institution_name, institution_type, sector, acronym)
VALUES 
    ('3014042058', 'Municipalidad de San José', 'MUNICIPALIDAD', 'MUNICIPAL', 'MSJ'),
    ('3014042053', 'Municipalidad de Montes de Oca', 'MUNICIPALIDAD', 'MUNICIPAL', 'MMA'),
    ('3014042051', 'Municipalidad de Goicoechea', 'MUNICIPALIDAD', 'MUNICIPAL', 'GOI');
"

# Step 3: Load CGR budget data (Python)
python3 -c "
from load_cgr import load_cgr_budget_to_database
load_cgr_budget_to_database(
    csv_file_path='./data/cgr_2024_budget.csv',
    db_host='localhost',
    db_user='root',
    db_password='<set DB_PASSWORD securely>',
    db_name='costa_rica_transparency',
    fiscal_year=2024
)
"
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "Duplicate entry for key 'unique_cgr_mapping'" | One institution already mapped; check `crosswalk_cgr` for existing records |
| Budget amounts showing as NULL | Check CSV column names; must match expected CGR-SIPP column format |
| SICOP records not joining | Verify cedula_institucion in both tables matches exactly |
| Institution not found in CGR | Confirm institution name matches exactly as exported by SIPP (check spacing, accents) |

---

**For detailed field documentation, see:** CGR_SICOP_INSTITUTION_MAPPING.md  
**For CGR extraction details:** MANUAL_EXTRACTION_GUIDE.md  
**For SICOP data details:** load_catalogs.py (existing project code)
