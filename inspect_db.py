"""Inspect database schema and data for pipeline debugging"""
import os
import psycopg2

conn = psycopg2.connect(
    host='localhost', port=5432, database='sicop_open_data',
    user='postgres', password=os.environ['DB_PASSWORD']
)
cur = conn.cursor()

# List all schemas
cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') ORDER BY schema_name")
print('=== SCHEMAS ===')
for r in cur.fetchall():
    print(r[0])

# List tables in public schema
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name")
print('\n=== PUBLIC TABLES ===')
for r in cur.fetchall():
    print(r[0])

# Check columns and sample data for key tables
tables = ['solicitud_contratacion', 'instituciones_compradoras', 'contratos',
          'ofertas', 'adjudicaciones', 'carteles', 'recursos', 'aclaraciones',
          'ordenes_pedido', 'proveedores', 'codigos_productos']

for tbl in tables:
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
        (tbl,)
    )
    cols = [r[0] for r in cur.fetchall()]
    if cols:
        print(f'\n=== {tbl} ===')
        print(f'Columns: {cols}')
        cur.execute(f"SELECT COUNT(*) FROM public.{tbl}")
        count = cur.fetchone()[0]
        print(f'Row count: {count}')

        # Check for cedula columns
        cedula_cols = [c for c in cols if 'cedula' in c.lower() or 'institucion' in c.lower()]
        if cedula_cols:
            for cc in cedula_cols:
                cur.execute(f"SELECT DISTINCT {cc} FROM public.{tbl} LIMIT 20")
                vals = [r[0] for r in cur.fetchall()]
                print(f'  {cc} distinct values: {vals}')

# Check all schemas that start with sicop_
cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name LIKE 'sicop_%' ORDER BY schema_name")
print('\n=== SICOP SCHEMAS ===')
for r in cur.fetchall():
    print(r[0])

conn.close()
