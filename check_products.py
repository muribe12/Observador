import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Check all columns in ordenes_pedido for any description field
cur.execute("""
    SELECT column_name FROM information_schema.columns
    WHERE table_schema = 'sicop_3014042058' AND table_name = 'ordenes_pedido'
    ORDER BY ordinal_position
""")
print("ordenes_pedido columns:")
for r in cur.fetchall():
    print(f"  {r[0]}")

# Check all columns in all tables for anything with "product" or "descrip"
for tbl in ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido', 'aclaraciones', 'recursos', 'fact_procurement']:
    cur.execute(f"""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'sicop_3014042058' AND table_name = '{tbl}'
        AND (LOWER(column_name) LIKE '%descri%' OR LOWER(column_name) LIKE '%produc%' 
             OR LOWER(column_name) LIKE '%nombre%' OR LOWER(column_name) LIKE '%titulo%'
             OR LOWER(column_name) LIKE '%linea%' OR LOWER(column_name) LIKE '%partida%')
    """)
    rows = cur.fetchall()
    if rows:
        print(f"\n{tbl} product/description columns:")
        for r in rows:
            print(f"  {r[0]}")

# Show sample CODIGO PRODUCTO values and see if there's a pattern
cur.execute("""
    SELECT "CODIGO PRODUCTO", COUNT(*), SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)) as total
    FROM sicop_3014042058.ordenes_pedido
    GROUP BY "CODIGO PRODUCTO"
    ORDER BY total DESC
    LIMIT 20
""")
print("\nTop 20 CODIGO PRODUCTO by spend:")
for r in cur.fetchall():
    print(f"  {r[0]}: {r[1]} orders, total={r[2]:,.2f}")

# Check if there's a product catalog in any other schema
cur.execute("""
    SELECT table_schema, table_name, column_name 
    FROM information_schema.columns
    WHERE LOWER(column_name) LIKE '%descripcion%' OR LOWER(column_name) LIKE '%description%'
    ORDER BY table_schema, table_name
""")
print("\nColumns with 'descripcion' across all schemas:")
for r in cur.fetchall():
    print(f"  {r[0]}.{r[1]}.{r[2]}")

conn.close()
