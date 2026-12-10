"""
Observador de Gasto Público — Data Ingestion Pipelines
Curated ingestion from CSV/Excel/JSON files for each source system.
These pipelines are NOT scrapers — they consume pre-curated data exports.
"""

import csv
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import psycopg2.extras

from .database import (
    upsert_law,
    upsert_case,
    upsert_audit_finding,
    log_ingestion,
    get_connection,
    SCHEMA,
)

log = logging.getLogger(__name__)


def _hash_record(data: Dict) -> str:
    """Deterministic hash of a record for change detection."""
    serialized = json.dumps(data, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _safe_date(val) -> Optional[str]:
    """Convert various date formats to ISO string or None."""
    if pd.isna(val) or val is None or str(val).strip() == "":
        return None
    try:
        return pd.to_datetime(val, dayfirst=True).date().isoformat()
    except Exception:
        return None


def _safe_float(val) -> Optional[float]:
    """Parse numeric values, handling Costa Rican formatting."""
    if pd.isna(val) or val is None or str(val).strip() == "":
        return None
    try:
        cleaned = str(val).replace("¢", "").replace(",", "").strip()
        return float(cleaned)
    except ValueError:
        return None


def _safe_list(val) -> Optional[list]:
    """Parse a value into a list."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        val = val.strip()
        if val.startswith("["):
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                pass
        # Comma-separated
        return [x.strip() for x in val.split(",") if x.strip()]
    return None


# ─────────────────────────────────────────────────────────────────────────────
# SINALEVI (Laws) Ingestion
# ─────────────────────────────────────────────────────────────────────────────

# Expected column mapping: CSV column -> DB field
SINALEVI_COLUMN_MAP = {
    "id": "source_id",
    "numero_ley": "law_number",
    "titulo": "title",
    "subtitulo": "subtitle",
    "tipo": "law_type",
    "organo_emisor": "issuing_body",
    "fecha_publicacion": "publication_date",
    "fecha_vigencia": "effective_date",
    "referencia_gaceta": "gazette_reference",
    "estado": "status",
    "materia": "subject_area",
    "texto_completo": "full_text",
    "resumen": "summary",
    "articulos_clave": "key_articles",
    "leyes_relacionadas": "related_law_ids",
    "etiquetas": "tags",
}


def ingest_sinalevi(file_path: str, column_map: Dict[str, str] = None) -> Dict:
    """
    Ingest laws from a CSV/Excel file into observador.laws.

    Args:
        file_path: Path to the data file (CSV or Excel).
        column_map: Optional override for column name mapping.
    """
    path = Path(file_path)
    col_map = column_map or SINALEVI_COLUMN_MAP
    log.info("Ingesting SINALEVI data from %s", path.name)

    df = _read_file(path)
    if df is None or df.empty:
        log.warning("No data found in %s", path)
        return {"status": "failed", "error": "Empty file"}

    # Rename columns
    rename = {k: v for k, v in col_map.items() if k in df.columns}
    df = df.rename(columns=rename)

    stats = {"processed": 0, "inserted": 0, "updated": 0, "skipped": 0, "errored": 0}

    for _, row in df.iterrows():
        stats["processed"] += 1
        try:
            data = {
                "source_id": str(row.get("source_id", f"SINALEVI_{stats['processed']}")),
                "law_number": row.get("law_number"),
                "title": row.get("title", "Sin título"),
                "subtitle": row.get("subtitle"),
                "law_type": row.get("law_type"),
                "issuing_body": row.get("issuing_body"),
                "publication_date": _safe_date(row.get("publication_date")),
                "effective_date": _safe_date(row.get("effective_date")),
                "gazette_reference": row.get("gazette_reference"),
                "status": row.get("status", "vigente"),
                "subject_area": row.get("subject_area"),
                "full_text": row.get("full_text"),
                "summary": row.get("summary"),
                "key_articles": json.dumps(row.get("key_articles")) if row.get("key_articles") else None,
                "related_law_ids": _safe_list(row.get("related_law_ids")),
                "tags": _safe_list(row.get("tags")),
                "metadata": json.dumps({}),
                "source_hash": _hash_record(row.to_dict()),
            }
            upsert_law(data)
            stats["inserted"] += 1
        except Exception as e:
            stats["errored"] += 1
            log.warning("Error ingesting law row %d: %s", stats["processed"], e)

    log_ingestion("sinalevi", "file_load", **{
        "records_processed": stats["processed"],
        "records_inserted": stats["inserted"],
        "records_errored": stats["errored"],
        "status": "success",
        "metadata": {"file": str(path.name)},
    })

    log.info("SINALEVI ingestion: %s", stats)
    return stats


# ─────────────────────────────────────────────────────────────────────────────
# Nexus (Judicial Cases) Ingestion
# ─────────────────────────────────────────────────────────────────────────────

NEXUS_COLUMN_MAP = {
    "id": "source_id",
    "numero_expediente": "case_number",
    "tribunal": "court",
    "jurisdiccion": "jurisdiction",
    "tipo_caso": "case_type",
    "fecha_interposicion": "filing_date",
    "fecha_resolucion": "resolution_date",
    "estado": "status",
    "demandante": "plaintiff",
    "demandado": "defendant",
    "cedula_institucion": "institution_cedula",
    "nombre_institucion": "institution_name",
    "materia": "subject_matter",
    "resumen_resolucion": "resolution_summary",
    "texto_completo": "full_text",
    "monto_disputado": "amount_disputed",
    "moneda": "currency",
    "leyes_citadas": "related_law_ids",
    "procedimiento_sicop": "related_procedure",
    "etiquetas": "tags",
}


def ingest_nexus(file_path: str, column_map: Dict[str, str] = None) -> Dict:
    """Ingest judicial cases from a CSV/Excel file into observador.cases."""
    path = Path(file_path)
    col_map = column_map or NEXUS_COLUMN_MAP
    log.info("Ingesting Nexus data from %s", path.name)

    df = _read_file(path)
    if df is None or df.empty:
        return {"status": "failed", "error": "Empty file"}

    rename = {k: v for k, v in col_map.items() if k in df.columns}
    df = df.rename(columns=rename)

    stats = {"processed": 0, "inserted": 0, "updated": 0, "skipped": 0, "errored": 0}

    for _, row in df.iterrows():
        stats["processed"] += 1
        try:
            data = {
                "source_id": str(row.get("source_id", f"NEXUS_{stats['processed']}")),
                "case_number": row.get("case_number"),
                "court": row.get("court"),
                "jurisdiction": row.get("jurisdiction"),
                "case_type": row.get("case_type"),
                "filing_date": _safe_date(row.get("filing_date")),
                "resolution_date": _safe_date(row.get("resolution_date")),
                "status": row.get("status"),
                "plaintiff": row.get("plaintiff"),
                "defendant": row.get("defendant"),
                "institution_cedula": row.get("institution_cedula"),
                "institution_name": row.get("institution_name"),
                "subject_matter": row.get("subject_matter"),
                "resolution_summary": row.get("resolution_summary"),
                "full_text": row.get("full_text"),
                "amount_disputed": _safe_float(row.get("amount_disputed")),
                "currency": row.get("currency", "CRC"),
                "related_law_ids": _safe_list(row.get("related_law_ids")),
                "related_procedure": row.get("related_procedure"),
                "tags": _safe_list(row.get("tags")),
                "metadata": json.dumps({}),
                "source_hash": _hash_record(row.to_dict()),
            }
            upsert_case(data)
            stats["inserted"] += 1
        except Exception as e:
            stats["errored"] += 1
            log.warning("Error ingesting case row %d: %s", stats["processed"], e)

    log_ingestion("nexus", "file_load", **{
        "records_processed": stats["processed"],
        "records_inserted": stats["inserted"],
        "records_errored": stats["errored"],
        "status": "success",
        "metadata": {"file": str(path.name)},
    })

    log.info("Nexus ingestion: %s", stats)
    return stats


# ─────────────────────────────────────────────────────────────────────────────
# Contraloría (Audit Findings) Ingestion
# ─────────────────────────────────────────────────────────────────────────────

CONTRALORIA_COLUMN_MAP = {
    "id": "source_id",
    "numero_informe": "report_number",
    "titulo_informe": "report_title",
    "tipo_auditoria": "audit_type",
    "area_auditoria": "audit_area",
    "cedula_institucion": "institution_cedula",
    "nombre_institucion": "institution_name",
    "fecha_informe": "report_date",
    "periodo_fiscal": "fiscal_year",
    "numero_hallazgo": "finding_number",
    "titulo_hallazgo": "finding_title",
    "descripcion_hallazgo": "finding_description",
    "severidad": "severity",
    "monto_observado": "amount_observed",
    "moneda": "currency",
    "recomendacion": "recommendation",
    "estado_disposicion": "disposition_status",
    "fecha_limite": "disposition_deadline",
    "texto_completo": "full_text",
    "leyes_citadas": "laws_cited",
    "procedimientos_relacionados": "related_procedures",
    "etiquetas": "tags",
}


def ingest_contraloria(file_path: str, column_map: Dict[str, str] = None) -> Dict:
    """Ingest audit findings from a CSV/Excel file into observador.audit_findings."""
    path = Path(file_path)
    col_map = column_map or CONTRALORIA_COLUMN_MAP
    log.info("Ingesting Contraloría data from %s", path.name)

    df = _read_file(path)
    if df is None or df.empty:
        return {"status": "failed", "error": "Empty file"}

    rename = {k: v for k, v in col_map.items() if k in df.columns}
    df = df.rename(columns=rename)

    stats = {"processed": 0, "inserted": 0, "updated": 0, "skipped": 0, "errored": 0}

    for _, row in df.iterrows():
        stats["processed"] += 1
        try:
            data = {
                "source_id": str(row.get("source_id", f"CGR_{stats['processed']}")),
                "report_number": row.get("report_number"),
                "report_title": row.get("report_title", "Sin título"),
                "audit_type": row.get("audit_type"),
                "audit_area": row.get("audit_area"),
                "institution_cedula": row.get("institution_cedula"),
                "institution_name": row.get("institution_name"),
                "report_date": _safe_date(row.get("report_date")),
                "fiscal_year": int(row["fiscal_year"]) if row.get("fiscal_year") and not pd.isna(row.get("fiscal_year")) else None,
                "finding_number": row.get("finding_number"),
                "finding_title": row.get("finding_title"),
                "finding_description": row.get("finding_description"),
                "severity": row.get("severity"),
                "amount_observed": _safe_float(row.get("amount_observed")),
                "currency": row.get("currency", "CRC"),
                "recommendation": row.get("recommendation"),
                "disposition_status": row.get("disposition_status"),
                "disposition_deadline": _safe_date(row.get("disposition_deadline")),
                "full_text": row.get("full_text"),
                "laws_cited": _safe_list(row.get("laws_cited")),
                "related_procedures": _safe_list(row.get("related_procedures")),
                "tags": _safe_list(row.get("tags")),
                "metadata": json.dumps({}),
                "source_hash": _hash_record(row.to_dict()),
            }
            upsert_audit_finding(data)
            stats["inserted"] += 1
        except Exception as e:
            stats["errored"] += 1
            log.warning("Error ingesting audit row %d: %s", stats["processed"], e)

    log_ingestion("contraloria", "file_load", **{
        "records_processed": stats["processed"],
        "records_inserted": stats["inserted"],
        "records_errored": stats["errored"],
        "status": "success",
        "metadata": {"file": str(path.name)},
    })

    log.info("Contraloría ingestion: %s", stats)
    return stats


# ─────────────────────────────────────────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────────────────────────────────────────

def _read_file(path: Path) -> Optional[pd.DataFrame]:
    """Read CSV or Excel file into a DataFrame."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            # Try semicolon first (Costa Rican convention), fallback to comma
            try:
                df = pd.read_csv(path, sep=";", dtype=str, encoding="utf-8")
                if len(df.columns) <= 1:
                    df = pd.read_csv(path, sep=",", dtype=str, encoding="utf-8")
            except Exception:
                df = pd.read_csv(path, dtype=str, encoding="latin-1")
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(path, dtype=str)
        elif suffix == ".json":
            df = pd.read_json(path, dtype=str)
        else:
            log.error("Unsupported file format: %s", suffix)
            return None

        # Clean column names
        df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
        return df.dropna(how="all")
    except Exception as e:
        log.error("Failed to read %s: %s", path, e)
        return None
