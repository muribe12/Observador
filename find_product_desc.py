"""Check if any schema has real product descriptions, and try solicitudes endpoint"""
import os
import psycopg2
import requests
import json

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Check sicop_traduccion for product-related tables/columns
cur.execute("""
    SELECT table_name, column_name FROM information_schema.columns
    WHERE table_schema = 'sicop_traduccion'
    AND (LOWER(column_name) LIKE '%produc%' OR LOWER(column_name) LIKE '%descri%'
         OR LOWER(column_name) LIKE '%objeto%' OR LOWER(column_name) LIKE '%partida%')
    ORDER BY table_name, ordinal_position
""")
print("sicop_traduccion product/description columns:")
for r in cur.fetchall():
    print(f"  {r[0]}.{r[1]}")

# Check all schemas for any table that might have product descriptions
for schema in ['sicop_traduccion', 'sicop_master', 'sicop_3014042053']:
    cur.execute(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = '{schema}' AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """)
    tables = [r[0] for r in cur.fetchall()]
    print(f"\n{schema} tables: {tables}")
    
    # Check for any solicitudes or product tables
    for tbl in tables:
        if any(k in tbl.lower() for k in ['solic', 'produc', 'catalog', 'detall', 'pliego', 'linea']):
            cur.execute(f"""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = '{schema}' AND table_name = '{tbl}'
                ORDER BY ordinal_position
            """)
            cols = [r[0] for r in cur.fetchall()]
            cur.execute(f"SELECT COUNT(*) FROM {schema}.\"{tbl}\"")
            cnt = cur.fetchone()[0]
            print(f"  {tbl} ({cnt} rows): {cols}")
            if cnt > 0:
                cur.execute(f'SELECT * FROM {schema}."{tbl}" LIMIT 2')
                for row in cur.fetchall():
                    print(f"    SAMPLE: {row[:8]}...")

conn.close()

# Also try the SICOP solicitudes JSON endpoint (header level, might have descriptions)
print(f"\n{'='*60}")
print("Trying SICOP solicitudes JSON endpoint (header-level)...")
session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0"})
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

# Try solicitudes header with the two-step process
resp = session.post(BASE, data={
    "cmd": "create",
    "call": "CE_DA_SC_CONTROLLER_JSON.java",
    "startDt": "01/01/2025",
    "endDt": "01/02/2025",
    "instCd": "3014042058",
}, timeout=120)
text = resp.text.strip()
print(f"Status: {resp.status_code}, Response: {text[:300]}")

if text.endswith(".zip") or text.endswith(".json"):
    resp2 = session.get(BASE, params={"cmd": "download", "fileZipName": text}, timeout=120)
    print(f"Download: {resp2.status_code}, Size: {len(resp2.content)}")
    if len(resp2.content) > 0:
        print(f"Content: {resp2.text[:500]}")
