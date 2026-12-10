"""
SICOP Open Data - Loading Module
Loads transformed data into PostgreSQL schema sicop_3014042058
"""

import os
import pandas as pd
import psycopg2
from psycopg2 import sql
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Configure logging
log_dir = Path(__file__).parent.parent / 'logs'
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'loading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Database configuration
DB_CONFIG = {
    'host': os.getenv('POSTGRES_HOST', 'localhost'),
    'port': int(os.getenv('POSTGRES_PORT', '5432')),
    'database': os.getenv('POSTGRES_DB', 'sicop_open_data'),
    'user': os.getenv('POSTGRES_USER', 'postgres'),
    'password': os.getenv('POSTGRES_PASSWORD', 'postgres'),
}

SCHEMA_NAME = 'sicop_3014042058'
INSTITUCION_CEDULA = os.getenv('INSTITUCION_CEDULA', '3014042058')

# Load order (parent tables first)
LOAD_ORDER = [
    ('instituciones_compradoras', 'instituciones_compradoras.csv'),
    ('proveedores', 'proveedores.csv'),
    ('codigos_productos', 'codigos_productos.csv'),
    ('solicitud_contratacion', 'solicitud_contratacion.csv'),
    ('carteles', 'carteles.csv'),
    ('aclaraciones', 'aclaraciones.csv'),
    ('recursos', 'recursos.csv'),
    ('ofertas', 'ofertas.csv'),
    ('adjudicaciones', 'adjudicaciones.csv'),
    ('contratos', 'contratos.csv'),
    ('ordenes_pedido', 'ordenes_pedido.csv'),
    ('fact_procurement', 'fact_procurement.csv'),
]

# Column mapping: CSV column -> DB column for each table
TABLE_COLUMNS = {
    'instituciones_compradoras': [
        'cedula_institucion', 'nombre_institucion', 'sigla', 'estado'
    ],
    'proveedores': [
        'cedula_proveedor', 'nombre_proveedor', 'tipo_persona', 'estado', 'fecha_registro'
    ],
    'codigos_productos': [
        'nro_codigo', 'descripcion', 'tipo_categoria'
    ],
    'solicitud_contratacion': [
        'nro_sicop', 'cedula_institucion', 'descripcion_objeto',
        'fecha_tramite', 'fecha_firmeza', 'tipo_procedimiento',
        'estado_solicitud', 'presupuesto_estimado'
    ],
    'carteles': [
        'nro_sicop', 'nro_seq_sicop', 'titulo_cartel', 'descripcion_cartel',
        'fecha_publicacion', 'fecha_aperturas', 'estado_cartel'
    ],
    'aclaraciones': [
        'nro_sicop', 'fecha_aclaracion', 'tipo_aclaracion', 'descripcion_aclaracion'
    ],
    'recursos': [
        'nro_sicop', 'fecha_recurso', 'tipo_recurso', 'estado_recurso', 'descripcion_recurso'
    ],
    'ofertas': [
        'nro_oferta', 'nro_sicop', 'cedula_proveedor',
        'fecha_oferta', 'estado_oferta', 'monto_total_oferta'
    ],
    'adjudicaciones': [
        'nro_adjudicacion', 'nro_sicop', 'nro_oferta', 'cedula_proveedor',
        'fecha_adjudicacion', 'fecha_notificacion', 'estado_adjudicacion', 'monto_adjudicado'
    ],
    'contratos': [
        'nro_contrato', 'nro_sicop', 'nro_adjudicacion', 'cedula_institucion',
        'cedula_proveedor', 'fecha_contrato', 'fecha_firma',
        'estado_contrato', 'monto_contrato'
    ],
    'ordenes_pedido': [
        'nro_orden_pedido', 'nro_contrato', 'fecha_orden', 'estado_orden', 'monto_orden'
    ],
    'fact_procurement': [
        'nro_sicop', 'cedula_institucion', 'cedula_proveedor',
        'nro_contrato', 'nro_adjudicacion', 'tipo_procedimiento',
        'estado', 'monto', 'fecha_tramite', 'fecha_adjudicacion', 'fecha_contrato'
    ],
}


class SICOPLoader:
    """Load transformed data into PostgreSQL"""

    def __init__(self, db_config: Dict = None, input_dir: str = 'data/processed',
                 schema_name: str = SCHEMA_NAME):
        self.db_config = db_config or DB_CONFIG
        self.input_dir = Path(input_dir)
        self.schema_name = schema_name
        self.conn = None
        self.cursor = None
        self.load_stats = {}

    def connect(self) -> bool:
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            logger.info(f"Connected to {self.db_config['database']} at {self.db_config['host']}")
            return True
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False

    def disconnect(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        logger.info("Disconnected from database")

    def create_schema(self) -> bool:
        """Create schema by executing SQL script"""
        try:
            sql_file = Path(__file__).parent.parent / 'sql' / '01_create_schema.sql'
            if sql_file.exists():
                sql_content = sql_file.read_text(encoding='utf-8')
                # Execute each statement separately
                statements = [s.strip() for s in sql_content.split(';') if s.strip()
                              and not s.strip().startswith('--')]
                for stmt in statements:
                    if stmt:
                        try:
                            self.cursor.execute(stmt)
                        except Exception as e:
                            logger.warning(f"Statement warning: {e}")
                            self.conn.rollback()
                            continue
                self.conn.commit()
                logger.info(f"Schema {self.schema_name} created successfully")
                return True
            else:
                # Create schema directly
                self.cursor.execute(f"DROP SCHEMA IF EXISTS {self.schema_name} CASCADE")
                self.cursor.execute(f"CREATE SCHEMA {self.schema_name}")
                self.conn.commit()
                logger.info(f"Schema {self.schema_name} created (minimal)")
                return True
        except Exception as e:
            logger.error(f"Schema creation failed: {e}")
            self.conn.rollback()
            return False

    def load_table(self, table_name: str, csv_file: str) -> Tuple[bool, int]:
        """Load a single table from CSV into the schema"""
        filepath = self.input_dir / csv_file
        if not filepath.exists():
            logger.warning(f"File not found: {filepath}")
            return False, 0

        try:
            df = pd.read_csv(filepath, encoding='utf-8', low_memory=False)
            if df.empty:
                logger.warning(f"Empty file: {csv_file}")
                return False, 0

            # Normalize column names
            df.columns = [c.strip().lower().replace(' ', '_').replace('-', '_') for c in df.columns]

            # Get expected columns for this table
            expected_cols = TABLE_COLUMNS.get(table_name, [])
            if expected_cols:
                # Use only columns that exist in both CSV and schema
                available_cols = [c for c in expected_cols if c in df.columns]
                if not available_cols:
                    # Try with whatever columns are available
                    available_cols = list(df.columns)
                df = df[available_cols]
            else:
                available_cols = list(df.columns)

            # Replace NaN with None for proper NULL handling
            df = df.where(pd.notnull(df), None)

            # Build INSERT statement
            qualified_table = f"{self.schema_name}.{table_name}"
            cols = ', '.join(available_cols)
            placeholders = ', '.join(['%s'] * len(available_cols))
            insert_sql = f"INSERT INTO {qualified_table} ({cols}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"

            # Check if table exists; if not, create dynamically
            self.cursor.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = %s AND table_name = %s
                )
            """, (self.schema_name, table_name))
            table_exists = self.cursor.fetchone()[0]

            if not table_exists:
                # Create table dynamically from DataFrame dtypes
                col_defs = []
                for col in available_cols:
                    dtype = df[col].dtype
                    if dtype in ('int64', 'int32'):
                        col_defs.append(f"{col} BIGINT")
                    elif dtype in ('float64', 'float32'):
                        col_defs.append(f"{col} DECIMAL(18,2)")
                    elif 'datetime' in str(dtype):
                        col_defs.append(f"{col} DATE")
                    else:
                        col_defs.append(f"{col} TEXT")
                create_sql = f"CREATE TABLE {qualified_table} ({', '.join(col_defs)})"
                self.cursor.execute(create_sql)
                self.conn.commit()
                logger.info(f"Created table {qualified_table} dynamically")

            # Batch insert
            records = [tuple(row) for row in df.values]
            batch_size = 1000
            total_loaded = 0

            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                try:
                    self.cursor.executemany(insert_sql, batch)
                    self.conn.commit()
                    total_loaded += len(batch)
                except Exception as e:
                    logger.warning(f"Batch insert error at row {i}: {e}")
                    self.conn.rollback()
                    # Try row by row for this batch
                    for record in batch:
                        try:
                            self.cursor.execute(insert_sql, record)
                            self.conn.commit()
                            total_loaded += 1
                        except Exception as row_e:
                            self.conn.rollback()
                            continue

            self.load_stats[table_name] = {
                'records_loaded': total_loaded,
                'records_total': len(records),
                'status': 'success'
            }
            logger.info(f"  [OK] {table_name}: {total_loaded}/{len(records)} records loaded")
            return True, total_loaded

        except Exception as e:
            logger.error(f"Failed to load {table_name}: {e}")
            self.load_stats[table_name] = {'status': 'failed', 'error': str(e)}
            return False, 0

    def log_pipeline_run(self, dataset: str, records: int, status: str,
                         duration: float, notes: str = ''):
        """Log pipeline run metadata"""
        try:
            self.cursor.execute(f"""
                INSERT INTO {self.schema_name}.pipeline_runs
                (source, dataset, records_extracted, records_loaded, status, duration_seconds, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                'SICOP Datos Abiertos',
                dataset,
                records,
                records,
                status,
                duration,
                notes
            ))
            self.conn.commit()
        except Exception as e:
            logger.warning(f"Failed to log pipeline run: {e}")
            self.conn.rollback()

    def load_all(self) -> Dict:
        """Load all datasets into the schema"""
        logger.info(f"\n{'=' * 80}")
        logger.info(f"LOADING PHASE - Schema: {self.schema_name}")
        logger.info(f"{'=' * 80}")

        results = {}
        total_records = 0

        for table_name, csv_file in LOAD_ORDER:
            start = datetime.now()
            success, count = self.load_table(table_name, csv_file)
            duration = (datetime.now() - start).total_seconds()

            results[table_name] = success
            total_records += count

            if success:
                self.log_pipeline_run(table_name, count, 'SUCCESS', duration)
            else:
                self.log_pipeline_run(table_name, 0, 'SKIPPED', duration, 'No data or file not found')

        # Summary
        logger.info(f"\n{'=' * 80}")
        logger.info("LOADING SUMMARY")
        logger.info(f"{'=' * 80}")
        for table, stats in self.load_stats.items():
            status = stats.get('status', 'unknown')
            loaded = stats.get('records_loaded', 0)
            logger.info(f"  [{status.upper()}] {table}: {loaded} records")
        logger.info(f"\nTotal records loaded: {total_records}")

        return results
