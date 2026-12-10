"""
SICOP Open Data - End-to-End Pipeline for Municipalidad de San Jose
Cedula Juridica: 3014042058
Source: https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp

Pipeline steps:
  1. EXTRACT  - Pull data from SICOP portal / public schema for institution 3014042058
  2. TRANSFORM - Clean, normalize, deduplicate
  3. LOAD     - Create schema sicop_3014042058 and load into PostgreSQL (sicop_open_data)
"""

import os
import sys
import logging
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

load_dotenv()

from src.extract import SICOPExtractor
from src.transform import SICOPTransformer
from src.load import SICOPLoader, DB_CONFIG

# Configure logging
log_dir = Path(__file__).parent.parent / 'logs'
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

INSTITUCION_CEDULA = os.getenv('INSTITUCION_CEDULA', '3014042058')
INSTITUCION_NOMBRE = os.getenv('INSTITUCION_NOMBRE', 'Municipalidad de San Jose')
SCHEMA_NAME = f"sicop_{INSTITUCION_CEDULA}"


class MunicipalidadPipeline:
    """End-to-end ETL pipeline for Municipalidad de San Jose"""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.results = {
            'extraction': {},
            'transformation': {},
            'loading': {},
        }

    def print_banner(self):
        """Print pipeline banner"""
        print(f"\n{'=' * 80}")
        print(f"  SICOP DATA PIPELINE - {INSTITUCION_NOMBRE}")
        print(f"  Cedula Juridica: {INSTITUCION_CEDULA}")
        print(f"  Target Schema: {SCHEMA_NAME}")
        print(f"  Database: {DB_CONFIG['database']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")
        print(f"  Source: SICOP Datos Abiertos")
        print(f"{'=' * 80}\n")

    def run_extraction(self) -> bool:
        """Phase 1: Extract data from SICOP"""
        print(f"\n{'=' * 80}")
        print(f"  PHASE 1: EXTRACTION")
        print(f"{'=' * 80}")

        try:
            extractor = SICOPExtractor(
                institucion_cedula=INSTITUCION_CEDULA,
                output_dir='data/raw'
            )
            self.results['extraction'] = extractor.extract_all(db_config=DB_CONFIG)

            success_count = sum(1 for v in self.results['extraction'].values() if v)
            total = len(self.results['extraction'])
            print(f"\n  Extraction: {success_count}/{total} datasets extracted")
            return success_count > 0

        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            return False

    def run_transformation(self) -> bool:
        """Phase 2: Transform extracted data"""
        print(f"\n{'=' * 80}")
        print(f"  PHASE 2: TRANSFORMATION")
        print(f"{'=' * 80}")

        try:
            transformer = SICOPTransformer(
                input_dir='data/raw',
                output_dir='data/processed'
            )
            self.results['transformation'] = transformer.transform_all()
            return True

        except Exception as e:
            logger.error(f"Transformation failed: {e}")
            return False

    def run_loading(self) -> bool:
        """Phase 3: Load into PostgreSQL"""
        print(f"\n{'=' * 80}")
        print(f"  PHASE 3: LOADING INTO {SCHEMA_NAME}")
        print(f"{'=' * 80}")

        try:
            loader = SICOPLoader(
                db_config=DB_CONFIG,
                input_dir='data/processed',
                schema_name=SCHEMA_NAME
            )

            if not loader.connect():
                return False

            try:
                # Create schema and tables
                if not loader.create_schema():
                    return False

                # Load all tables
                self.results['loading'] = loader.load_all()

                success_count = sum(1 for v in self.results['loading'].values() if v)
                total = len(self.results['loading'])
                print(f"\n  Loading: {success_count}/{total} tables loaded")
                return success_count > 0

            finally:
                loader.disconnect()

        except Exception as e:
            logger.error(f"Loading failed: {e}")
            return False

    def run(self) -> bool:
        """Execute the full pipeline"""
        self.start_time = datetime.now()
        self.print_banner()

        # Phase 1: Extract
        if not self.run_extraction():
            logger.error("Extraction phase failed - aborting pipeline")
            return False

        # Phase 2: Transform
        if not self.run_transformation():
            logger.error("Transformation phase failed - aborting pipeline")
            return False

        # Phase 3: Load
        if not self.run_loading():
            logger.error("Loading phase failed")
            return False

        self.end_time = datetime.now()
        duration = (self.end_time - self.start_time).total_seconds()

        print(f"\n{'=' * 80}")
        print(f"  PIPELINE COMPLETE")
        print(f"{'=' * 80}")
        print(f"  Duration: {duration:.2f} seconds ({duration / 60:.1f} minutes)")
        print(f"  Schema: {SCHEMA_NAME}")
        print(f"  Database: {DB_CONFIG['database']}")
        print(f"{'=' * 80}\n")

        return True


def main():
    """Entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description=f'SICOP Data Pipeline - {INSTITUCION_NOMBRE} ({INSTITUCION_CEDULA})'
    )
    parser.add_argument('--extract-only', action='store_true',
                        help='Run extraction phase only')
    parser.add_argument('--transform-only', action='store_true',
                        help='Run transformation phase only')
    parser.add_argument('--load-only', action='store_true',
                        help='Run loading phase only')

    args = parser.parse_args()

    pipeline = MunicipalidadPipeline()

    if args.extract_only:
        success = pipeline.run_extraction()
    elif args.transform_only:
        success = pipeline.run_transformation()
    elif args.load_only:
        success = pipeline.run_loading()
    else:
        success = pipeline.run()

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
