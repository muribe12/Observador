-- ============================================================================
-- PHASE 1: INSTITUTION MASTER TABLES
-- ============================================================================
-- This script creates the central institution dimension and crosswalk tables
-- for joining CGR budget data with SICOP procurement data.
--
-- Tables created:
--   1. dim_institution (Master institution dimension with cédula as natural key)
--   2. crosswalk_cgr (CGR budget system mapping with versioning)
--   3. crosswalk_sicop (SICOP procurement system mapping with versioning)
--
-- Institutions included:
--   - Municipalidad de San José (3014042058)
--   - Municipalidad de Montes de Oca (3014042053)
--   - Municipalidad de Goicoechea (3014042051)
--   - Municipalidad de Desamparados (3014042048)
--   - Municipalidad de León Cortés (3014042052)
--   - Municipalidad de Pérez Zeledón (3014042056)
--   - Municipalidad de Belén (3014042090)
--   - Municipalidad de Heredia (3014042092)
--   - Municipalidad de Moravia (3014042055)
--
-- Usage:
--   psql -U postgres -d sicop_open_data -f 02_institution_master_tables.sql
--
-- ============================================================================

-- Create public schema if it doesn't exist
CREATE SCHEMA IF NOT EXISTS public;

-- ============================================================================
-- 1. MASTER INSTITUTION DIMENSION TABLE
-- ============================================================================
-- This table serves as the central reference for all institutions.
-- Uses cédula jurídica (legal entity ID) as natural key.

DROP TABLE IF EXISTS public.dim_institution CASCADE;

CREATE TABLE public.dim_institution (
    institution_key SERIAL PRIMARY KEY,
    cedula_juridica VARCHAR(20) UNIQUE NOT NULL COMMENT 'Official Costa Rican legal entity ID from MEIC',
    institution_name VARCHAR(255) NOT NULL COMMENT 'Official institution name',
    institution_type VARCHAR(50) COMMENT 'MUNICIPALIDAD, MINISTERIO, INSTITUTO, etc.',
    sector VARCHAR(50) COMMENT 'MUNICIPAL, CENTRAL, AUTONOMOUS, ENTERPRISE, UNIVERSITY, etc.',
    acronym VARCHAR(10) COMMENT 'Abbreviation used in official systems',
    active BOOLEAN DEFAULT TRUE COMMENT 'Whether institution is currently operational',
    source VARCHAR(100) COMMENT 'Data source (MEIC registry, CGR-SIPP, SICOP, etc.)',
    notes TEXT COMMENT 'Additional context or metadata',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    updated_by VARCHAR(100),
    
    -- Indexes
    INDEX idx_cedula (cedula_juridica),
    INDEX idx_name (institution_name),
    INDEX idx_active (active),
    INDEX idx_sector (sector),
    INDEX idx_type (institution_type)
)
COMMENT = 'Master institution reference table with cédula jurídica as natural key';

-- Insert nine municipalities verified in the official CGR-SIPP report.
INSERT INTO public.dim_institution 
    (cedula_juridica, institution_name, institution_type, sector, acronym, active, source, created_by)
VALUES 
    (
        '3014042058',
        'Municipalidad de San José',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MSJ',
        TRUE,
        'MEIC/SICOP',
        'research_phase_2'
    ),
    (
        '3014042053',
        'Municipalidad de Montes de Oca',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MMA',
        TRUE,
        'MEIC/SICOP',
        'research_phase_2'
    ),
    (
        '3014042051',
        'Municipalidad de Goicoechea',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'GOI',
        TRUE,
        'MEIC/SICOP',
        'research_phase_2'
    ),
    (
        '3014042048',
        'Municipalidad de Desamparados',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'DES',
        TRUE,
        'CGR-SIPP',
        'research_phase_2'
    ),
    (
        '3014042052',
        'Municipalidad de León Cortés',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MLC',
        TRUE,
        'CGR-SIPP/SICOP',
        'research_phase_2'
    ),
    (
        '3014042056',
        'Municipalidad de Pérez Zeledón',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MPZ',
        TRUE,
        'CGR-SIPP/SICOP',
        'research_phase_2'
    ),
    (
        '3014042090',
        'Municipalidad de Belén',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MB',
        TRUE,
        'CGR-SIPP/SICOP',
        'research_phase_2'
    ),
    (
        '3014042092',
        'Municipalidad de Heredia',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MH',
        TRUE,
        'CGR-SIPP/SICOP',
        'research_phase_2'
    ),
    (
        '3014042055',
        'Municipalidad de Moravia',
        'MUNICIPALIDAD',
        'MUNICIPAL',
        'MM',
        TRUE,
        'CGR-SIPP/SICOP',
        'research_phase_2'
    )
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- Verify insertion
SELECT COUNT(*) AS institution_count FROM public.dim_institution;

-- ============================================================================
-- 2. CGR SYSTEM CROSSWALK TABLE
-- ============================================================================
-- Preserves CGR-SIPP institution naming and historical changes.
-- Supports versioning with valid_from / valid_to dates.

DROP TABLE IF EXISTS public.crosswalk_cgr CASCADE;

CREATE TABLE public.crosswalk_cgr (
    crosswalk_id SERIAL PRIMARY KEY,
    institution_key INTEGER NOT NULL UNIQUE COMMENT 'FK to dim_institution',
    cgr_institution_name VARCHAR(255) NOT NULL COMMENT 'Institution name as exported from CGR-SIPP',
    cgr_institution_id VARCHAR(50) COMMENT 'CGR internal ID (NULL for municipalities)',
    normalized_name VARCHAR(255) COMMENT 'Uppercase, no diacritics, for matching purposes',
    classification_cgr VARCHAR(100) COMMENT 'CGR classification if different from sector',
    valid_from DATE DEFAULT CURDATE() COMMENT 'When this mapping became valid',
    valid_to DATE COMMENT 'NULL = currently active; date if mapping changed',
    notes TEXT COMMENT 'Any issues or caveats with this mapping',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    
    -- Constraints
    FOREIGN KEY (institution_key) REFERENCES public.dim_institution(institution_key),
    
    -- Support for versioning (multiple valid_from dates for same institution)
    UNIQUE KEY unique_cgr_mapping (institution_key, valid_from),
    
    -- Indexes
    INDEX idx_cgr_name (cgr_institution_name),
    INDEX idx_institution_key (institution_key),
    INDEX idx_valid_dates (valid_from, valid_to)
)
COMMENT = 'CGR-SIPP system mapping with historical versioning';

-- Insert CGR mappings using the exact names and identifiers from CGR-SIPP.
INSERT INTO public.crosswalk_cgr 
    (institution_key, cgr_institution_name, cgr_institution_id, normalized_name, notes, created_by)
SELECT 
    di.institution_key,
    CASE di.cedula_juridica
        WHEN '3014042058' THEN 'MUNICIPALIDAD DE SAN JOSE'
        WHEN '3014042053' THEN 'MUNICIPALIDAD DE MONTES DE OCA'
        WHEN '3014042051' THEN 'MUNICIPALIDAD DE GOICOECHEA'
        WHEN '3014042048' THEN 'MUNICIPALIDAD DE DESAMPARADOS'
        WHEN '3014042052' THEN 'MUNICIPALIDAD DE LEON CORTES'
        WHEN '3014042056' THEN 'MUNICIPALIDAD DE PEREZ ZELEDON'
        WHEN '3014042090' THEN 'MUNICIPALIDAD DE BELEN'
        WHEN '3014042092' THEN 'MUNICIPALIDAD DE HEREDIA'
        WHEN '3014042055' THEN 'MUNICIPALIDAD DE MORAVIA'
    END,
    di.cedula_juridica,
    CASE di.cedula_juridica
        WHEN '3014042058' THEN 'MUNICIPALIDAD DE SAN JOSE'
        WHEN '3014042053' THEN 'MUNICIPALIDAD DE MONTES DE OCA'
        WHEN '3014042051' THEN 'MUNICIPALIDAD DE GOICOECHEA'
        WHEN '3014042048' THEN 'MUNICIPALIDAD DE DESAMPARADOS'
        WHEN '3014042052' THEN 'MUNICIPALIDAD DE LEON CORTES'
        WHEN '3014042056' THEN 'MUNICIPALIDAD DE PEREZ ZELEDON'
        WHEN '3014042090' THEN 'MUNICIPALIDAD DE BELEN'
        WHEN '3014042092' THEN 'MUNICIPALIDAD DE HEREDIA'
        WHEN '3014042055' THEN 'MUNICIPALIDAD DE MORAVIA'
    END,
    'Verified against the official CGR-SIPP institution result and detail link',
    'research_phase_2'
FROM public.dim_institution di
WHERE di.cedula_juridica IN (
    '3014042058', '3014042053', '3014042051',
    '3014042048', '3014042052', '3014042056',
    '3014042090', '3014042092', '3014042055'
);

-- Verify insertion
SELECT COUNT(*) AS cgr_mapping_count FROM public.crosswalk_cgr;

-- ============================================================================
-- 3. SICOP SYSTEM CROSSWALK TABLE
-- ============================================================================
-- Preserves SICOP procurement system hierarchy and status.
-- Supports versioning and multiple procurement units per institution.

DROP TABLE IF EXISTS public.crosswalk_sicop CASCADE;

CREATE TABLE public.crosswalk_sicop (
    crosswalk_id SERIAL PRIMARY KEY,
    institution_key INTEGER NOT NULL COMMENT 'FK to dim_institution',
    cedula_institucion VARCHAR(20) NOT NULL COMMENT 'SICOP primary key (legal entity ID)',
    sicop_institution_name VARCHAR(255) NOT NULL COMMENT 'Official name in SICOP registry',
    sigla VARCHAR(10) COMMENT 'Acronym as registered in SICOP',
    estado VARCHAR(50) COMMENT 'Status in SICOP (Activo, Inactivo, etc.)',
    unidad_de_compra VARCHAR(255) COMMENT 'NULL if main institution; name if procurement unit subunit',
    rank TINYINT DEFAULT 1 COMMENT '1=main institution, >1 for procurement subunits',
    
    valid_from DATE DEFAULT CURDATE() COMMENT 'When this mapping became valid',
    valid_to DATE COMMENT 'NULL = currently active',
    notes TEXT COMMENT 'Any issues with this mapping',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    
    -- Constraints
    FOREIGN KEY (institution_key) REFERENCES public.dim_institution(institution_key),
    
    -- Support for versioning and multiple procurement units
    UNIQUE KEY unique_sicop_mapping (institution_key, cedula_institucion, rank, valid_from),
    
    -- Indexes
    INDEX idx_cedula (cedula_institucion),
    INDEX idx_institution_key (institution_key),
    INDEX idx_estado (estado),
    INDEX idx_valid_dates (valid_from, valid_to)
)
COMMENT = 'SICOP procurement system mapping with hierarchy support';

-- Insert SICOP mappings. Desamparados remains pending validation.
INSERT INTO public.crosswalk_sicop 
    (institution_key, cedula_institucion, sicop_institution_name, sigla, estado, rank, notes, created_by)
SELECT 
    di.institution_key,
    di.cedula_juridica,
    CASE
        WHEN di.cedula_juridica = '3014042052'
            THEN 'MUNICIPALIDAD DEL CANTÓN DE LEÓN CORTES'
        WHEN di.cedula_juridica = '3014042056'
            THEN 'MUNICIPALIDAD DE PÉREZ ZELEDÓN'
        WHEN di.cedula_juridica = '3014042090'
            THEN 'MUNICIPALIDAD DE BELÉN'
        WHEN di.cedula_juridica = '3014042092'
            THEN 'MUNICIPALIDAD DE HEREDIA'
        WHEN di.cedula_juridica = '3014042055'
            THEN 'MUNICIPALIDAD DE MORAVIA'
        ELSE di.institution_name
    END,
    di.acronym,
    CASE
        WHEN di.cedula_juridica = '3014042048'
            THEN 'Pendiente de validación'
        ELSE 'Activo'
    END,
    1, -- Main institution (rank 1)
    CASE
        WHEN di.cedula_juridica = '3014042048'
            THEN 'Institution uses SICOP; exact SICOP entity mapping requires validation'
        WHEN di.cedula_juridica = '3014042052'
            THEN 'Verified in dashboard SICOP offer data'
        WHEN di.cedula_juridica = '3014042056'
            THEN 'Verified in dashboard SICOP offer data'
        WHEN di.cedula_juridica = '3014042090'
            THEN 'Verified in dashboard SICOP offer data'
        WHEN di.cedula_juridica = '3014042092'
            THEN 'Verified in dashboard SICOP offer data'
        WHEN di.cedula_juridica = '3014042055'
            THEN 'Verified in dashboard SICOP offer data'
        ELSE 'Verified active in SICOP instituciones_compradoras table'
    END,
    'research_phase_2'
FROM public.dim_institution di
WHERE di.cedula_juridica IN (
    '3014042058', '3014042053', '3014042051',
    '3014042048', '3014042052', '3014042056',
    '3014042090', '3014042092', '3014042055'
);

-- Verify insertion
SELECT COUNT(*) AS sicop_mapping_count FROM public.crosswalk_sicop;

-- ============================================================================
-- 4. VERIFICATION QUERIES
-- ============================================================================

-- Verify all nine institutions are mapped and expose pending SICOP validation.
SELECT 
    di.institution_key,
    di.cedula_juridica,
    di.institution_name,
    di.acronym,
    cc.cgr_institution_name,
    cs.cedula_institucion,
    cs.estado
FROM public.dim_institution di
LEFT JOIN public.crosswalk_cgr cc ON di.institution_key = cc.institution_key
LEFT JOIN public.crosswalk_sicop cs ON di.institution_key = cs.institution_key
WHERE di.cedula_juridica IN (
    '3014042058', '3014042053', '3014042051',
    '3014042048', '3014042052', '3014042056',
    '3014042090', '3014042092', '3014042055'
)
ORDER BY di.cedula_juridica;

-- ============================================================================
-- 5. CREATE VIEWS FOR EASY ACCESS
-- ============================================================================

-- View: Active institutions with all mappings
DROP VIEW IF EXISTS public.vw_active_institutions;
CREATE VIEW public.vw_active_institutions AS
SELECT 
    di.institution_key,
    di.cedula_juridica,
    di.institution_name,
    di.institution_type,
    di.sector,
    di.acronym,
    cc.cgr_institution_name,
    cc.normalized_name,
    cs.cedula_institucion,
    cs.sigla,
    cs.estado,
    di.active
FROM public.dim_institution di
LEFT JOIN public.crosswalk_cgr cc ON di.institution_key = cc.institution_key 
    AND cc.valid_to IS NULL
LEFT JOIN public.crosswalk_sicop cs ON di.institution_key = cs.institution_key 
    AND cs.valid_to IS NULL
    AND cs.rank = 1
WHERE di.active = TRUE;

-- View: All CGR mappings (including historical)
DROP VIEW IF EXISTS public.vw_cgr_mappings_full;
CREATE VIEW public.vw_cgr_mappings_full AS
SELECT 
    di.cedula_juridica,
    di.institution_name,
    cc.cgr_institution_name,
    cc.valid_from,
    cc.valid_to,
    CASE WHEN cc.valid_to IS NULL THEN 'CURRENT' ELSE 'HISTORICAL' END AS status
FROM public.dim_institution di
LEFT JOIN public.crosswalk_cgr cc ON di.institution_key = cc.institution_key
ORDER BY di.cedula_juridica, cc.valid_from DESC;

-- View: All SICOP mappings (including hierarchy)
DROP VIEW IF EXISTS public.vw_sicop_mappings_full;
CREATE VIEW public.vw_sicop_mappings_full AS
SELECT 
    di.cedula_juridica,
    di.institution_name,
    cs.cedula_institucion,
    cs.sigla,
    cs.estado,
    cs.unidad_de_compra,
    cs.rank,
    cs.valid_from,
    cs.valid_to,
    CASE WHEN cs.valid_to IS NULL THEN 'CURRENT' ELSE 'HISTORICAL' END AS status
FROM public.dim_institution di
LEFT JOIN public.crosswalk_sicop cs ON di.institution_key = cs.institution_key
ORDER BY di.cedula_juridica, cs.rank, cs.valid_from DESC;

-- ============================================================================
-- SUMMARY
-- ============================================================================
-- Tables created: 3
-- Views created: 3
-- Institutions loaded: 9 (CGR verified; one SICOP mapping pending validation)
-- Ready for Phase 2: Budget data integration
--
-- Next steps:
--   1. Create fact_budget table (Phase 2)
--   2. Extract CGR-SIPP budget data
--   3. Load budget facts via institution_key
--   4. Create fact_procurement table (Phase 3)
--   5. Link SICOP data via cedula_institucion
-- ============================================================================

COMMIT;
