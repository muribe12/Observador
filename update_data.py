"""
Incremental SICOP data update — downloads last 3 months and merges with DB.
Usage: python update_data.py
"""
import sys
import os
import time
import calendar
import zipfile
import io
import logging
from datetime import datetime, timedelta
from pathlib import Path
from io import StringIO

import pandas as pd
import numpy as np
import requests
import psycopg2

# ── Config ────────────────────────────────────────────────────────────────────
DB_HOST = 'localhost'
DB_PORT = 5432
DB_NAME = 'sicop_open_data'
DB_USER = 'postgres'
DB_PASS = os.environ['POSTGRES_PASSWORD']

SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

# Incremental: last 3 months
START_DATE = (datetime.now() - timedelta(days=90)).strftime('%d/%m/%Y')
END_DATE = datetime.now().strftime('%d/%m/%Y')

REQUEST_TIMEOUT = 600
MAX_RETRIES = 3
RETRY_DELAY = 20
REQUEST_DELAY = 5

INSTITUTIONS = {
    '2100042002': 'Ministerio de Educacion Publica',
    '3014042053': 'Municipalidad de Montes de Oca',
    '3014042058': 'Municipalidad de San José',
}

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

# Dedup keys per dataset
DEDUP_KEYS = {
    'contratos':      ['NRO CONTRATO', 'CÉDULA PROVEEDOR'],
    'ofertas':        ['IDENTIFICADOR'],
    'adjudicaciones': ['NO SICOP', 'NÚMERO DE PROCEDIMIENTO'],
    'ordenes_pedido': ['NO ORDEN PEDIDO', 'LINEA ORDEN PEDIDO'],
    'aclaraciones':   ['NÚMERO CARTEL', 'TÍTULO'],
    'recursos':       ['NÚMERO PROCEDIMIENTO'],
    'detalle_pliego': ['Número SICOP', 'Número Procedimiento'],
}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()],
)
log = logging.getLogger(__name__)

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
    frames = []
    for i, (s, e) in enumerate(chunks):
        params = {'cmd': 'create', date_s: s, date_e: e, inst_param: cedula}
        df = _two_step_download(url, params, dataset)
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(REQUEST_DELAY)
    if frames:
        return pd.concat(frames, ignore_index=True).drop_duplicates()
    return None


def download_detalle_pliego(cedula, start_date, end_date):
    url = f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java"
    chunks = quarterly_chunks(start_date, end_date)
    frames = []
    for i, (s, e) in enumerate(chunks):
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
        return pd.concat(frames, ignore_index=True).drop_duplicates()
    return None


def get_conn():
    return psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME,
                            user=DB_USER, password=DB_PASS)


def upsert_table(conn, schema, table_name, new_df, dedup_cols):
    """Merge new data into existing table, deduplicating on key columns."""
    cur = conn.cursor()

    # Check if table exists
    cur.execute("""
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = %s AND table_name = %s
        )
    """, (schema, table_name))
    exists = cur.fetchone()[0]

    if not exists:
        # Create table from scratch
        cols_sql = ', '.join(f'"{c}" TEXT' for c in new_df.columns)
        cur.execute(f'CREATE TABLE {schema}."{table_name}" ({cols_sql})')
        conn.commit()
        # Insert all
        buf = StringIO()
        new_df.to_csv(buf, index=False, header=False, sep='\t', na_rep='')
        buf.seek(0)
        cols_list = ', '.join(f'"{c}"' for c in new_df.columns)
        cur.copy_expert(
            f'COPY {schema}."{table_name}" ({cols_list}) FROM STDIN WITH (FORMAT CSV, DELIMITER E\'\\t\')',
            buf,
        )
        conn.commit()
        log.info("    %s: created with %d rows", table_name, len(new_df))
        return

    # Read existing data
    old_df = pd.read_sql(f'SELECT * FROM {schema}."{table_name}"', conn)

    # Normalize column names for matching
    old_cols_lower = {c.lower().strip(): c for c in old_df.columns}
    new_cols_lower = {c.lower().strip(): c for c in new_df.columns}

    # Find matching dedup columns
    actual_dedup = []
    for dk in dedup_cols:
        dk_low = dk.lower().strip()
        if dk_low in old_cols_lower and dk_low in new_cols_lower:
            actual_dedup.append((old_cols_lower[dk_low], new_cols_lower[dk_low]))

    if actual_dedup:
        # Merge: concat and drop duplicates keeping latest (new data)
        # Align columns
        new_df.columns = [c.lower().strip() for c in new_df.columns]
        old_df.columns = [c.lower().strip() for c in old_df.columns]
        dedup_lower = [dk.lower().strip() for dk in dedup_cols
                       if dk.lower().strip() in set(old_df.columns) & set(new_df.columns)]

        # Only keep columns that exist in both
        common_cols = list(set(old_df.columns) & set(new_df.columns))
        if common_cols:
            combined = pd.concat([old_df[common_cols], new_df[common_cols]], ignore_index=True)
            if dedup_lower:
                combined = combined.drop_duplicates(subset=dedup_lower, keep='last')
        else:
            combined = pd.concat([old_df, new_df], ignore_index=True)
    else:
        combined = pd.concat([old_df, new_df], ignore_index=True).drop_duplicates()

    before = len(old_df)
    after = len(combined)

    # Replace table
    cur.execute(f'DROP TABLE IF EXISTS {schema}."{table_name}"')
    cols_sql = ', '.join(f'"{c}" TEXT' for c in combined.columns)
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
    log.info("    %s: %d → %d rows (+%d new)", table_name, before, after, after - before)


def export_parquets():
    """Export DB tables to parquet files for Streamlit."""
    from sqlalchemy import create_engine
    OUT = Path("streamlit_app/data")
    OUT.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}")

    TABLES = ["adjudicaciones", "contratos", "ordenes_pedido", "detalle_pliego", "proveedores"]
    for cedula in INSTITUTIONS:
        schema = f"sicop_{cedula}"
        for tbl in TABLES:
            try:
                df = pd.read_sql(f'SELECT * FROM {schema}."{tbl}"', engine)
                df.columns = [c.lower().strip() for c in df.columns]
                out_path = OUT / f"{cedula}_{tbl}.parquet"
                df.to_parquet(out_path, index=False)
                log.info("  %s: %d rows, %.0f KB", out_path.name, len(df),
                         out_path.stat().st_size / 1024)
            except Exception as e:
                log.error("  Failed %s.%s: %s", schema, tbl, e)

    engine.dispose()


def main():
    t0 = time.time()
    log.info("=" * 70)
    log.info("SICOP INCREMENTAL UPDATE: %s → %s", START_DATE, END_DATE)
    log.info("=" * 70)

    # Init SICOP session
    session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
                timeout=30)

    conn = get_conn()
    conn.autocommit = True

    for cedula, nombre in INSTITUTIONS.items():
        schema = f"sicop_{cedula}"
        log.info("\n%s", "=" * 70)
        log.info("INSTITUTION: %s (%s)", nombre, cedula)
        log.info("=" * 70)

        # Ensure schema exists
        cur = conn.cursor()
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
        conn.commit()

        # Download and merge each dataset
        for dataset in ['adjudicaciones', 'contratos', 'ordenes_pedido',
                        'ofertas', 'aclaraciones', 'recursos']:
            log.info("  Downloading %s...", dataset)
            new_df = download_dataset(dataset, cedula, START_DATE, END_DATE)
            if new_df is not None and not new_df.empty:
                log.info("  Downloaded %d rows for %s", len(new_df), dataset)
                dedup = DEDUP_KEYS.get(dataset, [])
                upsert_table(conn, schema, dataset, new_df, dedup)
            else:
                log.info("  No new data for %s", dataset)
            time.sleep(2)

        # Detalle pliego
        log.info("  Downloading detalle_pliego...")
        dp = download_detalle_pliego(cedula, START_DATE, END_DATE)
        if dp is not None and not dp.empty:
            log.info("  Downloaded %d rows for detalle_pliego", len(dp))
            upsert_table(conn, schema, 'detalle_pliego', dp,
                         DEDUP_KEYS.get('detalle_pliego', []))
        else:
            log.info("  No new data for detalle_pliego")

    conn.close()

    # Export to parquet
    log.info("\n%s", "=" * 70)
    log.info("EXPORTING PARQUET FILES")
    log.info("=" * 70)
    export_parquets()

    elapsed = time.time() - t0
    log.info("\n✅ Update complete in %.1f minutes", elapsed / 60)


if __name__ == '__main__':
    main()
