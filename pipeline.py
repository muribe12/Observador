"""
SICOP Live Extraction Pipeline (institution configurable).

Extracts procurement data for a target institution from the SICOP open data
portal and loads it into a dedicated schema (sicop_<cedula>) inside the
sicop_open_data database.

Strategy:
    1. Download contratos filtered by institution cedula.
    2. Collect NRO_SICOP identifiers from contratos.
    3. Download remaining datasets (ofertas, adjudicaciones, ordenes de pedido,
         aclaraciones, recursos) and apply extra filtering with matching NRO_SICOP.
    4. Load everything into the institution-specific schema.

Usage:
        python pipeline.py
        python pipeline.py --cedula 2100042002 --nombre "Ministerio de Educacion Publica"
"""

import os
import sys
import io
import csv
import time
import zipfile
import argparse
import logging
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set

import requests
import pandas as pd
import psycopg2
from psycopg2 import sql as psql

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'pipeline.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Env helpers
# ---------------------------------------------------------------------------
ENV_FILE = Path(__file__).parent / '.env'


def _load_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            continue
        key, value = line.split('=', 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values


_ENV_VALUES = _load_env_file(ENV_FILE)


def _env(key: str, default=None):
    value = os.environ.get(key)
    if value is None:
        value = _ENV_VALUES.get(key)
    return value if value is not None else default


DEFAULT_DB_CONFIG = {
    'host': _env('POSTGRES_HOST', 'localhost'),
    'port': int(_env('POSTGRES_PORT', '5432')),
    'database': _env('POSTGRES_DB', 'sicop_open_data'),
    'user': _env('POSTGRES_USER', 'postgres'),
    'password': _env('POSTGRES_PASSWORD', 'postgres'),
}

INSTITUCION_CEDULA = _env('INSTITUCION_CEDULA', '3014042058')
INSTITUCION_NOMBRE = _env('INSTITUCION_NOMBRE', 'Municipalidad de San Jose')
SCHEMA_NAME = f"sicop_{INSTITUCION_CEDULA}"

# ---------------------------------------------------------------------------
# SICOP API endpoints (discovered from the portal JavaScript)
# ---------------------------------------------------------------------------
SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

SICOP_ENDPOINTS = {
    'solicitud': f"{SICOP_BASE}/CE_DA_SC_LINES_CONTROLLER.java",
    'detalle_pliego': f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java",
    'aclaraciones': f"{SICOP_BASE}/CE_DA_A_CONTROLLER_CSV.java",
    'recursos': f"{SICOP_BASE}/CE_DA_R_CONTROLLER_CSV.java",
    'ofertas': f"{SICOP_BASE}/CE_DA_O_CONTROLLER_CSV.java",
    'adjudicaciones': f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java",
    'contratos': f"{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java",
    'ordenes_pedido': f"{SICOP_BASE}/CE_DA_OP_CONTROLLER_CSV.java",
    'instituciones': f"{SICOP_BASE}/CE_DA_IC_CONTROLLER_CSV.java",
    'proveedores': f"{SICOP_BASE}/CE_DA_P_CONTROLLER_CSV.java",
    'catalogo': f"{SICOP_BASE}/CE_DA_CB_CONTROLLER_CSV.java",
}

REQUEST_TIMEOUT = 600   # 10 min – SICOP can be very slow generating large reports
MAX_RETRIES = 3
RETRY_DELAY = 20        # base delay; doubles on each attempt (exponential backoff)
MAX_RETRY_DELAY = 120   # max backoff cap in seconds
REQUEST_DELAY = 5
# Consecutive empty-response chunks before aborting the rest of the series
MAX_CONSECUTIVE_EMPTY = 5
OUTPUT_DIR = Path(__file__).parent / 'data' / SCHEMA_NAME


class SICOPDownloader:
    """Download CSV data from the real SICOP open data portal."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'SICOP-ETL/2.0 (Institution Pipeline)',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'es-CR,es;q=0.9,en;q=0.8',
            'Origin': 'https://www.sicop.go.cr',
            'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
        })
        self.output_dir = OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _quarterly_chunks(start_date: str, end_date: str) -> List[tuple]:
        """Split a DD/MM/YYYY date range into quarterly (3-month) chunks."""
        start = datetime.strptime(start_date, '%d/%m/%Y')
        end = datetime.strptime(end_date, '%d/%m/%Y')
        chunks = []
        cur = start
        while cur < end:
            # Quarter end: advance 3 months minus 1 day
            month = cur.month + 2
            year = cur.year + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            import calendar
            day = calendar.monthrange(year, month)[1]
            quarter_end = datetime(year, month, day)
            chunk_end = min(quarter_end, end)
            chunks.append((cur.strftime('%d/%m/%Y'), chunk_end.strftime('%d/%m/%Y')))
            cur = chunk_end + timedelta(days=1)
        return chunks

    def _download_chunked(self, download_fn, start_date: str, end_date: str,
                          dataset_name: str) -> Optional[pd.DataFrame]:
        """Download a dataset in quarterly chunks and concatenate results.

        Early-aborts the chunk loop if MAX_CONSECUTIVE_EMPTY chunks return no
        data, which signals SICOP is currently down rather than genuinely empty.
        """
        chunks = self._quarterly_chunks(start_date, end_date)
        if len(chunks) <= 1:
            return download_fn(start_date, end_date)

        logger.info("  [%s] Splitting into %d quarterly chunks", dataset_name, len(chunks))
        frames = []
        consecutive_empty = 0
        for i, (s, e) in enumerate(chunks):
            logger.info("  [%s] Chunk %d/%d: %s - %s", dataset_name, i + 1, len(chunks), s, e)
            df = download_fn(s, e)
            if df is not None and not df.empty:
                frames.append(df)
                consecutive_empty = 0
            else:
                consecutive_empty += 1
                if consecutive_empty >= MAX_CONSECUTIVE_EMPTY:
                    logger.warning(
                        "  [%s] %d consecutive empty chunks — SICOP may be down, aborting series",
                        dataset_name, consecutive_empty,
                    )
                    break
            if i < len(chunks) - 1:
                time.sleep(REQUEST_DELAY)

        if frames:
            combined = pd.concat(frames, ignore_index=True)
            logger.info("  [%s] Combined: %d total rows from %d chunks",
                        dataset_name, len(combined), len(frames))
            return combined
        return None

    def _download_sicop_csv(self, url: str, params: Dict, dataset_name: str) -> Optional[Path]:
        """Two-step SICOP download: POST cmd=create -> GET cmd=download."""
        create_params = {**params, 'cmd': 'create'}

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.info(
                    "  [%s] POST cmd=create (attempt %d/%d) -> %s",
                    dataset_name, attempt, MAX_RETRIES, url,
                )
                resp = self.session.post(
                    url, data=create_params, timeout=REQUEST_TIMEOUT,
                )
                resp.raise_for_status()
                file_name = resp.text.strip()
                if not file_name:
                    logger.warning("  [%s] Empty filename returned", dataset_name)
                    continue

                logger.info("  [%s] Server file: %s", dataset_name, file_name)

                # Step 2: download the generated file
                download_url = f"{url}?cmd=download&fileZipName={file_name}"
                logger.info("  [%s] GET download -> %s", dataset_name, download_url)
                dl_resp = self.session.get(download_url, timeout=REQUEST_TIMEOUT, stream=True)
                dl_resp.raise_for_status()

                # Save to disk
                out_path = self.output_dir / file_name
                with open(out_path, 'wb') as fh:
                    for chunk in dl_resp.iter_content(chunk_size=8192):
                        fh.write(chunk)

                logger.info("  [%s] Saved %s (%.1f KB)", dataset_name, out_path.name,
                            out_path.stat().st_size / 1024)
                return out_path

            except requests.RequestException as exc:
                logger.warning("  [%s] Attempt %d failed: %s", dataset_name, attempt, exc)
                if attempt < MAX_RETRIES:
                    backoff = min(RETRY_DELAY * (2 ** (attempt - 1)), MAX_RETRY_DELAY)
                    logger.info("  [%s] Waiting %ds before retry (backoff)...", dataset_name, backoff)
                    time.sleep(backoff)

        logger.error("  [%s] All download attempts failed", dataset_name)
        return None

    @staticmethod
    def _extract_csv_from_zip(zip_path: Path) -> Optional[pd.DataFrame]:
        """Extract CSV(s) from a ZIP and return a single DataFrame.

        SICOP CSVs use semicolon delimiters and have a title row on line 0
        followed by column headers on line 1.
        """
        try:
            if not zipfile.is_zipfile(zip_path):
                return pd.read_csv(zip_path, sep=';', dtype=str,
                                   encoding='utf-8', skiprows=1,
                                   on_bad_lines='skip')

            with zipfile.ZipFile(zip_path) as zf:
                csv_files = [n for n in zf.namelist()
                             if n.lower().endswith('.csv')]
                if not csv_files:
                    logger.warning("No CSV files inside %s", zip_path.name)
                    return None
                frames = []
                for csv_name in csv_files:
                    with zf.open(csv_name) as cf:
                        df = pd.read_csv(
                            cf, sep=';', dtype=str, encoding='utf-8',
                            skiprows=1, on_bad_lines='skip',
                        )
                        df = df.dropna(how='all').dropna(axis=1, how='all')
                        if not df.empty:
                            first_col = df.columns[0]
                            df = df[df[first_col].notna() &
                                    (df[first_col].str.strip() != '')]
                        frames.append(df)
                        logger.info("    Extracted %s: %d rows, %d cols",
                                    csv_name, len(df), len(df.columns))
                return pd.concat(frames, ignore_index=True) if frames else None
        except Exception as exc:
            logger.error("Error extracting %s: %s", zip_path.name, exc)
            return None

    # ---- Download methods per dataset, filtered by institution cedula ----

    def download_solicitudes(self, start_date: str, end_date: str,
                              inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Solicitudes (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['solicitud'],
            {
                'bgnYmd': start_date.replace('/', ''),
                'endYmd': end_date.replace('/', ''),
                'instNmSC': '', 'instCdSC': inst_cd, 'proceTypeSC': '',
            },
            'solicitudes',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_detalle_pliego(self, start_date: str, end_date: str,
                                 inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Detalle Pliego (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['detalle_pliego'],
            {
                'bgnYmdDC': start_date.replace('/', ''),
                'endYmdDC': end_date.replace('/', ''),
                'instNmDC': '', 'instCdDC': inst_cd,
                'instCartelNoDC': '', 'proceTypeDC': '',
            },
            'detalle_pliego',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_ofertas(self, start_date: str, end_date: str,
                          inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Ofertas (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['ofertas'],
            {
                'bgnYmdO': start_date.replace('/', ''),
                'endYmdO': end_date.replace('/', ''),
                'instNmO': '', 'instCdO': inst_cd, 'supplierO': '',
                'instCartelNoO': '', 'proceTypeO': '',
            },
            'ofertas',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_adjudicaciones(self, start_date: str, end_date: str,
                                 inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Adjudicaciones (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['adjudicaciones'],
            {
                'bgnYmdAF': start_date.replace('/', ''),
                'endYmdAF': end_date.replace('/', ''),
                'instNmAF': '', 'instCdAF': inst_cd, 'supplierCdAF': '',
                'instCartelNoAF': '', 'proceTypeAF': '',
            },
            'adjudicaciones',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_contratos(self, start_date: str, end_date: str,
                            inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Contratos (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['contratos'],
            {
                'bgnYmdC': start_date.replace('/', ''),
                'endYmdC': end_date.replace('/', ''),
                'instNmC': '', 'instCdC': inst_cd, 'supplierC': '',
                'instCartelNoC': '', 'proceTypeC': '',
            },
            'contratos',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_ordenes_pedido(self, start_date: str, end_date: str,
                                inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Ordenes de Pedido (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['ordenes_pedido'],
            {
                'bgnYmdOP': start_date.replace('/', ''),
                'endYmdOP': end_date.replace('/', ''),
                'instNmOP': '', 'instCdOP': inst_cd,
                'ordenpedidoOP': '', 'instCartelNoOP': '',
            },
            'ordenes_pedido',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_aclaraciones(self, start_date: str, end_date: str,
                              inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Aclaraciones (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['aclaraciones'],
            {
                'bgnYmdA': start_date.replace('/', ''),
                'endYmdA': end_date.replace('/', ''),
                'instNmA': '', 'instCdA': inst_cd, 'supplierA': '',
                'instCartelNoA': '',
            },
            'aclaraciones',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None

    def download_recursos(self, start_date: str, end_date: str,
                           inst_cd: str = '') -> Optional[pd.DataFrame]:
        logger.info("Downloading Recursos (%s - %s) inst=%s", start_date, end_date, inst_cd)
        path = self._download_sicop_csv(
            SICOP_ENDPOINTS['recursos'],
            {
                'bgnYmdR': start_date.replace('/', ''),
                'endYmdR': end_date.replace('/', ''),
                'instNmR': '', 'instCdR': inst_cd, 'supplierR': '',
                'instCartelNoR': '', 'proceTypeR': '',
            },
            'recursos',
        )
        if path:
            return self._extract_csv_from_zip(path)
        return None


class MunicipalidadPipeline:
    """Full pipeline: extract from SICOP portal and load into sicop_<cedula>."""

    def __init__(self, institucion_cedula: str = INSTITUCION_CEDULA,
                 institucion_nombre: str = INSTITUCION_NOMBRE,
                 start_date: str = '01/01/2020',
                 end_date: str = None,
                 db_config: Dict = None):
        self.institucion_cedula = institucion_cedula
        self.institucion_nombre = institucion_nombre
        self.start_date = start_date
        self.end_date = end_date or datetime.now().strftime('%d/%m/%Y')
        self.db_config = db_config or DEFAULT_DB_CONFIG
        self.schema = f"sicop_{institucion_cedula}"
        self.downloader = SICOPDownloader()
        self.conn: Optional[psycopg2.extensions.connection] = None
        self.cur: Optional[psycopg2.extensions.cursor] = None
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.results: Dict[str, int] = {}

        # Will be populated during extraction
        self.matching_nro_sicop: Set[str] = set()
        self.matching_nro_procedimiento: Set[str] = set()
        self.matching_nro_contrato: Set[str] = set()
        self.dataframes: Dict[str, pd.DataFrame] = {}

    # ------------------------------------------------------------------
    # DB helpers
    # ------------------------------------------------------------------
    def connect(self) -> bool:
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cur = self.conn.cursor()
            logger.info("Connected to %s at %s",
                        self.db_config['database'], self.db_config['host'])
            return True
        except Exception as exc:
            logger.error("Connection failed: %s", exc)
            return False

    def disconnect(self):
        if self.cur:
            self.cur.close()
        if self.conn:
            self.conn.close()
        logger.info("Disconnected from database")

    def _exec(self, query: str, params=None, description: str = ""):
        try:
            if description:
                logger.info("  Executing: %s", description)
            self.cur.execute(query, params)
            self.conn.commit()
            if self.cur.description is None:
                logger.info("    -> %s rows affected", self.cur.rowcount)
            return self.cur
        except Exception as exc:
            logger.error("    Error: %s", exc)
            self.conn.rollback()
            raise

    def _load_df_to_table(self, df: pd.DataFrame, table_name: str):
        """Load a DataFrame into a schema table using COPY for speed."""
        if df is None or df.empty:
            logger.info("    %s: 0 rows (empty)", table_name)
            self.results[table_name] = 0
            return

        full_table = f"{self.schema}.{table_name}"

        # Create table from DataFrame columns (all TEXT for raw data)
        col_defs = ', '.join(
            f'"{c}" TEXT' for c in df.columns
        )
        self._exec(
            f'CREATE TABLE IF NOT EXISTS {full_table} ({col_defs});',
            description=f"Create table {full_table}",
        )

        # Use StringIO + copy_expert for fast loading
        buf = io.StringIO()
        df.to_csv(buf, index=False, header=False, quoting=csv.QUOTE_ALL)
        buf.seek(0)

        cols = ', '.join(f'"{c}"' for c in df.columns)
        copy_sql = f"COPY {full_table} ({cols}) FROM STDIN WITH CSV NULL ''"
        self.cur.copy_expert(copy_sql, buf)
        self.conn.commit()

        self.results[table_name] = len(df)
        logger.info("    %s: %s rows loaded", table_name, f"{len(df):,}")

    # ------------------------------------------------------------------
    # Pipeline steps
    # ------------------------------------------------------------------
    def step_extract_contratos_first(self):
        """Download contratos filtered by institution cedula first (smaller dataset).
        This gives us NRO_SICOP and NRO_CONTRATO for filtering other datasets."""
        logger.info("=" * 80)
        logger.info("STEP 1: EXTRACT CONTRATOS FOR INSTITUTION %s", self.institucion_cedula)
        logger.info("=" * 80)
        logger.info("Date range: %s - %s", self.start_date, self.end_date)

        df_cont = self.downloader._download_chunked(
            lambda s, e: self.downloader.download_contratos(s, e, self.institucion_cedula),
            self.start_date, self.end_date, 'contratos',
        )
        if df_cont is not None and not df_cont.empty:
            cols_upper = {c: c.upper().strip() for c in df_cont.columns}
            df_cont = df_cont.rename(columns=cols_upper)
            self.dataframes['contratos'] = df_cont
            logger.info("  Contratos: %d rows, cols: %s",
                        len(df_cont), list(df_cont.columns))

            # Extract NRO_SICOP identifiers
            sicop_col = next(
                (c for c in df_cont.columns
                 if 'SICOP' in c or 'IDENTIFICADOR' in c),
                None,
            )
            if sicop_col:
                new_ids = set(df_cont[sicop_col].dropna().unique())
                self.matching_nro_sicop |= new_ids
                logger.info("  Found %d unique NRO_SICOP from contratos", len(new_ids))

            # Extract NRO_CONTRATO
            cont_col = next(
                (c for c in df_cont.columns
                 if 'CONTRATO' in c and ('NRO' in c or 'NUMERO' in c or c.startswith('NRO'))),
                None,
            )
            if cont_col:
                self.matching_nro_contrato = set(df_cont[cont_col].dropna().unique())
                logger.info("  Found %d unique NRO_CONTRATO", len(self.matching_nro_contrato))

            # Extract NRO_PROCEDIMIENTO if available
            proc_col = next(
                (c for c in df_cont.columns if 'PROCEDIMIENTO' in c), None
            )
            if proc_col:
                self.matching_nro_procedimiento |= set(df_cont[proc_col].dropna().unique())
        else:
            logger.warning("  Contratos: no data returned for institution %s",
                           self.institucion_cedula)

    def step_extract_solicitudes(self):
        """Download solicitudes filtered by institution cedula.
        NOTE: CE_DA_SC_LINES_CONTROLLER is very heavy (line-level detail).
        We skip it since we already have NRO_SICOP from contratos."""
        logger.info("=" * 80)
        logger.info("STEP 2: SOLICITUDES (SKIPPED - using NRO_SICOP from contratos)")
        logger.info("=" * 80)
        logger.info("  NRO_SICOP already collected from contratos: %d",
                     len(self.matching_nro_sicop))
        logger.info("  CE_DA_SC_LINES_CONTROLLER is too heavy, skipping")

    def step_extract_detalle_pliego(self):
        """Download detalle pliego filtered by institution cedula.
        NOTE: This endpoint is also heavy. We skip it since we have
        NRO_SICOP from contratos for filtering other datasets."""
        logger.info("=" * 80)
        logger.info("STEP 3: DETALLE PLIEGO (SKIPPED - using NRO_SICOP from contratos)")
        logger.info("=" * 80)
        logger.info("  Total NRO_SICOP available: %d", len(self.matching_nro_sicop))

    def step_extract_related_datasets(self):
        """Download remaining datasets, filtering by institution cedula
        and/or matching NRO_SICOP."""
        logger.info("=" * 80)
        logger.info("STEP 4: DOWNLOAD & FILTER RELATED DATASETS")
        logger.info("=" * 80)

        datasets = [
            ('ofertas', self.downloader.download_ofertas),
            ('adjudicaciones', self.downloader.download_adjudicaciones),
            ('ordenes_pedido', self.downloader.download_ordenes_pedido),
            ('aclaraciones', self.downloader.download_aclaraciones),
            ('recursos', self.downloader.download_recursos),
        ]

        for idx, (name, download_fn) in enumerate(datasets):
            if idx > 0:
                time.sleep(REQUEST_DELAY)
            try:
                df = self.downloader._download_chunked(
                    lambda s, e, fn=download_fn: fn(s, e, self.institucion_cedula),
                    self.start_date, self.end_date, name,
                )
                if df is None or df.empty:
                    logger.warning("  %s: no data returned", name)
                    continue

                # Normalize columns
                cols_upper = {c: c.upper().strip() for c in df.columns}
                df = df.rename(columns=cols_upper)

                # If we have NRO_SICOP matches, filter by them as extra safety
                if self.matching_nro_sicop:
                    sicop_col = next(
                        (c for c in df.columns if 'SICOP' in c or 'IDENTIFICADOR' in c), None
                    )
                    if sicop_col:
                        before = len(df)
                        filtered = df[df[sicop_col].isin(self.matching_nro_sicop)]
                        if not filtered.empty:
                            df = filtered
                            logger.info("  %s filtered by NRO_SICOP: %d -> %d rows",
                                        name, before, len(df))
                        else:
                            # Keep all since we filtered by inst at download
                            logger.info("  %s: NRO_SICOP filter yielded 0, keeping all %d rows",
                                        name, before)

                self.dataframes[name] = df
                logger.info("  %s: %d rows", name, len(df))

                # Collect NRO_CONTRATO from contratos for ordenes_pedido
                if name == 'contratos':
                    cont_col = next(
                        (c for c in df.columns
                         if 'CONTRATO' in c and ('NRO' in c or 'NUMERO' in c or 'NO ' in c)),
                        None,
                    )
                    if cont_col:
                        self.matching_nro_contrato = set(df[cont_col].dropna().unique())
                        logger.info("  Collected %d NRO_CONTRATO values",
                                    len(self.matching_nro_contrato))

            except Exception as exc:
                logger.error("  %s download/filter failed: %s", name, exc)

        # Re-filter ordenes_pedido by NRO_CONTRATO if available
        df_op = self.dataframes.get('ordenes_pedido')
        if df_op is not None and not df_op.empty and self.matching_nro_contrato:
            cont_col = next(
                (c for c in df_op.columns if 'CONTRATO' in c), None
            )
            if cont_col:
                before = len(df_op)
                df_op = df_op[df_op[cont_col].isin(self.matching_nro_contrato)]
                self.dataframes['ordenes_pedido'] = df_op
                logger.info("  ordenes_pedido re-filtered by contrato: %d -> %d",
                            before, len(df_op))

    def step_save_raw_csv(self):
        """Save filtered DataFrames as CSV for reference."""
        logger.info("=" * 80)
        logger.info("STEP 5: SAVE FILTERED CSV FILES")
        logger.info("=" * 80)

        output_dir = OUTPUT_DIR / 'filtered'
        output_dir.mkdir(parents=True, exist_ok=True)

        for name, df in self.dataframes.items():
            if name.endswith('_raw'):
                continue
            if df is not None and not df.empty:
                path = output_dir / f"{name}.csv"
                df.to_csv(path, index=False, encoding='utf-8')
                logger.info("  Saved %s: %d rows -> %s", name, len(df), path)

    def step_create_schema(self):
        """Drop and recreate the target schema."""
        logger.info("=" * 80)
        logger.info("STEP 6: CREATE SCHEMA %s", self.schema)
        logger.info("=" * 80)

        self._exec(f"DROP SCHEMA IF EXISTS {self.schema} CASCADE;",
                   description="Drop existing schema")
        self._exec(f"CREATE SCHEMA {self.schema};",
                   description="Create schema")
        self._exec(
            f"COMMENT ON SCHEMA {self.schema} IS %s;",
            params=(f"Procurement data for {self.institucion_nombre} (cedula {self.institucion_cedula})",),
            description="Add schema comment",
        )

    def step_load_to_database(self):
        """Load filtered DataFrames into the schema."""
        logger.info("=" * 80)
        logger.info("STEP 7: LOAD DATA INTO %s", self.schema)
        logger.info("=" * 80)

        load_order = [
            'solicitudes', 'detalle_pliego',
            'ofertas', 'adjudicaciones',
            'contratos', 'ordenes_pedido',
            'aclaraciones', 'recursos',
        ]

        for name in load_order:
            df = self.dataframes.get(name)
            if df is not None and not df.empty:
                self._load_df_to_table(df, name)
            else:
                logger.info("    %s: skipped (no data)", name)
                self.results[name] = 0

    def step_create_indexes(self):
        """Create indexes on key columns."""
        logger.info("=" * 80)
        logger.info("STEP 8: CREATE INDEXES")
        logger.info("=" * 80)

        key_patterns = ['NRO_SICOP', 'NUMERO_SICOP', 'NRO_CONTRATO',
                        'CEDULA', 'CODIGO', 'PROCEDIMIENTO', 'CARTEL']
        created = 0

        for table_name in self.results:
            if self.results[table_name] == 0:
                continue
            df = self.dataframes.get(table_name)
            if df is None:
                continue
            for col in df.columns:
                col_upper = col.upper()
                if any(p in col_upper for p in key_patterns):
                    safe_col = col.lower().replace(' ', '_').replace('"', '')
                    idx_name = f"idx_{self.schema}_{table_name}_{safe_col}"[:63]
                    try:
                        self._exec(
                            f'CREATE INDEX IF NOT EXISTS "{idx_name}" '
                            f'ON {self.schema}.{table_name} ("{col}");',
                            description=f"Index {table_name}({col})",
                        )
                        created += 1
                    except Exception:
                        pass

        logger.info("    Created %d indexes", created)

    def step_create_pipeline_metadata(self):
        """Create pipeline_runs metadata table."""
        logger.info("=" * 80)
        logger.info("STEP 9: PIPELINE METADATA")
        logger.info("=" * 80)

        self._exec(
            f"""CREATE TABLE IF NOT EXISTS {self.schema}.pipeline_runs (
                run_id SERIAL PRIMARY KEY,
                run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                source VARCHAR(200),
                institution_cedula VARCHAR(20),
                institution_name VARCHAR(200),
                dataset VARCHAR(100),
                records_loaded INT,
                status VARCHAR(50),
                duration_seconds DECIMAL(10,2),
                date_range VARCHAR(50),
                notes TEXT
            );""",
            description="Create pipeline_runs table",
        )

        duration = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
        total = sum(self.results.values())

        self._exec(
            f"""INSERT INTO {self.schema}.pipeline_runs
                (source, institution_cedula, institution_name, dataset,
                 records_loaded, status, duration_seconds, date_range, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            params=(
                'SICOP Datos Abiertos Portal',
                self.institucion_cedula,
                self.institucion_nombre,
                'ALL',
                total,
                'SUCCESS',
                duration,
                f"{self.start_date} - {self.end_date}",
                f"Tables: {', '.join(k for k,v in self.results.items() if v > 0)}"
            ),
            description="Log pipeline run",
        )

    def step_validate(self):
        """Print validation summary."""
        logger.info("=" * 80)
        logger.info("STEP 10: VALIDATION SUMMARY")
        logger.info("=" * 80)

        total = 0
        for table, count in sorted(self.results.items()):
            logger.info("  %-35s %8s rows", f"{self.schema}.{table}", f"{count:,}")
            total += count

        logger.info("  %-35s %8s rows", "TOTAL", f"{total:,}")
        logger.info("  Unique NRO_SICOP extracted: %d", len(self.matching_nro_sicop))
        self.results['total_records'] = total

    # ------------------------------------------------------------------
    # Orchestrator
    # ------------------------------------------------------------------
    def run(self) -> bool:
        self.start_time = datetime.now()

        logger.info("=" * 80)
        logger.info("SICOP LIVE EXTRACTION PIPELINE")
        logger.info("=" * 80)
        logger.info("Institution cedula  : %s", self.institucion_cedula)
        logger.info("Institution name    : %s", self.institucion_nombre)
        logger.info("Date range          : %s - %s", self.start_date, self.end_date)
        logger.info("Target schema       : %s", self.schema)
        logger.info("Database            : %s", self.db_config['database'])
        logger.info("Start time          : %s",
                     self.start_time.strftime('%Y-%m-%d %H:%M:%S'))

        try:
            # Phase 1: Extract contratos first (smaller, gives us NRO_SICOP)
            self.step_extract_contratos_first()

            # Phase 2: Extract solicitudes (filtered by institution)
            self.step_extract_solicitudes()

            # Phase 3: Extract detalle pliego (filtered by institution)
            self.step_extract_detalle_pliego()

            # Phase 4: Download & filter remaining datasets
            self.step_extract_related_datasets()

            # Phase 5: Save filtered CSVs
            self.step_save_raw_csv()

            # Phase 6-10: Database operations
            if not self.connect():
                return False

            self.step_create_schema()
            self.step_load_to_database()
            self.step_create_indexes()
            self.step_create_pipeline_metadata()
            self.step_validate()

            self.end_time = datetime.now()
            duration = (self.end_time - self.start_time).total_seconds()

            logger.info("=" * 80)
            logger.info("PIPELINE COMPLETE")
            logger.info("=" * 80)
            logger.info("Duration       : %.2f seconds (%.2f minutes)",
                        duration, duration / 60)
            logger.info("Total records  : %s",
                        f"{self.results.get('total_records', 0):,}")
            logger.info("Status         : SUCCESS")

            return True

        except Exception as exc:
            logger.error("Pipeline failed: %s", exc)
            return False

        finally:
            self.disconnect()


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description=f'SICOP Data Pipeline - {INSTITUCION_NOMBRE} (cedula {INSTITUCION_CEDULA})',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python pipeline.py
  python pipeline.py --start-date 01/01/2020 --end-date 29/05/2026
  python pipeline.py --cedula 3014042058
    python pipeline.py --cedula 2100042002 --nombre "Ministerio de Educacion Publica"
        """,
    )
    parser.add_argument(
        '--cedula', type=str, default=INSTITUCION_CEDULA,
        help=f'Institution cedula juridica (default: {INSTITUCION_CEDULA})',
    )
    parser.add_argument(
        '--nombre', type=str, default=INSTITUCION_NOMBRE,
        help=f'Institution name (default: {INSTITUCION_NOMBRE})',
    )
    parser.add_argument(
        '--start-date', type=str, default='01/01/2020',
        help='Start date DD/MM/YYYY (default: 01/01/2020)',
    )
    parser.add_argument(
        '--end-date', type=str, default=None,
        help='End date DD/MM/YYYY (default: today)',
    )
    parser.add_argument('--db-host', type=str,
                        default=_env('POSTGRES_HOST', 'localhost'))
    parser.add_argument('--db-port', type=int,
                        default=int(_env('POSTGRES_PORT', '5432')))
    parser.add_argument('--db-user', type=str,
                        default=_env('POSTGRES_USER', 'postgres'))
    parser.add_argument('--db-password', type=str,
                        default=_env('POSTGRES_PASSWORD', 'postgres'))
    parser.add_argument('--db-name', type=str,
                        default=_env('POSTGRES_DB', 'sicop_open_data'))

    args = parser.parse_args()

    db_config = {
        'host': args.db_host,
        'port': args.db_port,
        'database': args.db_name,
        'user': args.db_user,
        'password': args.db_password,
    }

    pipeline = MunicipalidadPipeline(
        institucion_cedula=args.cedula,
        institucion_nombre=args.nombre,
        start_date=args.start_date,
        end_date=args.end_date,
        db_config=db_config,
    )
    success = pipeline.run()
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
