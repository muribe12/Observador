"""Get all unique product codes and try to look them up"""
import os
import psycopg2

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Get all unique product codes with their spend
cur.execute("""
    SELECT "CODIGO PRODUCTO", COUNT(*) as cnt,
           SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)) as total
    FROM sicop_3014042058.ordenes_pedido
    GROUP BY "CODIGO PRODUCTO"
    ORDER BY total DESC
""")

rows = cur.fetchall()
print(f"Total unique product codes: {len(rows)}")
print(f"\nAll product codes (8-digit UNSPSC prefix):")

# Extract unique 8-digit UNSPSC codes
unspsc_8 = {}
for code, cnt, total in rows:
    prefix = code[:8]
    if prefix not in unspsc_8:
        unspsc_8[prefix] = {"count": 0, "total": 0, "codes": []}
    unspsc_8[prefix]["count"] += cnt
    unspsc_8[prefix]["total"] += float(total)
    unspsc_8[prefix]["codes"].append(code)

print(f"Unique 8-digit UNSPSC codes: {len(unspsc_8)}")
for prefix, data in sorted(unspsc_8.items(), key=lambda x: -x[1]["total"]):
    seg = prefix[:2]
    fam = prefix[2:4]
    cls = prefix[4:6]
    comm = prefix[6:8]
    print(f"  {prefix} ({seg}.{fam}.{cls}.{comm}): {data['count']} orders, "
          f"total={data['total']:,.0f}, variants={data['codes']}")

conn.close()
