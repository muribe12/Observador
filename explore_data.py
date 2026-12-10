"""Explore adjudicaciones data model for dashboard design"""
import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

for schema in ['sicop_3014042058', 'sicop_3014042053']:
    print(f'\n{"="*60}')
    print(f'{schema}')
    print(f'{"="*60}')
    for tbl in ['adjudicaciones', 'contratos', 'ordenes_pedido', 'detalle_pliego', 'proveedores']:
        cur.execute(f"""SELECT column_name FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s ORDER BY ordinal_position""",
            (schema, tbl))
        cols = [r[0] for r in cur.fetchall()]
        print(f'  {tbl}: {cols}')

# Sample data from both schemas
for schema in ['sicop_3014042058', 'sicop_3014042053']:
    print(f'\n--- SAMPLE adjudicaciones ({schema}) ---')
    cur.execute(f'SELECT * FROM {schema}.adjudicaciones LIMIT 3')
    cols = [d[0] for d in cur.description]
    print(f'  Cols: {cols}')
    for row in cur.fetchall():
        print(f'  {row}')

# Check ordenes_pedido for amounts
for schema in ['sicop_3014042058', 'sicop_3014042053']:
    print(f'\n--- SAMPLE ordenes_pedido ({schema}) ---')
    cur.execute(f'SELECT * FROM {schema}.ordenes_pedido LIMIT 3')
    cols = [d[0] for d in cur.description]
    print(f'  Cols: {cols}')
    for row in cur.fetchall():
        print(f'  {row}')

# Check contratos for linking
for schema in ['sicop_3014042058', 'sicop_3014042053']:
    print(f'\n--- SAMPLE contratos ({schema}) ---')
    cur.execute(f'SELECT * FROM {schema}.contratos LIMIT 3')
    cols = [d[0] for d in cur.description]
    print(f'  Cols: {cols}')
    for row in cur.fetchall():
        print(f'  {row}')

# Check detalle_pliego
for schema in ['sicop_3014042058', 'sicop_3014042053']:
    print(f'\n--- SAMPLE detalle_pliego ({schema}) ---')
    cur.execute(f'SELECT * FROM {schema}.detalle_pliego LIMIT 3')
    cols = [d[0] for d in cur.description]
    print(f'  Cols: {cols}')
    for row in cur.fetchall():
        print(f'  {row}')

# Check proveedores
print(f'\n--- SAMPLE proveedores (sicop_3014042058) ---')
cur.execute('SELECT * FROM sicop_3014042058.proveedores LIMIT 3')
cols = [d[0] for d in cur.description]
print(f'  Cols: {cols}')
for row in cur.fetchall():
    print(f'  {row}')

conn.close()
