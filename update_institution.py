"""
Incremental update for an institution's SICOP data.
Downloads only recent data and merges with existing tables.

Usage:
    python update_institution.py 3014042053 "Municipalidad de Montes de Oca"
    python update_institution.py 3014042053 "Municipalidad de Montes de Oca" --start-date 01/05/2026
"""
import sys
import os
import time
import calendar
import zipfile
import io
import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path
from io import StringIO

import pandas as pd
import requests
import psycopg2

# ── Config ────────────────────────────────────────────────────────────────────
DB_HOST = 'localhost'
DB_PORT = 5432
DB_NAME = 'sicop_open_data'
DB_USER = 'postgres'
DB_PASS = os.environ['DB_PASSWORD']

SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
REQUEST_TIMEOUT = 600
MAX_RETRIES = 3
RETRY_DELAY = 20
REQUEST_DELAY = 5

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)

# ── SICOP API ─────────────────────────────────────────────────────────────────
ENDPOINTS = {
    'contratos':      (f"{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java",  'instCdC'),
    'ofertas':        (f"{SICOP_BASE}/CE_DA_O_CONTROLLER_CSV.java",  'instCdO'),
    'adjudicaciones': (f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java", 'instCdAF'),
    'ordenes_pedido': (f"{SICOP_BASE}/CE_DA_OP_CONTROLLER_CSV.java", 'instCdOP'),
    'aclaraciones':   (f"{SICOP_BASE}/CE_DA_A_CONTROLLER_CSV.java",  'instCdA'),
    'recursos':       (f"{SICOP_BASE}/CE_DA_R_CONTROLLER_CSV.java",  'instCdR'),
}

DATE_PARAMS = {
    'contratos':      ('bgnYmdC',  'endYmdC'),
    'ofertas':        ('bgnYmdO',  'endYmdO'),
    'adjudicaciones': ('bgnYmdAF', 'endYmdAF'),
    'ordenes_pedido': ('bgnYmdOP', 'endYmdOP'),
    'aclaraciones':   ('bgnYmdA',  'endYmdA'),
    'recursos':       ('bgnYmdR',  'endYmdR'),
}

# Unique key columns per table (for deduplication)
UNIQUE_KEYS = {
    'contratos':      ['Nro Sicop', 'Nro Procedimiento', 'Cédula Proveedor', 'Identificador', 'Secuencia'],
    'ofertas':        ['No Sicop', 'Número de procedimiento', 'Identificador', 'Cédula Proveedor'],
    'adjudicaciones': ['No Sicop', 'Número de procedimiento', 'No Acto'],
    'ordenes_pedido': ['Número Procedimiento', 'No Orden Pedido', 'Linea Orden Pedido'],
    'aclaraciones':   ['Número Cartel', 'No Cartel', 'Número Aclaración'],
    'recursos':       ['No Sicop', 'Número Procedimiento', 'No Recurso'],
    'detalle_pliego': ['Número Procedimiento', 'Número Línea'],
}

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})


def quarterly_chunks(start_str, end_str):
    start = datetime.strptime(start_str, '%d/%m/%Y')
    end = datetime.strptime(end_str, '%d/%m/%Y')
    chunks = []
    cur = start
    while cur < end:
        month = cur.month + 2
        year = cur.year + (month - 1) // 12
        month = ((month - 1) % 12) + 1
        day = calendar.monthrange(year, month)[1]
        quarter_end = min(datetime(year, month, day), end)
        chunks.append((cur.strftime('%d%m%Y'), quarter_end.strftime('%d%m%Y')))
        cur = quarter_end + timedelta(days=1)
    return chunks


def _two_step_download(url, params, name):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.post(url, data=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            fname = resp.text.strip()
            if not fname or not fname.endswith('.zip'):
                log.warning("  [%s] Bad response: %s", name, fname[:100])
                return None

            resp2 = session.get(url, params={'cmd': 'download', 'fileZipName': fname},
                                timeout=REQUEST_TIMEOUT)
            resp2.raise_for_status()
            if len(resp2.content) < 100:
                log.warning("  [%s] Empty download", name)
                return None

            zf = zipfile.ZipFile(io.BytesIO(resp2.content))
            for zname in zf.namelist():
                with zf.open(zname) as f:
                    content = f.read().decode('utf-8', errors='replace')
                    lines = content.split('\n')
                    if len(lines) < 3:
                        return None
                    csv_text = '\n'.join(lines[1:])
                    return pd.read_csv(StringIO(csv_text), sep=';', quotechar='"',
                                       on_bad_lines='skip', dtype=str)
        except Exception as ex:
            log.warning("  [%s] Attempt %d failed: %s", name, attempt, ex)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
    return None


def download_dataset(dataset, cedula, start_date, end_date):
    url, inst_param = ENDPOINTS[dataset]
    date_s, date_e = DATE_PARAMS[dataset]
    chunks = quarterly_chunks(start_date, end_date)
    log.info("  [%s] %d chunk(s)", dataset, len(chunks))

    frames = []
    for i, (s, e) in enumerate(chunks):
        log.info("  [%s] Chunk %d/%d: %s-%s", dataset, i + 1, len(chunks), s, e)
        params = {'cmd': 'create', date_s: s, date_e: e, inst_param: cedula}
        df = _two_step_download(url, params, dataset)
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(REQUEST_DELAY)

    if frames:
        combined = pd.concat(frames, ignore_index=True).drop_duplicates()
        log.info("  [%s] Downloaded: %d rows", dataset, len(combined))
        return combined
    log.warning("  [%s] No data returned", dataset)
    return None


def download_detalle_pliego(cedula, start_date, end_date):
    url = f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java"
    chunks = quarterly_chunks(start_date, end_date)
    log.info("  [detalle_pliego] %d chunk(s)", len(chunks))

    frames = []
    for i, (s, e) in enumerate(chunks):
        log.info("  [detalle_pliego] Chunk %d/%d: %s-%s", i + 1, len(chunks), s, e)
        params = {
            'cmd': 'create', 'bgnYmdDC': s, 'endYmdDC': e,
            'instNmDC': '', 'instCdDC': cedula,
            'instCartelNoDC': '', 'proceTypeDC': '',
        }
        df = _two_step_download(url, params, 'detalle_pliego')
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(3)

    if frames:
        combined = pd.concat(frames, ignore_index=True).drop_duplicates()
        log.info("  [detalle_pliego] Downloaded: %d rows", len(combined))
        return combined
    return None


def get_conn():
    return psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME,
                            user=DB_USER, password=DB_PASS)


def get_existing_data(conn, schema, table_name):
    """Read existing table into a DataFrame."""
    try:
        df = pd.read_sql(f'SELECT * FROM {schema}."{table_name}"', conn)
        return df
    except Exception:
        return None


def merge_and_load(conn, schema, table_name, new_df):
    """Merge new data with existing, deduplicate, and reload the table."""
    cur = conn.cursor()

    # Get existing data
    existing_df = get_existing_data(conn, schema, table_name)

    if existing_df is not None and not existing_df.empty:
        # Align columns
        for col in existing_df.columns:
            if col not in new_df.columns:
                new_df[col] = None
        for col in new_df.columns:
            if col not in existing_df.columns:
                existing_df[col] = None

        # Combine and deduplicate
        combined = pd.concat([existing_df, new_df], ignore_index=True)

        # Use unique keys if available
        key_cols = UNIQUE_KEYS.get(table_name)
        if key_cols:
            # Only use key columns that exist in both
            valid_keys = [k for k in key_cols if k in combined.columns]
            if valid_keys:
                combined = combined.drop_duplicates(subset=valid_keys, keep='last')
            else:
                combined = combined.drop_duplicates(keep='last')
        else:
            combined = combined.drop_duplicates(keep='last')

        new_rows = len(combined) - len(existing_df)
        log.info("  %s: %d existing + %d new downloaded -> %d after dedup (%+d)",
                 table_name, len(existing_df), len(new_df), len(combined), new_rows)
    else:
        combined = new_df.drop_duplicates()
        log.info("  %s: %d new rows (no existing data)", table_name, len(combined))

    # Reload table
    cols_sql = ', '.join(f'"{c}" TEXT' for c in combined.columns)
    cur.execute(f'DROP TABLE IF EXISTS {schema}."{table_name}"')
    cur.execute(f'CREATE TABLE {schema}."{table_name}" ({cols_sql})')
    buf = StringIO()
    combined.to_csv(buf, index=False, header=False, sep='\t', na_rep='')
    buf.seek(0)
    cols_list = ', '.join(f'"{c}"' for c in combined.columns)
    cur.copy_expert(
        f'COPY {schema}."{table_name}" ({cols_list}) FROM STDIN WITH (FORMAT CSV, DELIMITER E\'\\t\')',
        buf,
    )
    conn.commit()
    return len(combined)


def rebuild_fact_table(conn, schema, cedula, datasets):
    """Rebuild the fact_procurement table from current data."""
    cur = conn.cursor()
    FACT = f"{schema}.fact_procurement"

    COLUMN_MAP = {
        "contratos": {
            "Nro Sicop": "nro_sicop", "Nro Procedimiento": "nro_procedimiento",
            "Cédula Proveedor": "cedula_proveedor", "Identificador": "identificador",
            "Secuencia": "secuencia", "Nro Contrato": "nro_contrato",
            "Ident Contrato Padre": "ident_contrato_padre",
            "Contrato Modificado": "contrato_modificado",
            "Tipo Modificacion": "tipo_modificacion",
            "Fecha Notificación": "fecha_notificacion",
            "Tipo Autorización": "tipo_autorizacion",
            "Vigencia Contrato": "vigencia_contrato", "Unidad Vigencia": "unidad_vigencia",
        },
        "ofertas": {
            "No Sicop": "nro_sicop", "Número de procedimiento": "nro_procedimiento",
            "Cédula Proveedor": "cedula_proveedor", "Identificador": "identificador",
            "Fecha Presenta Oferta": "fecha_presenta_oferta", "Tipo Oferta": "tipo_oferta",
            "Id Consorcio": "id_consorcio", "Elegible": "elegible", "Estado": "estado",
        },
        "adjudicaciones": {
            "No Sicop": "nro_sicop", "Número de procedimiento": "nro_procedimiento",
            "No Acto": "no_acto", "Fecha Comunicación": "fecha_comunicacion",
            "Fecha Adj Firme": "fecha_adj_firme", "Permite Recursos": "permite_recursos",
            "Fecha Maxima Recursos": "fecha_maxima_recursos", "Desierto": "desierto",
        },
        "ordenes_pedido": {
            "Número Procedimiento": "nro_procedimiento", "Identificador": "identificador",
            "Secuencia": "secuencia", "No Contrato": "nro_contrato",
            "No Orden": "no_orden", "No Orden Pedido": "no_orden_pedido",
            "Linea Orden Pedido": "linea_orden_pedido", "Codigo Producto": "codigo_producto",
            "Cantidad Contratada": "cantidad_contratada", "Precio Unitario": "precio_unitario",
            "Tipo Moneda": "tipo_moneda", "Descuento": "descuento", "IVA": "iva",
            "Otros Impuestos": "otros_impuestos", "Acarreos": "acarreos",
            "Monto Orden Pedido": "monto_orden_pedido", "Tipo Cambio CRC": "tipo_cambio_crc",
        },
        "aclaraciones": {
            "Número Cartel": "nro_sicop", "No Cartel": "nro_procedimiento",
            "Cédula Empresa Proveedora": "cedula_proveedor", "Título": "titulo",
            "Fecha Solicitud": "fecha_solicitud", "Número Aclaración": "numero_aclaracion",
            "Solicitante": "solicitante", "Estado Respuesta": "estado_respuesta",
            "Número Repuesta": "numero_respuesta", "Fecha Respuesta": "fecha_respuesta",
        },
        "recursos": {
            "No Sicop": "nro_sicop", "Número Procedimiento": "nro_procedimiento",
            "Cédula Proveedor": "cedula_proveedor", "No Acto": "no_acto",
            "No Recurso": "no_recurso", "Asunto": "asunto",
            "Tipo Recurso": "tipo_recurso", "Resultado": "resultado",
            "Causa Resultado": "causa_resultado",
            "Fecha Presentación Recurso": "fecha_presentacion_recurso",
        },
    }

    all_cols = []
    seen = set()
    for key in ["nro_sicop", "nro_procedimiento", "cedula_proveedor", "identificador"]:
        all_cols.append(key)
        seen.add(key)
    for tbl_map in COLUMN_MAP.values():
        for tgt in tbl_map.values():
            if tgt not in seen:
                all_cols.append(tgt)
                seen.add(tgt)

    cur.execute(f"DROP TABLE IF EXISTS {FACT}")
    col_defs = "source_table TEXT NOT NULL,\n" + ",\n".join(f"{c} TEXT" for c in all_cols)
    cur.execute(f"CREATE TABLE {FACT} ({col_defs})")
    conn.commit()

    total_fact = 0
    for tbl, col_map in COLUMN_MAP.items():
        if tbl not in datasets:
            continue
        select_parts = [f"'{tbl}' AS source_table"]
        for target in all_cols:
            source = None
            for src, tgt in col_map.items():
                if tgt == target:
                    source = src
                    break
            select_parts.append(f'"{source}" AS {target}' if source else f"NULL AS {target}")
        try:
            cur.execute(f"INSERT INTO {FACT} SELECT {', '.join(select_parts)} FROM {schema}.\"{tbl}\"")
            total_fact += cur.rowcount
            log.info("  fact_procurement <- %s: %d rows", tbl, cur.rowcount)
        except Exception as e:
            conn.rollback()
            log.warning("  fact_procurement <- %s: error - %s", tbl, e)
    conn.commit()

    for col in ["nro_sicop", "nro_procedimiento", "cedula_proveedor", "source_table"]:
        try:
            cur.execute(f'CREATE INDEX idx_fact_{cedula}_{col} ON {FACT} ("{col}")')
        except Exception:
            conn.rollback()
    conn.commit()
    log.info("  fact_procurement: %d total rows", total_fact)
    return total_fact


def main():
    parser = argparse.ArgumentParser(description='Incremental SICOP data update')
    parser.add_argument('cedula', nargs='?', default='3014042053',
                        help='Institution cedula juridica')
    parser.add_argument('nombre', nargs='?', default='Municipalidad de Montes de Oca',
                        help='Institution name')
    parser.add_argument('--start-date', default=None,
                        help='Start date DD/MM/YYYY (default: 30 days ago)')
    parser.add_argument('--end-date', default=None,
                        help='End date DD/MM/YYYY (default: today)')
    args = parser.parse_args()

    cedula = args.cedula
    nombre = args.nombre
    schema = f"sicop_{cedula}"
    end_date = args.end_date or datetime.now().strftime('%d/%m/%Y')

    # Default: fetch last 30 days (with overlap for safety)
    if args.start_date:
        start_date = args.start_date
    else:
        start_date = (datetime.now() - timedelta(days=30)).strftime('%d/%m/%Y')

    t0 = time.time()
    log.info("=" * 80)
    log.info("INCREMENTAL UPDATE: %s (cedula %s)", nombre, cedula)
    log.info("Schema: %s | Fetching: %s - %s", schema, start_date, end_date)
    log.info("=" * 80)

    # Establish SICOP session
    session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
                timeout=30)

    # Verify schema exists
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name = %s", (schema,))
    if not cur.fetchone():
        log.error("Schema %s does not exist. Run run_institution.py first for a full load.", schema)
        conn.close()
        return

    # ── Download recent data ──────────────────────────────────────────────
    datasets_updated = []
    for name in ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido',
                  'aclaraciones', 'recursos']:
        log.info("DOWNLOADING: %s", name)
        df = download_dataset(name, cedula, start_date, end_date)
        if df is not None:
            merge_and_load(conn, schema, name, df)
            datasets_updated.append(name)
        else:
            log.info("  %s: no new data in this period", name)
            # Still count as present for fact table rebuild
            cur.execute(f"""SELECT EXISTS(SELECT 1 FROM information_schema.tables
                           WHERE table_schema='{schema}' AND table_name='{name}')""")
            if cur.fetchone()[0]:
                datasets_updated.append(name)

    # ── Download detalle_pliego ───────────────────────────────────────────
    log.info("DOWNLOADING: detalle_pliego")
    dp = download_detalle_pliego(cedula, start_date, end_date)
    if dp is not None:
        merge_and_load(conn, schema, 'detalle_pliego', dp)
        datasets_updated.append('detalle_pliego')
    else:
        cur.execute(f"""SELECT EXISTS(SELECT 1 FROM information_schema.tables
                       WHERE table_schema='{schema}' AND table_name='detalle_pliego')""")
        if cur.fetchone()[0]:
            datasets_updated.append('detalle_pliego')

    # ── Rebuild fact table ────────────────────────────────────────────────
    log.info("REBUILDING FACT TABLE")
    rebuild_fact_table(conn, schema, cedula, datasets_updated)

    # ── Recreate indexes ──────────────────────────────────────────────────
    log.info("RECREATING INDEXES")
    index_defs = [
        ('contratos',      'Nro Procedimiento'),
        ('ofertas',        'Número de procedimiento'),
        ('adjudicaciones', 'Número de procedimiento'),
        ('ordenes_pedido', 'Número Procedimiento'),
        ('ordenes_pedido', 'Codigo Producto'),
        ('aclaraciones',   'No Cartel'),
        ('recursos',       'Número Procedimiento'),
    ]
    conn.autocommit = True
    cur = conn.cursor()
    for tbl, col in index_defs:
        if tbl in datasets_updated:
            idx = f"idx_{cedula}_{tbl}_{col[:20].replace(' ', '_').lower()}"
            try:
                cur.execute(f'CREATE INDEX IF NOT EXISTS "{idx}" ON {schema}."{tbl}" ("{col}")')
            except Exception as e:
                log.warning("  Index %s: %s", idx, e)

    if 'detalle_pliego' in datasets_updated:
        try:
            cur.execute(f'CREATE INDEX IF NOT EXISTS idx_{cedula}_dp_proc ON {schema}.detalle_pliego ("Número Procedimiento")')
        except Exception:
            pass

    # ── Validation ────────────────────────────────────────────────────────
    duration = time.time() - t0
    log.info("=" * 80)
    log.info("UPDATE SUMMARY")
    log.info("=" * 80)
    total = 0
    cur.execute(f"""SELECT table_name FROM information_schema.tables
                    WHERE table_schema = '{schema}' AND table_type = 'BASE TABLE'
                    ORDER BY table_name""")
    for (tbl,) in cur.fetchall():
        cur.execute(f'SELECT COUNT(*) FROM {schema}."{tbl}"')
        cnt = cur.fetchone()[0]
        total += cnt
        log.info("  %s.%-30s %8d rows", schema, tbl, cnt)
    log.info("  %-42s %8d rows", "TOTAL", total)
    log.info("  Duration: %.1f seconds (%.1f minutes)", duration, duration / 60)
    log.info("  Status: SUCCESS")
    log.info("=" * 80)

    conn.close()


if __name__ == '__main__':
    main()
