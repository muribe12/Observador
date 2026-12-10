"""Parse UNSPSC catalog - codes are strings"""
import os
import pandas as pd

df = pd.read_excel("data/unspsc_catalog.xlsx")
print(f"Total rows: {len(df)}")

# Code is string type - filter for segment 92 and 90
seg92 = df[df['Code'].astype(str).str.startswith('92')]
print(f"\nSegment 92 entries: {len(seg92)}")
print(seg92.head(40)[['Code', 'Title']].to_string())

seg90 = df[df['Code'].astype(str).str.startswith('90')]
print(f"\nSegment 90 entries: {len(seg90)}")
print(seg90.head(20)[['Code', 'Title']].to_string())

# Now get our product codes and match
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()
cur.execute("""
    SELECT "CODIGO PRODUCTO", COUNT(*) as cnt,
           SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)) as total
    FROM sicop_3014042058.ordenes_pedido
    GROUP BY "CODIGO PRODUCTO"
    ORDER BY total DESC
    LIMIT 30
""")
top_products = cur.fetchall()
conn.close()

# Build code-to-title lookup from UNSPSC
code_map = dict(zip(df['Code'].astype(str), df['Title']))

print(f"\n{'='*80}")
print("MATCHING TOP 30 PRODUCT CODES TO UNSPSC DESCRIPTIONS:")
print(f"{'='*80}")
for code, cnt, total in top_products:
    code_str = str(code)
    # Try matching at different levels: 8-digit, 6-digit, 4-digit, 2-digit
    desc = None
    matched_at = None
    for level in [8, 6, 4, 2]:
        prefix = code_str[:level]
        if prefix in code_map:
            desc = code_map[prefix]
            matched_at = f"{level}-digit"
            break
    
    if desc:
        print(f"  {code}: {desc} [{matched_at}] ({cnt} orders, total={total:,.0f})")
    else:
        print(f"  {code}: NO MATCH ({cnt} orders, total={total:,.0f})")
