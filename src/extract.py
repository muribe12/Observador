"""
SICOP Open Data - Extraction Module
Downloads CSV data from SICOP Datos Abiertos portal for institution 3014042058
Source: https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp
"""

import requests
import pandas as pd
import logging
import time
import os
from io import StringIO
from pathlib import Path
from typing import Dict, Optional
from dotenv import load_dotenv

load_dotenv()

# Configure logging
log_dir = Path(__file__).parent.parent / 'logs'
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'extraction.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# SICOP Portal Configuration
SICOP_BASE_URL = "https://www.sicop.go.cr"
SICOP_DATA_PORTAL = "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp"

# Download endpoints for SICOP Datos Abiertos
# These are the CSV export endpoints for each dataset
SICOP_DOWNLOAD_ENDPOINTS = {
    'solicitud_contratacion': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptSolicitudContratacion.jsp",
    'carteles': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptDetalleCarteles.jsp",
    'aclaraciones': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptAclaraciones.jsp",
    'recursos': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptRecursos.jsp",
    'ofertas': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptOfertas.jsp",
    'adjudicaciones': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptAdjudicaciones.jsp",
    'contratos': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptContratos.jsp",
    'ordenes_pedido': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptOrdenesPedido.jsp",
    'instituciones_compradoras': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptInstitucionesCompradoras.jsp",
    'proveedores': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptProveedores.jsp",
    'codigos_productos': f"{SICOP_BASE_URL}/moduloPcont/pcont/rp/rptCatalogoBienesServicios.jsp",
}

# Configuration
BATCH_SIZE = int(os.getenv('BATCH_SIZE', '10000'))
RETRY_ATTEMPTS = int(os.getenv('RETRY_ATTEMPTS', '3'))
RETRY_DELAY = int(os.getenv('RETRY_DELAY', '5'))
REQUEST_TIMEOUT = 120  # 2 min per request for large datasets

INSTITUCION_CEDULA = os.getenv('INSTITUCION_CEDULA', '3014042058')

# Dataset definitions
DATASETS = {
    'solicitud_contratacion': {
        'name': 'Solicitud de Contratación',
        'date_field': 'FECHA_TRAMITE',
        'filename': 'solicitud_contratacion.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'carteles': {
        'name': 'Detalle Pliego de Condiciones',
        'date_field': 'FECHA_PUBLICACION',
        'filename': 'carteles.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'aclaraciones': {
        'name': 'Aclaraciones',
        'date_field': 'FECHA_ACLARACION',
        'filename': 'aclaraciones.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'recursos': {
        'name': 'Recursos',
        'date_field': 'FECHA_RECURSO',
        'filename': 'recursos.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'ofertas': {
        'name': 'Ofertas',
        'date_field': 'FECHA_OFERTA',
        'filename': 'ofertas.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'adjudicaciones': {
        'name': 'Adjudicaciones en Firme',
        'date_field': 'FECHA_ADJUDICACION',
        'filename': 'adjudicaciones.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'contratos': {
        'name': 'Contratos',
        'date_field': 'FECHA_CONTRATO',
        'filename': 'contratos.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'ordenes_pedido': {
        'name': 'Ordenes de Pedido',
        'date_field': 'FECHA_ORDEN',
        'filename': 'ordenes_pedido.csv',
        'filter_field': None,
    },
    'instituciones_compradoras': {
        'name': 'Instituciones Compradoras',
        'date_field': None,
        'filename': 'instituciones_compradoras.csv',
        'filter_field': 'CEDULA_INSTITUCION',
    },
    'proveedores': {
        'name': 'Proveedores',
        'date_field': 'FECHA_REGISTRO',
        'filename': 'proveedores.csv',
        'filter_field': None,
    },
    'codigos_productos': {
        'name': 'Catálogo de Bienes y Servicios',
        'date_field': None,
        'filename': 'codigos_productos.csv',
        'filter_field': None,
    },
}


class SICOPExtractor:
    """Extract data from SICOP open data portal for a specific institution"""

    def __init__(self, institucion_cedula: str = INSTITUCION_CEDULA,
                 output_dir: str = 'data/raw'):
        self.institucion_cedula = institucion_cedula
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'SICOP-ETL/2.0 (Municipalidad San Jose Pipeline)',
            'Accept': 'text/csv, text/plain, */*',
        })
        self.extraction_stats = {}

    def fetch_with_retry(self, url: str, params: Dict = None,
                         method: str = 'GET') -> Optional[requests.Response]:
        """Fetch URL with retry logic"""
        for attempt in range(RETRY_ATTEMPTS):
            try:
                logger.info(f"Fetching: {url} (attempt {attempt + 1}/{RETRY_ATTEMPTS})")
                if method == 'POST':
                    response = self.session.post(url, data=params, timeout=REQUEST_TIMEOUT)
                else:
                    response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < RETRY_ATTEMPTS - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                else:
                    logger.error(f"Failed to fetch {url} after {RETRY_ATTEMPTS} attempts")
                    return None

    def extract_dataset_from_portal(self, dataset_key: str) -> Optional[pd.DataFrame]:
        """
        Attempt to download CSV data directly from SICOP portal.
        Falls back to extracting from the existing public schema if portal is unavailable.
        """
        dataset_info = DATASETS[dataset_key]
        endpoint = SICOP_DOWNLOAD_ENDPOINTS.get(dataset_key)
        if not endpoint:
            logger.warning(f"No endpoint for {dataset_key}")
            return None

        logger.info(f"Downloading: {dataset_info['name']} from SICOP portal")

        params = {
            'formato': 'csv',
            'cedulaInstitucion': self.institucion_cedula,
        }

        response = self.fetch_with_retry(endpoint, params=params, method='POST')
        if response and response.status_code == 200:
            content_type = response.headers.get('Content-Type', '')
            if 'csv' in content_type or 'text' in content_type or 'octet' in content_type:
                try:
                    df = pd.read_csv(StringIO(response.text), encoding='utf-8', sep=None, engine='python')
                    if not df.empty:
                        logger.info(f"Downloaded {len(df)} records for {dataset_key}")
                        return df
                except Exception as e:
                    logger.warning(f"Failed to parse CSV for {dataset_key}: {e}")

        logger.info(f"Portal download not available for {dataset_key}, will use database source")
        return None

    def extract_dataset_from_db(self, dataset_key: str, db_config: Dict) -> Optional[pd.DataFrame]:
        """
        Extract dataset from existing public schema in sicop_open_data database.
        This is the primary extraction method - pulls data from the already-loaded
        public schema tables filtered by institution cedula.
        """
        import psycopg2

        dataset_info = DATASETS[dataset_key]
        filter_field = dataset_info.get('filter_field')
        table_name = dataset_key

        logger.info(f"Extracting {dataset_info['name']} from public.{table_name}")

        try:
            conn = psycopg2.connect(**db_config)
            
            # Check if table exists
            cur = conn.cursor()
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = %s
                )
            """, (table_name,))
            exists = cur.fetchone()[0]
            
            if not exists:
                logger.warning(f"Table public.{table_name} not found")
                cur.close()
                conn.close()
                return None

            # Build query with institution filter
            if filter_field and filter_field == 'CEDULA_INSTITUCION':
                query = f"SELECT * FROM public.{table_name} WHERE {filter_field.lower()} = %s"
                df = pd.read_sql_query(query, conn, params=(self.institucion_cedula,))
            elif dataset_key == 'ordenes_pedido':
                # Orders linked through contracts
                query = f"""
                    SELECT op.* FROM public.ordenes_pedido op
                    INNER JOIN public.contratos c ON op.nro_contrato = c.nro_contrato
                    WHERE c.cedula_institucion = %s
                """
                df = pd.read_sql_query(query, conn, params=(self.institucion_cedula,))
            elif dataset_key == 'proveedores':
                # Providers linked through offers, awards, or contracts
                query = f"""
                    SELECT DISTINCT p.* FROM public.proveedores p
                    WHERE p.cedula_proveedor IN (
                        SELECT DISTINCT cedula_proveedor FROM public.ofertas
                        WHERE nro_sicop IN (
                            SELECT nro_sicop FROM public.solicitud_contratacion
                            WHERE cedula_institucion = %s
                        )
                        UNION
                        SELECT DISTINCT cedula_proveedor FROM public.contratos
                        WHERE cedula_institucion = %s
                    )
                """
                df = pd.read_sql_query(query, conn, params=(self.institucion_cedula, self.institucion_cedula))
            elif dataset_key == 'codigos_productos':
                # All product codes (reference table)
                query = f"SELECT * FROM public.{table_name}"
                df = pd.read_sql_query(query, conn)
            else:
                # Try filtering by cedula, fallback to nro_sicop linkage
                query = f"""
                    SELECT t.* FROM public.{table_name} t
                    WHERE EXISTS (
                        SELECT 1 FROM public.solicitud_contratacion sc
                        WHERE sc.nro_sicop = t.nro_sicop
                        AND sc.cedula_institucion = %s
                    )
                """
                try:
                    df = pd.read_sql_query(query, conn, params=(self.institucion_cedula,))
                except Exception:
                    query = f"SELECT * FROM public.{table_name}"
                    df = pd.read_sql_query(query, conn)

            conn.close()

            if df is not None and not df.empty:
                logger.info(f"Extracted {len(df)} records for {dataset_key}")
                return df
            else:
                logger.warning(f"No data found for {dataset_key} with cedula {self.institucion_cedula}")
                return pd.DataFrame()

        except Exception as e:
            logger.error(f"Database extraction failed for {dataset_key}: {e}")
            return None

    def save_raw_data(self, df: pd.DataFrame, dataset_key: str) -> bool:
        """Save extracted data to raw CSV"""
        if df is None or df.empty:
            logger.warning(f"No data to save for {dataset_key}")
            return False

        filename = DATASETS[dataset_key]['filename']
        filepath = self.output_dir / filename

        try:
            df.to_csv(filepath, index=False, encoding='utf-8')
            logger.info(f"Saved {len(df)} records to {filepath}")
            self.extraction_stats[dataset_key] = {
                'records': len(df),
                'file': str(filepath),
                'status': 'success'
            }
            return True
        except Exception as e:
            logger.error(f"Failed to save {dataset_key}: {e}")
            self.extraction_stats[dataset_key] = {
                'records': 0,
                'file': str(filepath),
                'status': 'failed',
                'error': str(e)
            }
            return False

    def extract_all(self, db_config: Dict) -> Dict:
        """
        Extract all datasets for the institution.
        Strategy: Try SICOP portal first, fall back to public schema.
        """
        logger.info(f"\n{'=' * 80}")
        logger.info(f"EXTRACTION: Institution {self.institucion_cedula}")
        logger.info(f"{'=' * 80}")

        results = {}
        for dataset_key in DATASETS:
            logger.info(f"\n--- Processing: {DATASETS[dataset_key]['name']} ---")

            # Try portal download first
            df = self.extract_dataset_from_portal(dataset_key)

            # Fall back to database extraction
            if df is None or df.empty:
                df = self.extract_dataset_from_db(dataset_key, db_config)

            # Save raw data
            if df is not None and not df.empty:
                success = self.save_raw_data(df, dataset_key)
                results[dataset_key] = success
            else:
                results[dataset_key] = False
                logger.warning(f"No data extracted for {dataset_key}")

        # Print summary
        logger.info(f"\n{'=' * 80}")
        logger.info("EXTRACTION SUMMARY")
        logger.info(f"{'=' * 80}")
        for key, success in results.items():
            status = "OK" if success else "SKIP/FAIL"
            records = self.extraction_stats.get(key, {}).get('records', 0)
            logger.info(f"  [{status}] {DATASETS[key]['name']}: {records} records")

        return results
