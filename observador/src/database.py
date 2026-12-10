"""
Observador de Gasto Público — Database Access Layer
Thin wrapper over psycopg2 for the observador schema.
"""

import logging
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

import psycopg2
import psycopg2.extras

from .config import db_config

log = logging.getLogger(__name__)

SCHEMA = "observador"


@contextmanager
def get_connection(autocommit: bool = False):
    """Yield a psycopg2 connection; auto-close on exit."""
    conn = psycopg2.connect(**db_config.connection_params)
    conn.autocommit = autocommit
    try:
        yield conn
    finally:
        conn.close()


def execute_query(query: str, params: tuple = (), fetch: bool = True) -> List[Dict]:
    """Run a read query and return list of dicts."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            if fetch:
                return [dict(row) for row in cur.fetchall()]
            conn.commit()
            return []


def execute_write(query: str, params: tuple = ()) -> int:
    """Run an INSERT/UPDATE/DELETE and return affected row count."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            conn.commit()
            return cur.rowcount


def upsert_law(data: Dict[str, Any]) -> int:
    """Insert or update a law record. Returns the law_id."""
    query = f"""
        INSERT INTO {SCHEMA}.laws
            (source_id, law_number, title, subtitle, law_type, issuing_body,
             publication_date, effective_date, gazette_reference, status,
             subject_area, full_text, summary, key_articles, related_law_ids,
             tags, metadata, source_hash)
        VALUES
            (%(source_id)s, %(law_number)s, %(title)s, %(subtitle)s, %(law_type)s,
             %(issuing_body)s, %(publication_date)s, %(effective_date)s,
             %(gazette_reference)s, %(status)s, %(subject_area)s, %(full_text)s,
             %(summary)s, %(key_articles)s, %(related_law_ids)s, %(tags)s,
             %(metadata)s, %(source_hash)s)
        ON CONFLICT (source_id) DO UPDATE SET
            law_number = EXCLUDED.law_number,
            title = EXCLUDED.title,
            subtitle = EXCLUDED.subtitle,
            law_type = EXCLUDED.law_type,
            issuing_body = EXCLUDED.issuing_body,
            publication_date = EXCLUDED.publication_date,
            effective_date = EXCLUDED.effective_date,
            gazette_reference = EXCLUDED.gazette_reference,
            status = EXCLUDED.status,
            subject_area = EXCLUDED.subject_area,
            full_text = EXCLUDED.full_text,
            summary = EXCLUDED.summary,
            key_articles = EXCLUDED.key_articles,
            related_law_ids = EXCLUDED.related_law_ids,
            tags = EXCLUDED.tags,
            metadata = EXCLUDED.metadata,
            source_hash = EXCLUDED.source_hash,
            updated_at = NOW()
        RETURNING law_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, data)
            conn.commit()
            return cur.fetchone()[0]


def upsert_case(data: Dict[str, Any]) -> int:
    """Insert or update a judicial case. Returns the case_id."""
    query = f"""
        INSERT INTO {SCHEMA}.cases
            (source_id, case_number, court, jurisdiction, case_type,
             filing_date, resolution_date, status, plaintiff, defendant,
             institution_cedula, institution_name, subject_matter,
             resolution_summary, full_text, amount_disputed, currency,
             related_law_ids, related_procedure, tags, metadata, source_hash)
        VALUES
            (%(source_id)s, %(case_number)s, %(court)s, %(jurisdiction)s,
             %(case_type)s, %(filing_date)s, %(resolution_date)s, %(status)s,
             %(plaintiff)s, %(defendant)s, %(institution_cedula)s,
             %(institution_name)s, %(subject_matter)s, %(resolution_summary)s,
             %(full_text)s, %(amount_disputed)s, %(currency)s,
             %(related_law_ids)s, %(related_procedure)s, %(tags)s,
             %(metadata)s, %(source_hash)s)
        ON CONFLICT (source_id) DO UPDATE SET
            case_number = EXCLUDED.case_number,
            court = EXCLUDED.court,
            jurisdiction = EXCLUDED.jurisdiction,
            case_type = EXCLUDED.case_type,
            filing_date = EXCLUDED.filing_date,
            resolution_date = EXCLUDED.resolution_date,
            status = EXCLUDED.status,
            plaintiff = EXCLUDED.plaintiff,
            defendant = EXCLUDED.defendant,
            institution_cedula = EXCLUDED.institution_cedula,
            institution_name = EXCLUDED.institution_name,
            subject_matter = EXCLUDED.subject_matter,
            resolution_summary = EXCLUDED.resolution_summary,
            full_text = EXCLUDED.full_text,
            amount_disputed = EXCLUDED.amount_disputed,
            currency = EXCLUDED.currency,
            related_law_ids = EXCLUDED.related_law_ids,
            related_procedure = EXCLUDED.related_procedure,
            tags = EXCLUDED.tags,
            metadata = EXCLUDED.metadata,
            source_hash = EXCLUDED.source_hash,
            updated_at = NOW()
        RETURNING case_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, data)
            conn.commit()
            return cur.fetchone()[0]


def upsert_audit_finding(data: Dict[str, Any]) -> int:
    """Insert or update an audit finding. Returns the finding_id."""
    query = f"""
        INSERT INTO {SCHEMA}.audit_findings
            (source_id, report_number, report_title, audit_type, audit_area,
             institution_cedula, institution_name, report_date, fiscal_year,
             finding_number, finding_title, finding_description, severity,
             amount_observed, currency, recommendation, disposition_status,
             disposition_deadline, full_text, laws_cited, related_procedures,
             tags, metadata, source_hash)
        VALUES
            (%(source_id)s, %(report_number)s, %(report_title)s, %(audit_type)s,
             %(audit_area)s, %(institution_cedula)s, %(institution_name)s,
             %(report_date)s, %(fiscal_year)s, %(finding_number)s,
             %(finding_title)s, %(finding_description)s, %(severity)s,
             %(amount_observed)s, %(currency)s, %(recommendation)s,
             %(disposition_status)s, %(disposition_deadline)s, %(full_text)s,
             %(laws_cited)s, %(related_procedures)s, %(tags)s,
             %(metadata)s, %(source_hash)s)
        ON CONFLICT (source_id) DO UPDATE SET
            report_number = EXCLUDED.report_number,
            report_title = EXCLUDED.report_title,
            audit_type = EXCLUDED.audit_type,
            audit_area = EXCLUDED.audit_area,
            institution_cedula = EXCLUDED.institution_cedula,
            institution_name = EXCLUDED.institution_name,
            report_date = EXCLUDED.report_date,
            fiscal_year = EXCLUDED.fiscal_year,
            finding_number = EXCLUDED.finding_number,
            finding_title = EXCLUDED.finding_title,
            finding_description = EXCLUDED.finding_description,
            severity = EXCLUDED.severity,
            amount_observed = EXCLUDED.amount_observed,
            currency = EXCLUDED.currency,
            recommendation = EXCLUDED.recommendation,
            disposition_status = EXCLUDED.disposition_status,
            disposition_deadline = EXCLUDED.disposition_deadline,
            full_text = EXCLUDED.full_text,
            laws_cited = EXCLUDED.laws_cited,
            related_procedures = EXCLUDED.related_procedures,
            tags = EXCLUDED.tags,
            metadata = EXCLUDED.metadata,
            source_hash = EXCLUDED.source_hash,
            updated_at = NOW()
        RETURNING finding_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, data)
            conn.commit()
            return cur.fetchone()[0]


def get_documents_for_embedding(
    source_type: Optional[str] = None,
    since: Optional[str] = None,
) -> List[Dict]:
    """Fetch documents that need embedding from the unified view."""
    query = f"SELECT * FROM {SCHEMA}.v_documents_for_embedding WHERE 1=1"
    params: list = []
    if source_type:
        query += " AND source_type = %s"
        params.append(source_type)
    if since:
        query += " AND ingested_at >= %s"
        params.append(since)
    query += " ORDER BY source_type, source_id"
    return execute_query(query, tuple(params))


def log_ingestion(source_system: str, operation: str, **kwargs) -> int:
    """Create an ingestion log entry. Returns log_id."""
    query = f"""
        INSERT INTO {SCHEMA}.ingestion_log
            (source_system, operation, records_processed, records_inserted,
             records_updated, records_skipped, records_errored,
             status, error_message, metadata)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING log_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (
                source_system, operation,
                kwargs.get("records_processed", 0),
                kwargs.get("records_inserted", 0),
                kwargs.get("records_updated", 0),
                kwargs.get("records_skipped", 0),
                kwargs.get("records_errored", 0),
                kwargs.get("status", "success"),
                kwargs.get("error_message"),
                psycopg2.extras.Json(kwargs.get("metadata", {})),
            ))
            conn.commit()
            return cur.fetchone()[0]


def log_agent_query(session_id: str, user_query: str, **kwargs) -> int:
    """Log an agent query for observability."""
    query = f"""
        INSERT INTO {SCHEMA}.agent_query_log
            (session_id, user_query, intent_detected, sources_searched,
             documents_retrieved, response_text, tokens_used, latency_ms)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING query_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (
                session_id, user_query,
                kwargs.get("intent_detected"),
                kwargs.get("sources_searched"),
                kwargs.get("documents_retrieved"),
                kwargs.get("response_text"),
                kwargs.get("tokens_used"),
                kwargs.get("latency_ms"),
            ))
            conn.commit()
            return cur.fetchone()[0]
