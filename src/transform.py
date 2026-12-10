"""
SICOP Open Data - Transformation Module
Cleans, normalizes, and validates extracted data for institution 3014042058
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
from typing import Dict, Optional
from streamlit_app.display_values import normalize_numeric_series, normalize_text_series

# Configure logging
log_dir = Path(__file__).parent.parent / 'logs'
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / 'transformation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Date columns per dataset for type conversion
DATE_COLUMNS = {
    'solicitud_contratacion': ['fecha_tramite', 'fecha_firmeza'],
    'carteles': ['fecha_publicacion', 'fecha_aperturas'],
    'aclaraciones': ['fecha_aclaracion'],
    'recursos': ['fecha_recurso'],
    'ofertas': ['fecha_oferta'],
    'adjudicaciones': ['fecha_adjudicacion', 'fecha_notificacion'],
    'contratos': ['fecha_contrato', 'fecha_firma'],
    'ordenes_pedido': ['fecha_orden'],
    'proveedores': ['fecha_registro'],
}

# Numeric columns per dataset
NUMERIC_COLUMNS = {
    'solicitud_contratacion': ['presupuesto_estimado'],
    'ofertas': ['monto_total_oferta'],
    'adjudicaciones': ['monto_adjudicado'],
    'contratos': ['monto_contrato'],
    'ordenes_pedido': ['monto_orden'],
}

# Key / primary columns to deduplicate on
PK_COLUMNS = {
    'solicitud_contratacion': ['nro_sicop'],
    'carteles': ['nro_sicop', 'nro_seq_sicop'],
    'ofertas': ['nro_oferta'],
    'adjudicaciones': ['nro_adjudicacion'],
    'contratos': ['nro_contrato'],
    'ordenes_pedido': ['nro_orden_pedido'],
    'instituciones_compradoras': ['cedula_institucion'],
    'proveedores': ['cedula_proveedor'],
    'codigos_productos': ['nro_codigo'],
}


class SICOPTransformer:
    """Transform and clean extracted SICOP data"""

    def __init__(self, input_dir: str = 'data/raw', output_dir: str = 'data/processed'):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.transform_stats = {}

    def normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize column names to lowercase with underscores"""
        df.columns = [
            c.strip().lower().replace(' ', '_').replace('-', '_')
            for c in df.columns
        ]
        return df

    def clean_strings(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize source text without converting missing values to literal strings."""
        for col in df.select_dtypes(include=['object', 'string']).columns:
            df[col] = normalize_text_series(df[col], field=col)
        return df

    def convert_dates(self, df: pd.DataFrame, dataset_key: str) -> pd.DataFrame:
        """Convert date columns to proper datetime types"""
        date_cols = DATE_COLUMNS.get(dataset_key, [])
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce', dayfirst=True)
        return df

    def convert_numerics(self, df: pd.DataFrame, dataset_key: str) -> pd.DataFrame:
        """Convert numeric columns to proper types"""
        num_cols = NUMERIC_COLUMNS.get(dataset_key, [])
        for col in num_cols:
            if col in df.columns:
                df[col] = normalize_numeric_series(
                    df[col].astype("string").str.replace(',', '').str.replace(' ', ''),
                    field=col,
                )
        return df

    def deduplicate(self, df: pd.DataFrame, dataset_key: str) -> pd.DataFrame:
        """Remove duplicate rows based on primary key columns"""
        pk_cols = PK_COLUMNS.get(dataset_key)
        if pk_cols:
            existing_cols = [c for c in pk_cols if c in df.columns]
            if existing_cols:
                before = len(df)
                df = df.drop_duplicates(subset=existing_cols, keep='last')
                removed = before - len(df)
                if removed > 0:
                    logger.info(f"  Removed {removed} duplicates from {dataset_key}")
        return df

    def transform_dataset(self, dataset_key: str) -> Optional[pd.DataFrame]:
        """Transform a single dataset"""
        from src.extract import DATASETS
        dataset_info = DATASETS[dataset_key]
        filename = dataset_info['filename']
        filepath = self.input_dir / filename

        if not filepath.exists():
            logger.warning(f"Raw file not found: {filepath}")
            return None

        logger.info(f"Transforming: {dataset_info['name']}")

        try:
            df = pd.read_csv(filepath, encoding='utf-8', low_memory=False)
            initial_count = len(df)

            if df.empty:
                logger.warning(f"Empty dataset: {dataset_key}")
                return df

            # Apply transformations
            df = self.normalize_columns(df)
            df = self.clean_strings(df)
            df = self.convert_dates(df, dataset_key)
            df = self.convert_numerics(df, dataset_key)
            df = self.deduplicate(df, dataset_key)

            final_count = len(df)

            # Save processed data
            output_path = self.output_dir / filename
            df.to_csv(output_path, index=False, encoding='utf-8')

            self.transform_stats[dataset_key] = {
                'input_records': initial_count,
                'output_records': final_count,
                'removed': initial_count - final_count,
                'status': 'success'
            }

            logger.info(f"  {initial_count} -> {final_count} records (removed {initial_count - final_count})")
            return df

        except Exception as e:
            logger.error(f"Transformation failed for {dataset_key}: {e}")
            self.transform_stats[dataset_key] = {'status': 'failed', 'error': str(e)}
            return None

    def build_fact_table(self) -> Optional[pd.DataFrame]:
        """Build fact_procurement from transformed operational tables"""
        logger.info("Building fact_procurement table...")

        try:
            sc_path = self.output_dir / 'solicitud_contratacion.csv'
            adj_path = self.output_dir / 'adjudicaciones.csv'
            cont_path = self.output_dir / 'contratos.csv'

            fact_rows = []

            # Start from solicitudes
            if sc_path.exists():
                sc = pd.read_csv(sc_path, low_memory=False)
                sc.columns = [c.strip().lower() for c in sc.columns]

                for _, row in sc.iterrows():
                    fact_rows.append({
                        'nro_sicop': row.get('nro_sicop'),
                        'cedula_institucion': row.get('cedula_institucion'),
                        'tipo_procedimiento': row.get('tipo_procedimiento'),
                        'estado': row.get('estado_solicitud'),
                        'monto': row.get('presupuesto_estimado'),
                        'fecha_tramite': row.get('fecha_tramite'),
                    })

            # Enrich with adjudicaciones
            if adj_path.exists():
                adj = pd.read_csv(adj_path, low_memory=False)
                adj.columns = [c.strip().lower() for c in adj.columns]
                adj_lookup = adj.set_index('nro_sicop') if 'nro_sicop' in adj.columns else pd.DataFrame()

                for fact in fact_rows:
                    nro = fact.get('nro_sicop')
                    if nro and nro in adj_lookup.index:
                        match = adj_lookup.loc[nro]
                        if isinstance(match, pd.DataFrame):
                            match = match.iloc[0]
                        fact['nro_adjudicacion'] = match.get('nro_adjudicacion')
                        fact['cedula_proveedor'] = match.get('cedula_proveedor')
                        fact['fecha_adjudicacion'] = match.get('fecha_adjudicacion')
                        if pd.notna(match.get('monto_adjudicado')):
                            fact['monto'] = match.get('monto_adjudicado')

            # Enrich with contratos
            if cont_path.exists():
                cont = pd.read_csv(cont_path, low_memory=False)
                cont.columns = [c.strip().lower() for c in cont.columns]
                cont_lookup = cont.set_index('nro_sicop') if 'nro_sicop' in cont.columns else pd.DataFrame()

                for fact in fact_rows:
                    nro = fact.get('nro_sicop')
                    if nro and nro in cont_lookup.index:
                        match = cont_lookup.loc[nro]
                        if isinstance(match, pd.DataFrame):
                            match = match.iloc[0]
                        fact['nro_contrato'] = match.get('nro_contrato')
                        fact['fecha_contrato'] = match.get('fecha_contrato')
                        if not fact.get('cedula_proveedor'):
                            fact['cedula_proveedor'] = match.get('cedula_proveedor')

            if fact_rows:
                fact_df = pd.DataFrame(fact_rows)
                output_path = self.output_dir / 'fact_procurement.csv'
                fact_df.to_csv(output_path, index=False, encoding='utf-8')
                logger.info(f"Built fact_procurement: {len(fact_df)} records")
                self.transform_stats['fact_procurement'] = {
                    'output_records': len(fact_df),
                    'status': 'success'
                }
                return fact_df
            else:
                logger.warning("No data available to build fact table")
                return None

        except Exception as e:
            logger.error(f"Failed to build fact table: {e}")
            return None

    def transform_all(self) -> Dict:
        """Transform all datasets"""
        from src.extract import DATASETS

        logger.info(f"\n{'=' * 80}")
        logger.info("TRANSFORMATION PHASE")
        logger.info(f"{'=' * 80}")

        results = {}
        for dataset_key in DATASETS:
            df = self.transform_dataset(dataset_key)
            results[dataset_key] = df is not None and not df.empty if df is not None else False

        # Build fact table
        self.build_fact_table()

        # Print summary
        logger.info(f"\n{'=' * 80}")
        logger.info("TRANSFORMATION SUMMARY")
        logger.info(f"{'=' * 80}")
        for key, stats in self.transform_stats.items():
            status = stats.get('status', 'unknown')
            records = stats.get('output_records', 0)
            logger.info(f"  [{status.upper()}] {key}: {records} records")

        return results
