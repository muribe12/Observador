"""Quick check of latest dates in sicop_3014042053 schema."""
import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Check tables
cur.execute("""SELECT table_name FROM information_schema.tables
               WHERE table_schema = 'sicop_3014042053' AND table_type = 'BASE TABLE'
               ORDER BY table_name""")
tables = cur.fetchall()
print("Tables in sicop_3014042053:")
for t in tables:
    cur.execute(f'SELECT COUNT(*) FROM sicop_3014042053."{t[0]}"')
    cnt = cur.fetchone()[0]
    print(f"  {t[0]}: {cnt} rows")

# Check latest dates
print("\nLatest dates:")
date_cols = [
    ('adjudicaciones', 'FECHA ADJ FIRME'),
    ('adjudicaciones', 'FECHA COMUNICACIÓN'),
    ('contratos', 'FECHA NOTIFICACIÓN'),
    ('ofertas', 'FECHA PRESENTA OFERTA'),
    ('ordenes_pedido', 'NO ORDEN PEDIDO'),
    ('aclaraciones', 'FECHA SOLICITUD'),
    ('recursos', 'FECHA PRESENTACIÓN RECURSO'),
]
for tbl, col in date_cols:
    try:
        cur.execute(f'SELECT MAX("{col}") FROM sicop_3014042053."{tbl}"')
        mx = cur.fetchone()[0]
        print(f"  {tbl}.{col}: {mx}")
    except Exception as e:
        conn.rollback()
        print(f"  {tbl}.{col}: error - {e}")

# Check pipeline_runs
try:
    cur.execute("SELECT run_timestamp, date_range, status FROM sicop_3014042053.pipeline_runs ORDER BY run_timestamp DESC LIMIT 3")
    print("\nPipeline runs:")
    for r in cur.fetchall():
        print(f"  {r}")
except Exception:
    conn.rollback()
    print("\n  No pipeline_runs table")

conn.close()
