import os
import psycopg2
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data', user='postgres', password=os.environ['DB_PASSWORD'])
cur = conn.cursor()

# Check product codes distribution (first 2 digits = UNSPSC segment)
cur.execute("""
    SELECT LEFT("CODIGO PRODUCTO", 2) as segmento, COUNT(*) as cnt, 
           SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)) as total_monto,
           MIN("TIPO MONEDA") as moneda
    FROM sicop_3014042058.ordenes_pedido
    GROUP BY LEFT("CODIGO PRODUCTO", 2)
    ORDER BY total_monto DESC NULLS LAST
""")
print("PRODUCT CODE SEGMENTS (first 2 digits):")
for r in cur.fetchall():
    print(f"  {r[0]}: {r[1]:>5} orders, monto={r[2]:>15,.2f}, moneda={r[3]}")

# Check currency distribution
print("\nCURRENCY DISTRIBUTION:")
cur.execute("""
    SELECT "TIPO MONEDA", COUNT(*), 
           SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)),
           AVG(CAST("TIPO CAMBIO CRC" AS NUMERIC))
    FROM sicop_3014042058.ordenes_pedido
    GROUP BY "TIPO MONEDA"
""")
for r in cur.fetchall():
    print(f"  {r[0]}: {r[1]} orders, total={r[2]:,.2f}, avg_cambio={r[3]:.2f}")

# Check how many ordenes join to contratos
cur.execute("""
    SELECT COUNT(*) FROM sicop_3014042058.ordenes_pedido o
    LEFT JOIN sicop_3014042058.contratos c ON o."NO CONTRATO" = c."NRO CONTRATO"
    WHERE c."NRO CONTRATO" IS NULL
""")
print(f"\nOrdenes without matching contrato: {cur.fetchone()[0]}")

# Check open adjudicaciones
cur.execute("""
    SELECT "DESIERTO", "PERMITE RECURSOS", COUNT(*)
    FROM sicop_3014042058.adjudicaciones
    GROUP BY "DESIERTO", "PERMITE RECURSOS"
""")
print("\nADJUDICACIONES STATUS:")
for r in cur.fetchall():
    print(f"  DESIERTO={r[0]}, PERMITE_RECURSOS={r[1]}: {r[2]}")

# Check empty FECHA ADJ FIRME
cur.execute("""
    SELECT COUNT(*) FROM sicop_3014042058.adjudicaciones
    WHERE "FECHA ADJ FIRME" IS NULL OR "FECHA ADJ FIRME" = ''
""")
print(f"\nAdjudicaciones without firm date: {cur.fetchone()[0]}")

# Check dates range in contratos
cur.execute("""
    SELECT MIN("FECHA NOTIFICACIÓN"), MAX("FECHA NOTIFICACIÓN")
    FROM sicop_3014042058.contratos
    WHERE "FECHA NOTIFICACIÓN" IS NOT NULL AND "FECHA NOTIFICACIÓN" != ''
""")
r = cur.fetchone()
print(f"\nContratos date range: {r[0]} to {r[1]}")

# Check proveedores
cur.execute("""
    SELECT "CÉDULA PROVEEDOR", COUNT(*), SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC))
    FROM sicop_3014042058.ordenes_pedido o
    LEFT JOIN sicop_3014042058.contratos c ON o."NO CONTRATO" = c."NRO CONTRATO"
    WHERE c."CÉDULA PROVEEDOR" IS NOT NULL
    GROUP BY "CÉDULA PROVEEDOR"
    ORDER BY SUM(CAST("MONTO ORDEN PEDIDO" AS NUMERIC)) DESC
    LIMIT 10
""")
print("\nTOP 10 PROVEEDORES BY SPEND:")
for r in cur.fetchall():
    print(f"  {r[0]}: {r[1]} orders, monto={r[2]:,.2f}")

conn.close()
