import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Check public.codigos_productos
cur.execute("""SELECT column_name FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='codigos_productos' ORDER BY ordinal_position""")
print("public.codigos_productos columns:")
for r in cur.fetchall():
    print(f"  {r[0]}")

cur.execute("SELECT * FROM public.codigos_productos LIMIT 5")
print("\nSample rows:")
for r in cur.fetchall():
    print(f"  {r}")

cur.execute("SELECT COUNT(*) FROM public.codigos_productos")
print(f"\nTotal rows: {cur.fetchone()[0]}")

# Check if our product codes match
cur.execute("""
    SELECT o."CODIGO PRODUCTO", cp.descripcion
    FROM sicop_3014042058.ordenes_pedido o
    LEFT JOIN public.codigos_productos cp ON o."CODIGO PRODUCTO" = cp.nro_codigo
    WHERE cp.descripcion IS NOT NULL
    LIMIT 10
""")
matches = cur.fetchall()
print(f"\nMatched products (sample):")
for r in matches:
    print(f"  {r[0]} -> {r[1]}")

cur.execute("""
    SELECT COUNT(DISTINCT o."CODIGO PRODUCTO") as total_codes,
           COUNT(DISTINCT CASE WHEN cp.nro_codigo IS NOT NULL THEN o."CODIGO PRODUCTO" END) as matched
    FROM sicop_3014042058.ordenes_pedido o
    LEFT JOIN public.codigos_productos cp ON o."CODIGO PRODUCTO" = cp.nro_codigo
""")
r = cur.fetchone()
print(f"\nMatch rate: {r[1]}/{r[0]} product codes found in catalog")

# Also check dim_producto
cur.execute("""SELECT column_name FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='dim_producto' ORDER BY ordinal_position""")
cols = [r[0] for r in cur.fetchall()]
print(f"\npublic.dim_producto columns: {cols}")

if cols:
    cur.execute("SELECT * FROM public.dim_producto LIMIT 5")
    for r in cur.fetchall():
        print(f"  {r}")

conn.close()
