"""Proveedores with many adjudicaciones and minor amounts - Montes de Oca"""
import os
import psycopg2
import pandas as pd

conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])

sql = """
WITH op_crc AS (
    SELECT
        o."No Contrato",
        o."Número Procedimiento",
        o."Monto Orden Pedido"::numeric AS monto,
        CASE
            WHEN UPPER(o."Tipo Moneda") = 'CRC'
                THEN o."Monto Orden Pedido"::numeric
            ELSE o."Monto Orden Pedido"::numeric
                 * NULLIF(o."Tipo Cambio CRC"::numeric, 0)
        END AS monto_crc
    FROM sicop_3014042053.ordenes_pedido o
    WHERE o."Monto Orden Pedido" IS NOT NULL
      AND o."Monto Orden Pedido" ~ '^[0-9]'
),
con_prov AS (
    SELECT DISTINCT
        c."Nro Contrato",
        c."Nro Procedimiento",
        c."Cédula Proveedor",
        p."Nombre Proveedor"
    FROM sicop_3014042053.contratos c
    LEFT JOIN sicop_3014042053.proveedores p
        ON c."Cédula Proveedor" = p."Cédula Proveedor"
),
proveedor_procs AS (
    SELECT
        cp."Cédula Proveedor",
        cp."Nombre Proveedor",
        cp."Nro Procedimiento",
        SUM(oc.monto_crc) AS monto_proc
    FROM con_prov cp
    JOIN op_crc oc ON cp."Nro Contrato" = oc."No Contrato"
    GROUP BY cp."Cédula Proveedor", cp."Nombre Proveedor", cp."Nro Procedimiento"
)
SELECT
    "Cédula Proveedor"          AS cedula,
    "Nombre Proveedor"          AS proveedor,
    COUNT(DISTINCT "Nro Procedimiento") AS procedimientos,
    SUM(monto_proc)             AS monto_total,
    AVG(monto_proc)             AS monto_promedio,
    MIN(monto_proc)             AS monto_min,
    MAX(monto_proc)             AS monto_max
FROM proveedor_procs
GROUP BY "Cédula Proveedor", "Nombre Proveedor"
HAVING COUNT(DISTINCT "Nro Procedimiento") >= 2
ORDER BY COUNT(DISTINCT "Nro Procedimiento") DESC, AVG(monto_proc) ASC
"""

df = pd.read_sql(sql, conn)
conn.close()

pd.set_option('display.max_rows', 100)
pd.set_option('display.max_colwidth', 50)
pd.set_option('display.float_format', lambda x: f'{x:,.0f}')
pd.set_option('display.width', 220)

print(f"Proveedores con 2+ procedimientos — Municipalidad de Montes de Oca")
print(f"Total: {len(df)} proveedores")
print(f"{'='*180}")
print()

df.columns = ['Cédula', 'Proveedor', '#Proc', 'Monto Total (₡)', 'Monto Prom (₡)', 'Monto Mín (₡)', 'Monto Máx (₡)']
print(df.to_string(index=False))
