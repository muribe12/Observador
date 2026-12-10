"""
End-to-end SICOP pipeline for any institution.
Downloads all datasets, detalle_pliego, loads catalogs, creates fact table.

Usage:
    python run_institution.py 3014042053 "Municipalidad de Montes de Oca"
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
CEDULA = sys.argv[1] if len(sys.argv) > 1 else '3014042053'
NOMBRE = sys.argv[2] if len(sys.argv) > 2 else 'Municipalidad de Montes de Oca'
SCHEMA = f"sicop_{CEDULA}"

DB_HOST = 'localhost'
DB_PORT = 5432
DB_NAME = 'sicop_open_data'
DB_USER = 'postgres'
DB_PASS = os.environ['DB_PASSWORD']

SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
START_DATE = '01/01/2020'
END_DATE = datetime.now().strftime('%d/%m/%Y')

REQUEST_TIMEOUT = 600
MAX_RETRIES = 3
RETRY_DELAY = 20
REQUEST_DELAY = 5

OUTPUT_DIR = Path(__file__).parent / 'data' / SCHEMA

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(Path(__file__).parent / 'logs' / f'{SCHEMA}.log'),
    ],
)
log = logging.getLogger(__name__)
Path(Path(__file__).parent / 'logs').mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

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


def download_dataset(dataset, start_date, end_date):
    url, inst_param = ENDPOINTS[dataset]
    date_s, date_e = DATE_PARAMS[dataset]
    chunks = quarterly_chunks(start_date, end_date)
    log.info("  [%s] %d quarterly chunks", dataset, len(chunks))

    frames = []
    for i, (s, e) in enumerate(chunks):
        log.info("  [%s] Chunk %d/%d: %s-%s", dataset, i + 1, len(chunks), s, e)
        params = {'cmd': 'create', date_s: s, date_e: e, inst_param: CEDULA}
        df = _two_step_download(url, params, dataset)
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(REQUEST_DELAY)

    if frames:
        combined = pd.concat(frames, ignore_index=True).drop_duplicates()
        log.info("  [%s] Total: %d rows", dataset, len(combined))
        return combined
    log.warning("  [%s] No data returned", dataset)
    return None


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


def download_detalle_pliego(start_date, end_date):
    url = f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java"
    chunks = quarterly_chunks(start_date, end_date)
    log.info("  [detalle_pliego] %d quarterly chunks", len(chunks))

    frames = []
    for i, (s, e) in enumerate(chunks):
        log.info("  [detalle_pliego] Chunk %d/%d: %s-%s", i + 1, len(chunks), s, e)
        params = {
            'cmd': 'create', 'bgnYmdDC': s, 'endYmdDC': e,
            'instNmDC': '', 'instCdDC': CEDULA,
            'instCartelNoDC': '', 'proceTypeDC': '',
        }
        df = _two_step_download(url, params, 'detalle_pliego')
        if df is not None and not df.empty:
            frames.append(df)
        if i < len(chunks) - 1:
            time.sleep(3)

    if frames:
        combined = pd.concat(frames, ignore_index=True).drop_duplicates()
        log.info("  [detalle_pliego] Total: %d rows", len(combined))
        return combined
    return None


# ── Database ──────────────────────────────────────────────────────────────────

def get_conn():
    return psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME,
                            user=DB_USER, password=DB_PASS)


def load_table(conn, table_name, df):
    cur = conn.cursor()
    cols_sql = ', '.join(f'"{c}" TEXT' for c in df.columns)
    cur.execute(f'DROP TABLE IF EXISTS {SCHEMA}."{table_name}"')
    cur.execute(f'CREATE TABLE {SCHEMA}."{table_name}" ({cols_sql})')
    buf = StringIO()
    df.to_csv(buf, index=False, header=False, sep='\t', na_rep='')
    buf.seek(0)
    cols_list = ', '.join(f'"{c}"' for c in df.columns)
    cur.copy_expert(
        f'COPY {SCHEMA}."{table_name}" ({cols_list}) FROM STDIN WITH (FORMAT CSV, DELIMITER E\'\\t\')',
        buf,
    )
    conn.commit()
    log.info("    %s: %d rows loaded", table_name, len(df))


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    t0 = time.time()
    log.info("=" * 80)
    log.info("SICOP PIPELINE: %s (cedula %s)", NOMBRE, CEDULA)
    log.info("Schema: %s | Period: %s - %s", SCHEMA, START_DATE, END_DATE)
    log.info("=" * 80)

    # Establish SICOP session
    session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
                timeout=30)

    # ── STEP 1: Download all datasets ─────────────────────────────────────
    datasets = {}
    for name in ['contratos', 'ofertas', 'adjudicaciones', 'ordenes_pedido',
                  'aclaraciones', 'recursos']:
        log.info("DOWNLOADING: %s", name)
        df = download_dataset(name, START_DATE, END_DATE)
        if df is not None:
            datasets[name] = df
            df.to_csv(OUTPUT_DIR / f'{name}.csv', index=False)
            log.info("  Saved %s.csv (%d rows)", name, len(df))

    # ── STEP 2: Download detalle_pliego ───────────────────────────────────
    log.info("DOWNLOADING: detalle_pliego")
    dp = download_detalle_pliego(START_DATE, END_DATE)
    if dp is not None:
        datasets['detalle_pliego'] = dp
        dp.to_csv(OUTPUT_DIR / 'detalle_pliego.csv', index=False)
        log.info("  Saved detalle_pliego.csv (%d rows)", len(dp))

    # ── STEP 3: Create schema and load data ───────────────────────────────
    log.info("CREATING SCHEMA: %s", SCHEMA)
    conn = get_conn()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
    cur.execute(f"CREATE SCHEMA {SCHEMA}")
    cur.execute(f"COMMENT ON SCHEMA {SCHEMA} IS 'SICOP data for {NOMBRE} (cedula {CEDULA})'")

    log.info("LOADING DATA INTO %s", SCHEMA)
    for name, df in datasets.items():
        load_table(conn, name, df)

    # ── STEP 4: Load proveedores & instituciones (global catalogs) ────────
    log.info("LOADING CATALOGS")
    prov_zip = Path(__file__).parent / 'data' / 'proveedores.zip'
    inst_zip = Path(__file__).parent / 'data' / 'instituciones.zip'

    if prov_zip.exists():
        with zipfile.ZipFile(prov_zip) as zf:
            with zf.open("Proveedores.csv") as f:
                content = f.read().decode('utf-8', errors='replace')
                lines = content.split('\n')
                df_prov = pd.read_csv(StringIO('\n'.join(lines[1:])), sep=';',
                                      quotechar='"', on_bad_lines='skip', dtype=str)
        load_table(conn, 'proveedores', df_prov)
        cur.execute(f'CREATE INDEX idx_{CEDULA}_prov ON {SCHEMA}.proveedores ("Cédula Proveedor")')
        conn.commit()

    if inst_zip.exists():
        with zipfile.ZipFile(inst_zip) as zf:
            with zf.open("Instituciones Compradoras.csv") as f:
                content = f.read().decode('utf-8', errors='replace')
                lines = content.split('\n')
                df_inst = pd.read_csv(StringIO('\n'.join(lines[1:])), sep=';',
                                      quotechar='"', on_bad_lines='skip', dtype=str)
        load_table(conn, 'instituciones', df_inst)
        cur.execute(f'CREATE INDEX idx_{CEDULA}_inst ON {SCHEMA}.instituciones ("Cédula")')
        conn.commit()

    # ── STEP 5: Create indexes ────────────────────────────────────────────
    log.info("CREATING INDEXES")
    index_defs = [
        ('contratos',      'NRO PROCEDIMIENTO'),
        ('ofertas',        'NÚMERO DE PROCEDIMIENTO'),
        ('adjudicaciones', 'NÚMERO DE PROCEDIMIENTO'),
        ('ordenes_pedido', 'NÚMERO PROCEDIMIENTO'),
        ('ordenes_pedido', 'CODIGO PRODUCTO'),
        ('aclaraciones',   'NO CARTEL'),
        ('recursos',       'NÚMERO PROCEDIMIENTO'),
    ]
    for tbl, col in index_defs:
        if tbl in datasets:
            idx = f"idx_{CEDULA}_{tbl}_{col[:20].replace(' ', '_').lower()}"
            try:
                cur.execute(f'CREATE INDEX "{idx}" ON {SCHEMA}."{tbl}" ("{col}")')
                conn.commit()
            except Exception as e:
                conn.rollback()
                log.warning("  Index %s failed: %s", idx, e)

    if 'detalle_pliego' in datasets:
        try:
            cur.execute(f'CREATE INDEX idx_{CEDULA}_dp_proc ON {SCHEMA}.detalle_pliego ("Número Procedimiento")')
            conn.commit()
        except Exception:
            conn.rollback()

    # ── STEP 6: Create fact table ─────────────────────────────────────────
    log.info("CREATING FACT TABLE")
    FACT = f"{SCHEMA}.fact_procurement"

    COLUMN_MAP = {
        "contratos": {
            "NRO SICOP": "nro_sicop", "NRO PROCEDIMIENTO": "nro_procedimiento",
            "CÉDULA PROVEEDOR": "cedula_proveedor", "IDENTIFICADOR": "identificador",
            "SECUENCIA": "secuencia", "NRO CONTRATO": "nro_contrato",
            "IDENT CONTRATO PADRE": "ident_contrato_padre",
            "CONTRATO MODIFICADO": "contrato_modificado",
            "TIPO MODIFICACION": "tipo_modificacion",
            "FECHA NOTIFICACIÓN": "fecha_notificacion",
            "TIPO AUTORIZACIÓN": "tipo_autorizacion",
            "VIGENCIA CONTRATO": "vigencia_contrato", "UNIDAD VIGENCIA": "unidad_vigencia",
        },
        "ofertas": {
            "NO SICOP": "nro_sicop", "NÚMERO DE PROCEDIMIENTO": "nro_procedimiento",
            "CÉDULA PROVEEDOR": "cedula_proveedor", "IDENTIFICADOR": "identificador",
            "FECHA PRESENTA OFERTA": "fecha_presenta_oferta", "TIPO OFERTA": "tipo_oferta",
            "ID CONSORCIO": "id_consorcio", "ELEGIBLE": "elegible", "ESTADO": "estado",
        },
        "adjudicaciones": {
            "NO SICOP": "nro_sicop", "NÚMERO DE PROCEDIMIENTO": "nro_procedimiento",
            "NO ACTO": "no_acto", "FECHA COMUNICACIÓN": "fecha_comunicacion",
            "FECHA ADJ FIRME": "fecha_adj_firme", "PERMITE RECURSOS": "permite_recursos",
            "FECHA MAXIMA RECURSOS": "fecha_maxima_recursos", "DESIERTO": "desierto",
        },
        "ordenes_pedido": {
            "NÚMERO PROCEDIMIENTO": "nro_procedimiento", "IDENTIFICADOR": "identificador",
            "SECUENCIA": "secuencia", "NO CONTRATO": "nro_contrato",
            "NO ORDEN": "no_orden", "NO ORDEN PEDIDO": "no_orden_pedido",
            "LINEA ORDEN PEDIDO": "linea_orden_pedido", "CODIGO PRODUCTO": "codigo_producto",
            "CANTIDAD CONTRATADA": "cantidad_contratada", "PRECIO UNITARIO": "precio_unitario",
            "TIPO MONEDA": "tipo_moneda", "DESCUENTO": "descuento", "IVA": "iva",
            "OTROS IMPUESTOS": "otros_impuestos", "ACARREOS": "acarreos",
            "MONTO ORDEN PEDIDO": "monto_orden_pedido", "TIPO CAMBIO CRC": "tipo_cambio_crc",
        },
        "aclaraciones": {
            "NÚMERO CARTEL": "nro_sicop", "NO CARTEL": "nro_procedimiento",
            "CÉDULA EMPRESA PROVEEDORA": "cedula_proveedor", "TÍTULO": "titulo",
            "FECHA SOLICITUD": "fecha_solicitud", "NÚMERO ACLARACIÓN": "numero_aclaracion",
            "SOLICITANTE": "solicitante", "ESTADO RESPUESTA": "estado_respuesta",
            "NÚMERO REPUESTA": "numero_respuesta", "FECHA RESPUESTA": "fecha_respuesta",
        },
        "recursos": {
            "NO SICOP": "nro_sicop", "NÚMERO PROCEDIMIENTO": "nro_procedimiento",
            "CÉDULA PROVEEDOR": "cedula_proveedor", "NO ACTO": "no_acto",
            "NO RECURSO": "no_recurso", "ASUNTO": "asunto",
            "TIPO RECURSO": "tipo_recurso", "RESULTADO": "resultado",
            "CAUSA RESULTADO": "causa_resultado",
            "FECHA PRESENTACIÓN RECURSO": "fecha_presentacion_recurso",
        },
    }

    # Collect all target columns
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
        cur.execute(f"INSERT INTO {FACT} SELECT {', '.join(select_parts)} FROM {SCHEMA}.\"{tbl}\"")
        total_fact += cur.rowcount
        log.info("  fact_procurement <- %s: %d rows", tbl, cur.rowcount)
    conn.commit()

    for col in ["nro_sicop", "nro_procedimiento", "cedula_proveedor", "source_table"]:
        cur.execute(f'CREATE INDEX idx_fact_{CEDULA}_{col} ON {FACT} ("{col}")')
    conn.commit()
    log.info("  fact_procurement: %d total rows", total_fact)

    # ── STEP 7: Pipeline metadata ─────────────────────────────────────────
    log.info("SAVING METADATA")
    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.pipeline_runs (
            run_id SERIAL PRIMARY KEY, run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            institution_cedula TEXT, institution_name TEXT, date_range TEXT,
            total_records TEXT, status TEXT, duration_seconds TEXT,
            datasets TEXT, schema_name TEXT, notes TEXT
        )
    """)
    duration = time.time() - t0
    cur.execute(f"""
        INSERT INTO {SCHEMA}.pipeline_runs
        (institution_cedula, institution_name, date_range, total_records, status,
         duration_seconds, datasets, schema_name, notes)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (CEDULA, NOMBRE, f"{START_DATE} - {END_DATE}", str(total_fact), 'SUCCESS',
          f"{duration:.1f}", ','.join(datasets.keys()), SCHEMA,
          'Full pipeline with detalle_pliego + proveedores + instituciones'))
    conn.commit()

    # ── STEP 8: Validation ────────────────────────────────────────────────
    log.info("=" * 80)
    log.info("VALIDATION SUMMARY")
    log.info("=" * 80)
    cur.execute(f"""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = '{SCHEMA}' AND table_type = 'BASE TABLE'
        ORDER BY table_name
    """)
    total = 0
    for (tbl,) in cur.fetchall():
        cur.execute(f'SELECT COUNT(*) FROM {SCHEMA}."{tbl}"')
        cnt = cur.fetchone()[0]
        total += cnt
        log.info("  %s.%-30s %8d rows", SCHEMA, tbl, cnt)
    log.info("  %-42s %8d rows", "TOTAL", total)

    log.info("=" * 80)
    log.info("PIPELINE COMPLETE")
    log.info("  Duration: %.1f seconds (%.1f minutes)", duration, duration / 60)
    log.info("  Total records: %d", total)
    log.info("  Status: SUCCESS")
    log.info("=" * 80)

    conn.close()


if __name__ == '__main__':
    main()
