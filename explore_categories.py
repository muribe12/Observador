import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

for schema in ['sicop_3014042058', 'sicop_3014042053']:
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema=%s AND table_name='detalle_pliego'", (schema,))
    cols = [r[0] for r in cur.fetchall()]
    desc_col = [c for c in cols if 'descripci' in c.lower()][0]

    cur.execute(f'SELECT DISTINCT "{desc_col}" FROM {schema}.detalle_pliego ORDER BY 1')
    descs = [r[0] for r in cur.fetchall() if r[0]]
    print(f"=== {schema} ({len(descs)} unique descriptions) ===")
    for d in descs[:80]:
        clean = d.replace('\xa0', ' ').strip()[:130]
        print(f"  {clean}")
    print()

conn.close()
