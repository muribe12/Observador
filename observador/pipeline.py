"""
Observador de Gasto Público — CLI Pipeline Runner
Orchestrates: schema creation → ingestion → embedding → correlations.

Usage:
    python -m observador.pipeline init          # Create DB schema
    python -m observador.pipeline ingest        # Ingest all source files
    python -m observador.pipeline embed         # Build/update search index + embeddings
    python -m observador.pipeline correlate     # Run correlation engine
    python -m observador.pipeline full          # All steps above
"""

import argparse
import logging
import sys
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
log = logging.getLogger("observador.pipeline")

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


def cmd_init():
    """Create the observador schema and tables."""
    from observador.src.database import get_connection

    sql_path = Path(__file__).parent / "sql" / "01_schema.sql"
    if not sql_path.exists():
        log.error("Schema file not found: %s", sql_path)
        return False

    sql = sql_path.read_text(encoding="utf-8")

    with get_connection(autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)

    log.info("Schema 'observador' created successfully")
    return True


def cmd_ingest(data_dir: str = None):
    """Ingest data files from the data directory."""
    from observador.src.ingest import ingest_sinalevi, ingest_nexus, ingest_contraloria

    base = Path(data_dir) if data_dir else Path(__file__).parent / "data"
    results = {}

    # Ingest each source if files exist
    sources = [
        ("sinalevi", "sinalevi*.csv", ingest_sinalevi),
        ("sinalevi", "leyes*.csv", ingest_sinalevi),
        ("sinalevi", "laws*.csv", ingest_sinalevi),
        ("nexus", "nexus*.csv", ingest_nexus),
        ("nexus", "casos*.csv", ingest_nexus),
        ("nexus", "cases*.csv", ingest_nexus),
        ("contraloria", "contraloria*.csv", ingest_contraloria),
        ("contraloria", "hallazgos*.csv", ingest_contraloria),
        ("contraloria", "audit*.csv", ingest_contraloria),
    ]

    for source_name, pattern, ingest_fn in sources:
        for fpath in sorted(base.glob(pattern)):
            log.info("Found %s file: %s", source_name, fpath.name)
            result = ingest_fn(str(fpath))
            results[f"{source_name}:{fpath.name}"] = result

    # Also check for Excel files
    for source_name, pattern, ingest_fn in sources:
        xlsx_pattern = pattern.replace("*.csv", "*.xlsx")
        for fpath in sorted(base.glob(xlsx_pattern)):
            log.info("Found %s file: %s", source_name, fpath.name)
            result = ingest_fn(str(fpath))
            results[f"{source_name}:{fpath.name}"] = result

    if not results:
        log.warning("No data files found in %s. Expected patterns: sinalevi*.csv, nexus*.csv, contraloria*.csv", base)

    return results


def cmd_embed():
    """Build/update embeddings and Azure AI Search index."""
    from observador.src.database import get_documents_for_embedding
    from observador.src.embeddings import EmbeddingPipeline, SearchIndexManager

    # Ensure index exists
    mgr = SearchIndexManager()
    mgr.create_or_update_index()

    # Get documents and process
    docs = get_documents_for_embedding()
    log.info("Found %d documents to embed", len(docs))

    if not docs:
        log.info("No documents to embed")
        return 0

    pipeline = EmbeddingPipeline()
    count = pipeline.process_documents(docs)
    log.info("Embedded %d chunks", count)
    return count


def cmd_correlate():
    """Run the correlation engine."""
    from observador.src.correlations import CorrelationEngine

    engine = CorrelationEngine()
    return engine.run_all()


def cmd_full(data_dir: str = None):
    """Run the full pipeline: init → ingest → embed → correlate."""
    log.info("=" * 70)
    log.info("OBSERVADOR DE GASTO PÚBLICO — Full Pipeline")
    log.info("=" * 70)

    log.info("\n[1/4] Creating schema...")
    cmd_init()

    log.info("\n[2/4] Ingesting data...")
    cmd_ingest(data_dir)

    log.info("\n[3/4] Building embeddings...")
    cmd_embed()

    log.info("\n[4/4] Running correlation engine...")
    cmd_correlate()

    log.info("\nPipeline complete!")


def main():
    parser = argparse.ArgumentParser(description="Observador de Gasto Público Pipeline")
    parser.add_argument("command", choices=["init", "ingest", "embed", "correlate", "full"],
                        help="Pipeline command to run")
    parser.add_argument("--data-dir", default=None,
                        help="Directory containing source data files")
    args = parser.parse_args()

    commands = {
        "init": lambda: cmd_init(),
        "ingest": lambda: cmd_ingest(args.data_dir),
        "embed": lambda: cmd_embed(),
        "correlate": lambda: cmd_correlate(),
        "full": lambda: cmd_full(args.data_dir),
    }

    commands[args.command]()


if __name__ == "__main__":
    main()
