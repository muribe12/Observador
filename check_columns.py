"""Check column names and latest dates in sicop_3014042053."""
import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

for tbl in ['adjudicaciones', 'contratos', 'ofertas', 'ordenes_pedido', 'aclaraciones', 'recursos']:
    cur.execute(f"""SELECT column_name FROM information_schema.columns
                    WHERE table_schema='sicop_3014042053' AND table_name='{tbl}'
                    ORDER BY ordinal_position""")
    cols = [r[0] for r in cur.fetchall()]
    print(f"\n{tbl}: {cols}")
    # Find date-like columns
    date_cols = [c for c in cols if 'fecha' in c.lower() or 'date' in c.lower()]
    for dc in date_cols:
        try:
            cur.execute(f'SELECT MAX("{dc}") FROM sicop_3014042053."{tbl}"')
            mx = cur.fetchone()[0]
            print(f"  MAX({dc}): {mx}")
        except:
            conn.rollback()

# Also check pipeline_runs existence
cur.execute("""SELECT table_name FROM information_schema.tables
               WHERE table_schema='sicop_3014042053' ORDER BY table_name""")
print(f"\nAll tables: {[r[0] for r in cur.fetchall()]}")

conn.close()
