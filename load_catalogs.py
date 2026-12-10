"""Load proveedores and instituciones into the database"""
import os
import zipfile
import io
import pandas as pd
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
conn.autocommit = True
cur = conn.cursor()

SCHEMA = "sicop_3014042058"

# Load proveedores
print("Loading proveedores...")
with zipfile.ZipFile("data/proveedores.zip") as zf:
    with zf.open("Proveedores.csv") as f:
        content = f.read().decode('utf-8', errors='replace')
        lines = content.split('\n')
        csv_content = '\n'.join(lines[1:])  # skip title row
        df = pd.read_csv(io.StringIO(csv_content), sep=';', quotechar='"', on_bad_lines='skip')

print(f"  {len(df)} proveedores loaded")
print(f"  Columns: {list(df.columns)}")

# Create table
cur.execute(f"DROP TABLE IF EXISTS {SCHEMA}.proveedores")
cols_sql = ', '.join(f'"{c}" TEXT' for c in df.columns)
cur.execute(f"CREATE TABLE {SCHEMA}.proveedores ({cols_sql})")

buf = io.StringIO()
df.to_csv(buf, index=False, header=False, sep='\t', na_rep='')
buf.seek(0)
cols_list = ', '.join(f'"{c}"' for c in df.columns)
cur.copy_expert(f"COPY {SCHEMA}.proveedores ({cols_list}) FROM STDIN WITH (FORMAT CSV, DELIMITER E'\\t')", buf)
cur.execute(f'CREATE INDEX idx_proveedores_cedula ON {SCHEMA}.proveedores ("Cédula Proveedor")')

cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.proveedores")
print(f"  Loaded {cur.fetchone()[0]} rows")

# Load instituciones
print("\nLoading instituciones...")
with zipfile.ZipFile("data/instituciones.zip") as zf:
    with zf.open("Instituciones Compradoras.csv") as f:
        content = f.read().decode('utf-8', errors='replace')
        lines = content.split('\n')
        csv_content = '\n'.join(lines[1:])
        df2 = pd.read_csv(io.StringIO(csv_content), sep=';', quotechar='"', on_bad_lines='skip')

print(f"  {len(df2)} instituciones loaded")
print(f"  Columns: {list(df2.columns)}")

cur.execute(f"DROP TABLE IF EXISTS {SCHEMA}.instituciones")
cols_sql2 = ', '.join(f'"{c}" TEXT' for c in df2.columns)
cur.execute(f"CREATE TABLE {SCHEMA}.instituciones ({cols_sql2})")

buf2 = io.StringIO()
df2.to_csv(buf2, index=False, header=False, sep='\t', na_rep='')
buf2.seek(0)
cols_list2 = ', '.join(f'"{c}"' for c in df2.columns)
cur.copy_expert(f"COPY {SCHEMA}.instituciones ({cols_list2}) FROM STDIN WITH (FORMAT CSV, DELIMITER E'\\t')", buf2)
cur.execute(f'CREATE INDEX idx_instituciones_cedula ON {SCHEMA}.instituciones ("Cédula")')

cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.instituciones")
print(f"  Loaded {cur.fetchone()[0]} rows")

# Verify: how many of our contratos proveedores have names?
cur.execute(f"""
    SELECT COUNT(DISTINCT c."CÉDULA PROVEEDOR") as total,
           COUNT(DISTINCT CASE WHEN p."Nombre Proveedor" IS NOT NULL THEN c."CÉDULA PROVEEDOR" END) as matched
    FROM {SCHEMA}.contratos c
    LEFT JOIN {SCHEMA}.proveedores p ON c."CÉDULA PROVEEDOR" = p."Cédula Proveedor"
""")
r = cur.fetchone()
print(f"\nProveedor match: {r[1]}/{r[0]} contratos proveedores found in catalog")

conn.close()
