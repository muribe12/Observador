"""Fix indexes and fact table for sicop_3014042053 - handle column name encoding"""
import os
import psycopg2

SCHEMA = "sicop_3014042053"
CEDULA = "3014042053"

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
conn.autocommit = True
cur = conn.cursor()

# Check actual column names in each table
tables = ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido', 'aclaraciones', 'recursos', 'detalle_pliego']
table_cols = {}
for tbl in tables:
    cur.execute(f"""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = '{SCHEMA}' AND table_name = '{tbl}'
        ORDER BY ordinal_position
    """)
    cols = [r[0] for r in cur.fetchall()]
    table_cols[tbl] = cols
    cur.execute(f'SELECT COUNT(*) FROM {SCHEMA}."{tbl}"')
    cnt = cur.fetchone()[0]
    print(f"{tbl} ({cnt} rows): {cols}")

# Create indexes using actual column names
print("\nCreating indexes...")
def find_col(cols, *patterns):
    for col in cols:
        for p in patterns:
            if p.lower() in col.lower():
                return col
    return None

idx_map = {
    'contratos': ['procedimiento'],
    'ofertas': ['procedimiento'],
    'adjudicaciones': ['procedimiento'],
    'ordenes_pedido': ['procedimiento', 'producto'],
    'aclaraciones': ['cartel'],
    'recursos': ['procedimiento'],
    'detalle_pliego': ['procedimiento'],
}

for tbl, patterns in idx_map.items():
    if tbl not in table_cols:
        continue
    for pat in patterns:
        col = find_col(table_cols[tbl], pat)
        if col:
            safe_name = col[:20].replace(' ', '_').replace('"', '').lower()
            idx_name = f"idx_{CEDULA}_{tbl}_{safe_name}"
            try:
                cur.execute(f'CREATE INDEX "{idx_name}" ON {SCHEMA}."{tbl}" ("{col}")')
                print(f"  OK: {idx_name} on {tbl}.{col}")
            except Exception as e:
                conn.rollback()
                conn.autocommit = True
                print(f"  SKIP: {idx_name}: {e}")

# Now rebuild fact table with actual column names
print("\nRebuilding fact table...")

# Detect the actual column name mapping
def get_col(tbl, *patterns):
    """Find the actual column name matching a pattern"""
    for col in table_cols.get(tbl, []):
        for p in patterns:
            if p.lower() in col.lower():
                return col
    return None

# Build fact table
FACT = f"{SCHEMA}.fact_procurement"
cur.execute(f"DROP TABLE IF EXISTS {FACT}")

# Map each table's actual columns to normalized names
mappings = {}
for tbl in ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido', 'aclaraciones', 'recursos']:
    if tbl not in table_cols:
        continue
    cols = table_cols[tbl]
    m = {}
    # Common key columns
    sicop_col = get_col(tbl, 'sicop', 'cartel')
    if sicop_col and 'no ' in sicop_col.lower() or sicop_col and 'nro' in sicop_col.lower() or sicop_col and 'mero cartel' in sicop_col.lower():
        m[sicop_col] = 'nro_sicop'
    proc_col = get_col(tbl, 'procedimiento', 'no cartel')
    if proc_col and 'sicop' not in proc_col.lower():
        m[proc_col] = 'nro_procedimiento'
    prov_col = get_col(tbl, 'proveedor', 'proveedora')
    if prov_col:
        m[prov_col] = 'cedula_proveedor'
    ident_col = get_col(tbl, 'identificador')
    if ident_col:
        m[ident_col] = 'identificador'
    # All remaining columns
    for col in cols:
        if col not in m:
            safe = col.lower().replace(' ', '_').replace('á', 'a').replace('é', 'e')\
                .replace('í', 'i').replace('ó', 'o').replace('ú', 'u').replace('ñ', 'n')\
                .replace('ü', 'u')
            m[col] = safe
    mappings[tbl] = m

# Collect all target column names
all_targets = []
seen = set()
for key in ['nro_sicop', 'nro_procedimiento', 'cedula_proveedor', 'identificador']:
    all_targets.append(key)
    seen.add(key)
for tbl in ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido', 'aclaraciones', 'recursos']:
    if tbl not in mappings:
        continue
    for tgt in mappings[tbl].values():
        if tgt not in seen:
            all_targets.append(tgt)
            seen.add(tgt)

# Create the table
col_defs = "source_table TEXT NOT NULL, " + ", ".join(f'"{c}" TEXT' for c in all_targets)
cur.execute(f"CREATE TABLE {FACT} ({col_defs})")

# Insert from each table
total = 0
for tbl, col_map in mappings.items():
    select_parts = [f"'{tbl}' AS source_table"]
    for target in all_targets:
        source = None
        for src, tgt in col_map.items():
            if tgt == target:
                source = src
                break
        if source:
            select_parts.append(f'"{source}" AS "{target}"')
        else:
            select_parts.append(f'NULL AS "{target}"')
    
    sql = f'INSERT INTO {FACT} SELECT {", ".join(select_parts)} FROM {SCHEMA}."{tbl}"'
    cur.execute(sql)
    cnt = cur.rowcount
    total += cnt
    print(f"  {tbl}: {cnt} rows")

# Create indexes
for col in ['nro_sicop', 'nro_procedimiento', 'cedula_proveedor', 'source_table']:
    cur.execute(f'CREATE INDEX "idx_fact_{CEDULA}_{col}" ON {FACT} ("{col}")')

print(f"\nfact_procurement: {total} total rows")

# Final validation
print(f"\n{'='*60}")
print(f"VALIDATION: {SCHEMA}")
print(f"{'='*60}")
cur.execute(f"""
    SELECT table_name FROM information_schema.tables
    WHERE table_schema = '{SCHEMA}' AND table_type = 'BASE TABLE'
    ORDER BY table_name
""")
grand_total = 0
for (tbl,) in cur.fetchall():
    cur.execute(f'SELECT COUNT(*) FROM {SCHEMA}."{tbl}"')
    cnt = cur.fetchone()[0]
    grand_total += cnt
    print(f"  {tbl:30s} {cnt:>8,} rows")
print(f"  {'TOTAL':30s} {grand_total:>8,} rows")

conn.close()
