"""
Observador de Gasto Público — Correlation Engine
Discovers and manages relationships between laws, judicial cases,
and audit findings using rule-based matching and semantic similarity.
"""

import logging
import re
from typing import Dict, List, Optional, Set, Tuple

from .database import execute_query, execute_write, SCHEMA
from .embeddings import EmbeddingService, SearchIndexManager

log = logging.getLogger(__name__)


class CorrelationEngine:
    """Discovers cross-source correlations between SOT tables."""

    def __init__(self):
        self.embedder = EmbeddingService()
        self.search_mgr = SearchIndexManager()

    def run_all(self):
        """Execute all correlation strategies."""
        log.info("=" * 60)
        log.info("CORRELATION ENGINE — Starting")
        log.info("=" * 60)

        counts = {
            "audit_law_citations": self.correlate_audit_law_citations(),
            "case_law_citations": self.correlate_case_law_citations(),
            "audit_case_institution": self.correlate_audit_case_by_institution(),
            "audit_case_semantic": self.correlate_audit_case_semantic(),
        }

        total = sum(counts.values())
        log.info("Correlation engine complete: %d total correlations", total)
        for strategy, count in counts.items():
            log.info("  %s: %d", strategy, count)
        return counts

    # ── Strategy 1: Audit findings → Laws cited ──────────────────────────
    def correlate_audit_law_citations(self) -> int:
        """Match audit findings to laws via the laws_cited array."""
        findings = execute_query(f"""
            SELECT finding_id, laws_cited, report_number
            FROM {SCHEMA}.audit_findings
            WHERE laws_cited IS NOT NULL AND array_length(laws_cited, 1) > 0
        """)

        count = 0
        for f in findings:
            for law_ref in (f["laws_cited"] or []):
                # Try to match by law_number
                laws = execute_query(f"""
                    SELECT law_id FROM {SCHEMA}.laws
                    WHERE law_number ILIKE %s OR source_id = %s
                    LIMIT 1
                """, (f"%{law_ref}%", law_ref))

                if laws:
                    count += self._upsert_correlation(
                        source_a_type="audit_finding",
                        source_a_id=f["finding_id"],
                        source_b_type="law",
                        source_b_id=laws[0]["law_id"],
                        correlation_type="legal_basis",
                        confidence=0.95,
                        method="rule_based",
                        evidence=f"Ley '{law_ref}' citada en informe {f['report_number']}",
                    )
        log.info("  audit→law citations: %d correlations", count)
        return count

    # ── Strategy 2: Cases → Laws cited ───────────────────────────────────
    def correlate_case_law_citations(self) -> int:
        """Match judicial cases to laws via the related_law_ids array."""
        cases = execute_query(f"""
            SELECT case_id, related_law_ids, case_number
            FROM {SCHEMA}.cases
            WHERE related_law_ids IS NOT NULL AND array_length(related_law_ids, 1) > 0
        """)

        count = 0
        for c in cases:
            for law_ref in (c["related_law_ids"] or []):
                laws = execute_query(f"""
                    SELECT law_id FROM {SCHEMA}.laws
                    WHERE law_number ILIKE %s OR source_id = %s
                    LIMIT 1
                """, (f"%{law_ref}%", law_ref))

                if laws:
                    count += self._upsert_correlation(
                        source_a_type="case",
                        source_a_id=c["case_id"],
                        source_b_type="law",
                        source_b_id=laws[0]["law_id"],
                        correlation_type="citation",
                        confidence=0.95,
                        method="rule_based",
                        evidence=f"Ley '{law_ref}' citada en caso {c['case_number']}",
                    )
        log.info("  case→law citations: %d correlations", count)
        return count

    # ── Strategy 3: Audit ↔ Cases by institution ─────────────────────────
    def correlate_audit_case_by_institution(self) -> int:
        """Match audit findings and cases that share the same institution."""
        query = f"""
            SELECT DISTINCT
                af.finding_id,
                c.case_id,
                af.institution_cedula,
                af.report_number,
                c.case_number
            FROM {SCHEMA}.audit_findings af
            JOIN {SCHEMA}.cases c
                ON af.institution_cedula = c.institution_cedula
                AND af.institution_cedula IS NOT NULL
                AND af.institution_cedula != ''
        """
        matches = execute_query(query)
        count = 0
        for m in matches:
            count += self._upsert_correlation(
                source_a_type="audit_finding",
                source_a_id=m["finding_id"],
                source_b_type="case",
                source_b_id=m["case_id"],
                correlation_type="institutional_link",
                confidence=0.6,
                method="rule_based",
                evidence=f"Misma institución ({m['institution_cedula']}): "
                         f"Informe {m['report_number']} ↔ Caso {m['case_number']}",
            )
        log.info("  audit↔case by institution: %d correlations", count)
        return count

    # ── Strategy 4: Semantic similarity between audit findings and cases ─
    def correlate_audit_case_semantic(self, threshold: float = 0.82) -> int:
        """Use vector search to find semantically similar audit/case pairs."""
        findings = execute_query(f"""
            SELECT finding_id, finding_description, report_number
            FROM {SCHEMA}.audit_findings
            WHERE finding_description IS NOT NULL AND finding_description != ''
            LIMIT 200
        """)

        count = 0
        for f in findings:
            query_vec = self.embedder.embed_single(f["finding_description"][:2000])
            results = self.search_mgr.search(
                query=f["finding_description"][:500],
                query_vector=query_vec,
                source_type="case",
                top=3,
            )

            for r in results:
                if r["score"] >= threshold:
                    count += self._upsert_correlation(
                        source_a_type="audit_finding",
                        source_a_id=f["finding_id"],
                        source_b_type="case",
                        source_b_id=r["source_id"],
                        correlation_type="semantic_similarity",
                        confidence=round(r["score"], 3),
                        method="semantic_search",
                        evidence=f"Similitud semántica ({r['score']:.3f}) entre "
                                 f"hallazgo {f['report_number']} y documento '{r['title']}'",
                    )
        log.info("  audit↔case semantic: %d correlations", count)
        return count

    # ── Helper ────────────────────────────────────────────────────────────
    def _upsert_correlation(
        self,
        source_a_type: str,
        source_a_id: int,
        source_b_type: str,
        source_b_id: int,
        correlation_type: str,
        confidence: float,
        method: str,
        evidence: str,
    ) -> int:
        """Insert correlation if it doesn't exist. Returns 1 if inserted, 0 if exists."""
        query = f"""
            INSERT INTO {SCHEMA}.correlations
                (source_a_type, source_a_id, source_b_type, source_b_id,
                 correlation_type, confidence_score, method, evidence)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (source_a_type, source_a_id, source_b_type, source_b_id, correlation_type)
            DO UPDATE SET
                confidence_score = EXCLUDED.confidence_score,
                method = EXCLUDED.method,
                evidence = EXCLUDED.evidence
        """
        return execute_write(query, (
            source_a_type, source_a_id, source_b_type, source_b_id,
            correlation_type, confidence, method, evidence,
        ))
