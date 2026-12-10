-- =============================================================================
-- OBSERVADOR DE GASTO PÚBLICO — Core Data Model
-- Schema: observador
-- 
-- Three source-of-truth tables:
--   1. laws          (SINALEVI - legal/regulatory data)
--   2. cases         (Nexus - judicial cases)
--   3. audit_findings (Contraloría - audit reports)
--
-- Plus supporting tables for correlations, embeddings metadata, and lineage.
-- =============================================================================

-- Schema
CREATE SCHEMA IF NOT EXISTS observador;
COMMENT ON SCHEMA observador IS 'Observador de Gasto Público - AI Agent data layer';

-- ─────────────────────────────────────────────────────────────────────────────
-- 1. LAWS (SINALEVI)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.laws (
    law_id              SERIAL PRIMARY KEY,
    source_id           TEXT UNIQUE NOT NULL,          -- Original ID from SINALEVI
    law_number          TEXT,                          -- e.g. "Ley 7494"
    title               TEXT NOT NULL,
    subtitle            TEXT,
    law_type            TEXT,                          -- ley, decreto, reglamento, directriz
    issuing_body        TEXT,                          -- Asamblea Legislativa, Poder Ejecutivo, etc.
    publication_date    DATE,
    effective_date      DATE,
    gazette_reference   TEXT,                          -- La Gaceta reference
    status              TEXT DEFAULT 'vigente',        -- vigente, derogada, reformada
    subject_area        TEXT,                          -- contratación, presupuesto, control, etc.
    full_text           TEXT,                          -- Full legal text (for embedding)
    summary             TEXT,                          -- AI-generated or curated summary
    key_articles        JSONB,                         -- [{article: "1", text: "..."}, ...]
    related_law_ids     TEXT[],                        -- Cross-references to other laws
    tags                TEXT[],                        -- Searchable tags
    metadata            JSONB DEFAULT '{}',            -- Flexible metadata
    ingested_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    source_hash         TEXT                           -- SHA-256 of source for change detection
);

CREATE INDEX idx_laws_type ON observador.laws (law_type);
CREATE INDEX idx_laws_status ON observador.laws (status);
CREATE INDEX idx_laws_subject ON observador.laws (subject_area);
CREATE INDEX idx_laws_pub_date ON observador.laws (publication_date);
CREATE INDEX idx_laws_tags ON observador.laws USING GIN (tags);
CREATE INDEX idx_laws_metadata ON observador.laws USING GIN (metadata);

-- ─────────────────────────────────────────────────────────────────────────────
-- 2. CASES (Nexus - Judicial)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.cases (
    case_id             SERIAL PRIMARY KEY,
    source_id           TEXT UNIQUE NOT NULL,          -- Original ID from Nexus
    case_number         TEXT,                          -- e.g. "2024-000123-1027-CA"
    court               TEXT,                          -- Tribunal, Sala, Juzgado
    jurisdiction        TEXT,                          -- contencioso-administrativo, constitucional, etc.
    case_type           TEXT,                          -- recurso de amparo, nulidad, etc.
    filing_date         DATE,
    resolution_date     DATE,
    status              TEXT,                          -- en trámite, resuelto, archivado
    plaintiff           TEXT,
    defendant           TEXT,
    institution_cedula  TEXT,                          -- Links to SICOP institution
    institution_name    TEXT,
    subject_matter      TEXT,                          -- Brief description
    resolution_summary  TEXT,                          -- Outcome summary
    full_text           TEXT,                          -- Full resolution text (for embedding)
    amount_disputed     NUMERIC(18, 2),                -- Amount in CRC
    currency            TEXT DEFAULT 'CRC',
    related_law_ids     TEXT[],                        -- Laws cited in the resolution
    related_procedure   TEXT,                          -- SICOP procedure number if applicable
    tags                TEXT[],
    metadata            JSONB DEFAULT '{}',
    ingested_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    source_hash         TEXT
);

CREATE INDEX idx_cases_court ON observador.cases (court);
CREATE INDEX idx_cases_jurisdiction ON observador.cases (jurisdiction);
CREATE INDEX idx_cases_status ON observador.cases (status);
CREATE INDEX idx_cases_institution ON observador.cases (institution_cedula);
CREATE INDEX idx_cases_filing ON observador.cases (filing_date);
CREATE INDEX idx_cases_tags ON observador.cases USING GIN (tags);
CREATE INDEX idx_cases_related_laws ON observador.cases USING GIN (related_law_ids);

-- ─────────────────────────────────────────────────────────────────────────────
-- 3. AUDIT FINDINGS (Contraloría)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.audit_findings (
    finding_id          SERIAL PRIMARY KEY,
    source_id           TEXT UNIQUE NOT NULL,          -- Original report ID
    report_number       TEXT,                          -- e.g. "DFOE-DL-IF-00012-2024"
    report_title        TEXT NOT NULL,
    audit_type          TEXT,                          -- fiscalización, auditoría, estudio especial
    audit_area          TEXT,                          -- contratación, presupuesto, obra pública
    institution_cedula  TEXT,                          -- Audited institution
    institution_name    TEXT,
    report_date         DATE,
    fiscal_year         INTEGER,
    finding_number      TEXT,                          -- Specific finding within report
    finding_title       TEXT,
    finding_description TEXT,                          -- Detailed finding narrative
    severity            TEXT,                          -- alta, media, baja
    amount_observed     NUMERIC(18, 2),                -- Amount with findings (CRC)
    currency            TEXT DEFAULT 'CRC',
    recommendation      TEXT,                          -- CGR recommendation
    disposition_status  TEXT,                          -- cumplida, en proceso, incumplida, pendiente
    disposition_deadline DATE,
    full_text           TEXT,                          -- Full report text (for embedding)
    laws_cited          TEXT[],                        -- Laws referenced in findings
    related_procedures  TEXT[],                        -- SICOP procedures mentioned
    tags                TEXT[],
    metadata            JSONB DEFAULT '{}',
    ingested_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    source_hash         TEXT
);

CREATE INDEX idx_audit_type ON observador.audit_findings (audit_type);
CREATE INDEX idx_audit_area ON observador.audit_findings (audit_area);
CREATE INDEX idx_audit_institution ON observador.audit_findings (institution_cedula);
CREATE INDEX idx_audit_severity ON observador.audit_findings (severity);
CREATE INDEX idx_audit_date ON observador.audit_findings (report_date);
CREATE INDEX idx_audit_disposition ON observador.audit_findings (disposition_status);
CREATE INDEX idx_audit_tags ON observador.audit_findings USING GIN (tags);
CREATE INDEX idx_audit_laws ON observador.audit_findings USING GIN (laws_cited);
CREATE INDEX idx_audit_procedures ON observador.audit_findings USING GIN (related_procedures);

-- ─────────────────────────────────────────────────────────────────────────────
-- 4. CROSS-SOURCE CORRELATIONS
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.correlations (
    correlation_id      SERIAL PRIMARY KEY,
    source_a_type       TEXT NOT NULL,                 -- 'law', 'case', 'audit_finding'
    source_a_id         INTEGER NOT NULL,
    source_b_type       TEXT NOT NULL,
    source_b_id         INTEGER NOT NULL,
    correlation_type    TEXT NOT NULL,                 -- 'legal_basis', 'violation', 'citation',
                                                      -- 'judicial_challenge', 'audit_reference'
    confidence_score    REAL CHECK (confidence_score BETWEEN 0 AND 1),
    method              TEXT,                          -- 'manual', 'semantic_search', 'rule_based'
    evidence            TEXT,                          -- Why this correlation exists
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    created_by          TEXT DEFAULT 'system',
    UNIQUE (source_a_type, source_a_id, source_b_type, source_b_id, correlation_type)
);

CREATE INDEX idx_corr_source_a ON observador.correlations (source_a_type, source_a_id);
CREATE INDEX idx_corr_source_b ON observador.correlations (source_b_type, source_b_id);
CREATE INDEX idx_corr_type ON observador.correlations (correlation_type);

-- ─────────────────────────────────────────────────────────────────────────────
-- 5. EMBEDDINGS REGISTRY
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.embedding_registry (
    embedding_id        SERIAL PRIMARY KEY,
    source_type         TEXT NOT NULL,                 -- 'law', 'case', 'audit_finding'
    source_id           INTEGER NOT NULL,
    chunk_index         INTEGER DEFAULT 0,             -- For multi-chunk documents
    chunk_text          TEXT,                          -- The text that was embedded
    embedding_model     TEXT,                          -- e.g. 'text-embedding-3-large'
    vector_store_id     TEXT,                          -- Azure AI Search document ID
    index_name          TEXT,                          -- Azure AI Search index name
    token_count         INTEGER,
    embedded_at         TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (source_type, source_id, chunk_index, embedding_model)
);

-- ─────────────────────────────────────────────────────────────────────────────
-- 6. INGESTION LOG (pipeline lineage)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.ingestion_log (
    log_id              SERIAL PRIMARY KEY,
    source_system       TEXT NOT NULL,                 -- 'sinalevi', 'nexus', 'contraloria'
    operation           TEXT NOT NULL,                 -- 'full_load', 'incremental', 'reprocess'
    records_processed   INTEGER DEFAULT 0,
    records_inserted    INTEGER DEFAULT 0,
    records_updated     INTEGER DEFAULT 0,
    records_skipped     INTEGER DEFAULT 0,
    records_errored     INTEGER DEFAULT 0,
    started_at          TIMESTAMPTZ DEFAULT NOW(),
    completed_at        TIMESTAMPTZ,
    status              TEXT DEFAULT 'running',        -- running, success, failed
    error_message       TEXT,
    run_by              TEXT DEFAULT 'pipeline',
    metadata            JSONB DEFAULT '{}'
);

-- ─────────────────────────────────────────────────────────────────────────────
-- 7. AGENT QUERY LOG (observability)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TABLE observador.agent_query_log (
    query_id            SERIAL PRIMARY KEY,
    session_id          TEXT,
    user_query          TEXT NOT NULL,
    intent_detected     TEXT,                          -- classified intent
    sources_searched    TEXT[],                        -- which tables were queried
    documents_retrieved INTEGER,
    response_text       TEXT,
    tokens_used         INTEGER,
    latency_ms          INTEGER,
    feedback_score      SMALLINT,                      -- 1-5 user rating
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ─────────────────────────────────────────────────────────────────────────────
-- VIEWS
-- ─────────────────────────────────────────────────────────────────────────────

-- Unified document view for embedding pipeline
CREATE OR REPLACE VIEW observador.v_documents_for_embedding AS
SELECT
    'law' AS source_type,
    law_id AS source_id,
    source_id AS external_id,
    COALESCE(law_number, '') || ' - ' || title AS title,
    COALESCE(full_text, summary, '') AS content,
    subject_area AS category,
    tags,
    publication_date AS doc_date,
    ingested_at,
    source_hash
FROM observador.laws
UNION ALL
SELECT
    'case',
    case_id,
    source_id,
    COALESCE(case_number, '') || ' - ' || COALESCE(subject_matter, ''),
    COALESCE(full_text, resolution_summary, ''),
    jurisdiction,
    tags,
    COALESCE(resolution_date, filing_date),
    ingested_at,
    source_hash
FROM observador.cases
UNION ALL
SELECT
    'audit_finding',
    finding_id,
    source_id,
    COALESCE(report_number, '') || ' - ' || COALESCE(finding_title, report_title),
    COALESCE(full_text, finding_description, ''),
    audit_area,
    tags,
    report_date,
    ingested_at,
    source_hash
FROM observador.audit_findings;

-- Correlation network view
CREATE OR REPLACE VIEW observador.v_correlation_network AS
SELECT
    c.correlation_id,
    c.source_a_type,
    c.source_a_id,
    c.source_b_type,
    c.source_b_id,
    c.correlation_type,
    c.confidence_score,
    c.method,
    CASE c.source_a_type
        WHEN 'law' THEN (SELECT title FROM observador.laws WHERE law_id = c.source_a_id)
        WHEN 'case' THEN (SELECT subject_matter FROM observador.cases WHERE case_id = c.source_a_id)
        WHEN 'audit_finding' THEN (SELECT report_title FROM observador.audit_findings WHERE finding_id = c.source_a_id)
    END AS source_a_title,
    CASE c.source_b_type
        WHEN 'law' THEN (SELECT title FROM observador.laws WHERE law_id = c.source_b_id)
        WHEN 'case' THEN (SELECT subject_matter FROM observador.cases WHERE case_id = c.source_b_id)
        WHEN 'audit_finding' THEN (SELECT report_title FROM observador.audit_findings WHERE finding_id = c.source_b_id)
    END AS source_b_title
FROM observador.correlations c;
