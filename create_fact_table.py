"""
Create a unified fact table (fact_procurement) combining all records
from all tables in sicop_3014042058 with normalized key columns.
"""
import os
import psycopg2

SCHEMA = "sicop_3014042058"
FACT_TABLE = f"{SCHEMA}.fact_procurement"

# Column mappings: normalize key columns across tables
# Format: (source_col_in_table, target_col_in_fact)
COLUMN_MAP = {
    "contratos": {
        "NRO SICOP": "nro_sicop",
        "NRO PROCEDIMIENTO": "nro_procedimiento",
        "CÉDULA PROVEEDOR": "cedula_proveedor",
        "IDENTIFICADOR": "identificador",
        "SECUENCIA": "secuencia",
        "NRO CONTRATO": "nro_contrato",
        "IDENT CONTRATO PADRE": "ident_contrato_padre",
        "CONTRATO MODIFICADO": "contrato_modificado",
        "TIPO MODIFICACION": "tipo_modificacion",
        "FECHA NOTIFICACIÓN": "fecha_notificacion",
        "TIPO AUTORIZACIÓN": "tipo_autorizacion",
        "VIGENCIA CONTRATO": "vigencia_contrato",
        "UNIDAD VIGENCIA": "unidad_vigencia",
    },
    "ofertas": {
        "NO SICOP": "nro_sicop",
        "NÚMERO DE PROCEDIMIENTO": "nro_procedimiento",
        "CÉDULA PROVEEDOR": "cedula_proveedor",
        "IDENTIFICADOR": "identificador",
        "FECHA PRESENTA OFERTA": "fecha_presenta_oferta",
        "TIPO OFERTA": "tipo_oferta",
        "ID CONSORCIO": "id_consorcio",
        "ELEGIBLE": "elegible",
        "ESTADO": "estado",
    },
    "adjudicaciones": {
        "NO SICOP": "nro_sicop",
        "NÚMERO DE PROCEDIMIENTO": "nro_procedimiento",
        "NO ACTO": "no_acto",
        "FECHA COMUNICACIÓN": "fecha_comunicacion",
        "FECHA ADJ FIRME": "fecha_adj_firme",
        "PERMITE RECURSOS": "permite_recursos",
        "FECHA MAXIMA RECURSOS": "fecha_maxima_recursos",
        "DESIERTO": "desierto",
    },
    "ordenes_pedido": {
        "NÚMERO PROCEDIMIENTO": "nro_procedimiento",
        "IDENTIFICADOR": "identificador",
        "SECUENCIA": "secuencia",
        "NO CONTRATO": "nro_contrato",
        "NO ORDEN": "no_orden",
        "NO ORDEN PEDIDO": "no_orden_pedido",
        "LINEA ORDEN PEDIDO": "linea_orden_pedido",
        "CODIGO PRODUCTO": "codigo_producto",
        "CANTIDAD CONTRATADA": "cantidad_contratada",
        "PRECIO UNITARIO": "precio_unitario",
        "TIPO MONEDA": "tipo_moneda",
        "DESCUENTO": "descuento",
        "IVA": "iva",
        "OTROS IMPUESTOS": "otros_impuestos",
        "ACARREOS": "acarreos",
        "MONTO ORDEN PEDIDO": "monto_orden_pedido",
        "TIPO CAMBIO CRC": "tipo_cambio_crc",
    },
    "aclaraciones": {
        "NÚMERO CARTEL": "nro_sicop",
        "NO CARTEL": "nro_procedimiento",
        "CÉDULA EMPRESA PROVEEDORA": "cedula_proveedor",
        "TÍTULO": "titulo",
        "FECHA SOLICITUD": "fecha_solicitud",
        "NÚMERO ACLARACIÓN": "numero_aclaracion",
        "SOLICITANTE": "solicitante",
        "ESTADO RESPUESTA": "estado_respuesta",
        "NÚMERO REPUESTA": "numero_respuesta",
        "FECHA RESPUESTA": "fecha_respuesta",
    },
    "recursos": {
        "NO SICOP": "nro_sicop",
        "NÚMERO PROCEDIMIENTO": "nro_procedimiento",
        "CÉDULA PROVEEDOR": "cedula_proveedor",
        "NO ACTO": "no_acto",
        "NO RECURSO": "no_recurso",
        "ASUNTO": "asunto",
        "TIPO RECURSO": "tipo_recurso",
        "RESULTADO": "resultado",
        "CAUSA RESULTADO": "causa_resultado",
        "FECHA PRESENTACIÓN RECURSO": "fecha_presentacion_recurso",
    },
}

# Collect all target columns in order
all_target_cols = []
seen = set()
# Key columns first
for key_col in ["nro_sicop", "nro_procedimiento", "cedula_proveedor", "identificador"]:
    all_target_cols.append(key_col)
    seen.add(key_col)

# Then remaining columns by table order
for tbl in ["contratos", "ofertas", "adjudicaciones", "ordenes_pedido", "aclaraciones", "recursos"]:
    for target in COLUMN_MAP[tbl].values():
        if target not in seen:
            all_target_cols.append(target)
            seen.add(target)

print(f"Fact table will have {len(all_target_cols) + 1} columns (including source_table)")
print(f"Columns: source_table, {', '.join(all_target_cols)}")

# Connect and build
conn = psycopg2.connect(host='localhost', port=5432, database='sicop_open_data',
                        user='postgres', password=os.environ['DB_PASSWORD'])
conn.autocommit = False
cur = conn.cursor()

try:
    # Drop existing fact table
    cur.execute(f"DROP TABLE IF EXISTS {FACT_TABLE}")

    # Create fact table
    col_defs = "    source_table TEXT NOT NULL,\n"
    col_defs += ",\n".join(f"    {col} TEXT" for col in all_target_cols)
    create_sql = f"CREATE TABLE {FACT_TABLE} (\n{col_defs}\n)"
    cur.execute(create_sql)
    print(f"\nCreated {FACT_TABLE}")

    # Insert from each source table
    total = 0
    for tbl, col_map in COLUMN_MAP.items():
        # Build SELECT: for each target column, pick source column or NULL
        select_parts = [f"'{tbl}' AS source_table"]
        for target_col in all_target_cols:
            # Find which source column maps to this target
            source_col = None
            for src, tgt in col_map.items():
                if tgt == target_col:
                    source_col = src
                    break
            if source_col:
                select_parts.append(f'"{source_col}" AS {target_col}')
            else:
                select_parts.append(f"NULL AS {target_col}")

        insert_sql = f"""
            INSERT INTO {FACT_TABLE}
            SELECT {', '.join(select_parts)}
            FROM {SCHEMA}."{tbl}"
        """
        cur.execute(insert_sql)
        count = cur.rowcount
        total += count
        print(f"  {tbl}: {count:,} rows inserted")

    conn.commit()
    print(f"\nTotal: {total:,} rows in {FACT_TABLE}")

    # Create indexes on key columns
    for col in ["nro_sicop", "nro_procedimiento", "cedula_proveedor", "source_table"]:
        idx_name = f"idx_fact_procurement_{col}"
        cur.execute(f'CREATE INDEX {idx_name} ON {FACT_TABLE} ("{col}")')
        print(f"  Index: {idx_name}")
    conn.commit()

    # Validate
    cur.execute(f"SELECT source_table, COUNT(*) FROM {FACT_TABLE} GROUP BY source_table ORDER BY COUNT(*) DESC")
    print(f"\nValidation:")
    for row in cur.fetchall():
        print(f"  {row[0]:20s} {row[1]:>8,} rows")

    cur.execute(f"SELECT COUNT(*) FROM {FACT_TABLE}")
    print(f"  {'TOTAL':20s} {cur.fetchone()[0]:>8,} rows")

    print(f"\nFact table created successfully!")

except Exception as e:
    conn.rollback()
    print(f"ERROR: {e}")
    raise
finally:
    conn.close()
