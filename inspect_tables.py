import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

tables = ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido', 'aclaraciones', 'recursos']

for tbl in tables:
    cur.execute(f"""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'sicop_3014042058' AND table_name = '{tbl}'
        ORDER BY ordinal_position
    """)
    cols = [r[0] for r in cur.fetchall()]
    print(f"\n{tbl} ({len(cols)} cols):")
    for c in cols:
        print(f"  {c}")
    
    # Show 2 sample rows
    cur.execute(f'SELECT * FROM sicop_3014042058."{tbl}" LIMIT 2')
    rows = cur.fetchall()
    for row in rows:
        print(f"  SAMPLE: {row}")

conn.close()
