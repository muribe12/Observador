-- ============================================================================
-- SICOP Open Data - Institution Schema for Municipalidad de San Jose
-- Cedula Juridica: 3014042058
-- Schema: sicop_3014042058
-- ============================================================================

-- Create schema
DROP SCHEMA IF EXISTS sicop_3014042058 CASCADE;
CREATE SCHEMA sicop_3014042058;
COMMENT ON SCHEMA sicop_3014042058 IS 'SICOP open data pipeline for Municipalidad de San Jose (cedula 3014042058)';

-- ============================================================================
-- DIMENSION TABLES
-- ============================================================================

-- Instituciones Compradoras (Buying Institutions)
CREATE TABLE sicop_3014042058.instituciones_compradoras (
    cedula_institucion VARCHAR(20) PRIMARY KEY,
    nombre_institucion VARCHAR(500) NOT NULL,
    sigla VARCHAR(50),
    estado VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Proveedores (Suppliers/Vendors)
CREATE TABLE sicop_3014042058.proveedores (
    cedula_proveedor VARCHAR(20) PRIMARY KEY,
    nombre_proveedor VARCHAR(500) NOT NULL,
    tipo_persona VARCHAR(50),
    estado VARCHAR(50),
    fecha_registro DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Catálogo de Bienes y Servicios (Product/Service Codes)
CREATE TABLE sicop_3014042058.codigos_productos (
    nro_codigo VARCHAR(50) PRIMARY KEY,
    descripcion VARCHAR(1000) NOT NULL,
    tipo_categoria VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- PROCUREMENT PROCESS TABLES
-- ============================================================================

-- Solicitud de Contratación (Procurement Requests)
CREATE TABLE sicop_3014042058.solicitud_contratacion (
    nro_sicop VARCHAR(50) PRIMARY KEY,
    cedula_institucion VARCHAR(20),
    descripcion_objeto VARCHAR(2000),
    fecha_tramite DATE,
    fecha_firmeza DATE,
    tipo_procedimiento VARCHAR(100),
    estado_solicitud VARCHAR(100),
    presupuesto_estimado DECIMAL(18,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Detalle Pliego de Condiciones / Carteles (Public Bids)
CREATE TABLE sicop_3014042058.carteles (
    nro_sicop VARCHAR(50),
    nro_seq_sicop INT,
    titulo_cartel VARCHAR(500),
    descripcion_cartel VARCHAR(2000),
    fecha_publicacion DATE,
    fecha_aperturas DATE,
    estado_cartel VARCHAR(100),
    PRIMARY KEY (nro_sicop, nro_seq_sicop)
);

-- Aclaraciones (Clarifications)
CREATE TABLE sicop_3014042058.aclaraciones (
    id_aclaracion SERIAL PRIMARY KEY,
    nro_sicop VARCHAR(50),
    fecha_aclaracion DATE,
    tipo_aclaracion VARCHAR(100),
    descripcion_aclaracion TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Recursos (Appeals)
CREATE TABLE sicop_3014042058.recursos (
    id_recurso SERIAL PRIMARY KEY,
    nro_sicop VARCHAR(50),
    fecha_recurso DATE,
    tipo_recurso VARCHAR(100),
    estado_recurso VARCHAR(100),
    descripcion_recurso TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Ofertas (Bids/Offers)
CREATE TABLE sicop_3014042058.ofertas (
    nro_oferta VARCHAR(50) PRIMARY KEY,
    nro_sicop VARCHAR(50),
    cedula_proveedor VARCHAR(20),
    fecha_oferta DATE,
    estado_oferta VARCHAR(100),
    monto_total_oferta DECIMAL(18,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Adjudicaciones en Firme (Final Awards)
CREATE TABLE sicop_3014042058.adjudicaciones (
    nro_adjudicacion VARCHAR(50) PRIMARY KEY,
    nro_sicop VARCHAR(50),
    nro_oferta VARCHAR(50),
    cedula_proveedor VARCHAR(20),
    fecha_adjudicacion DATE,
    fecha_notificacion DATE,
    estado_adjudicacion VARCHAR(100),
    monto_adjudicado DECIMAL(18,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Contratos (Contracts)
CREATE TABLE sicop_3014042058.contratos (
    nro_contrato VARCHAR(50) PRIMARY KEY,
    nro_sicop VARCHAR(50),
    nro_adjudicacion VARCHAR(50),
    cedula_institucion VARCHAR(20),
    cedula_proveedor VARCHAR(20),
    fecha_contrato DATE,
    fecha_firma DATE,
    estado_contrato VARCHAR(100),
    monto_contrato DECIMAL(18,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Ordenes de Pedido (Purchase Orders)
CREATE TABLE sicop_3014042058.ordenes_pedido (
    nro_orden_pedido VARCHAR(50) PRIMARY KEY,
    nro_contrato VARCHAR(50),
    fecha_orden DATE,
    estado_orden VARCHAR(100),
    monto_orden DECIMAL(18,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- FACT TABLE
-- ============================================================================

CREATE TABLE sicop_3014042058.fact_procurement (
    id SERIAL PRIMARY KEY,
    nro_sicop VARCHAR(50),
    cedula_institucion VARCHAR(20),
    cedula_proveedor VARCHAR(20),
    nro_contrato VARCHAR(50),
    nro_adjudicacion VARCHAR(50),
    tipo_procedimiento VARCHAR(100),
    estado VARCHAR(100),
    monto DECIMAL(18,2),
    fecha_tramite DATE,
    fecha_adjudicacion DATE,
    fecha_contrato DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- INDEXES
-- ============================================================================

CREATE INDEX idx_sc_cedula ON sicop_3014042058.solicitud_contratacion(cedula_institucion);
CREATE INDEX idx_sc_estado ON sicop_3014042058.solicitud_contratacion(estado_solicitud);
CREATE INDEX idx_sc_fecha ON sicop_3014042058.solicitud_contratacion(fecha_tramite);
CREATE INDEX idx_ofertas_nro_sicop ON sicop_3014042058.ofertas(nro_sicop);
CREATE INDEX idx_ofertas_proveedor ON sicop_3014042058.ofertas(cedula_proveedor);
CREATE INDEX idx_adj_nro_sicop ON sicop_3014042058.adjudicaciones(nro_sicop);
CREATE INDEX idx_adj_proveedor ON sicop_3014042058.adjudicaciones(cedula_proveedor);
CREATE INDEX idx_contratos_cedula ON sicop_3014042058.contratos(cedula_institucion);
CREATE INDEX idx_contratos_proveedor ON sicop_3014042058.contratos(cedula_proveedor);
CREATE INDEX idx_op_contrato ON sicop_3014042058.ordenes_pedido(nro_contrato);
CREATE INDEX idx_fact_cedula ON sicop_3014042058.fact_procurement(cedula_institucion);
CREATE INDEX idx_fact_nro_sicop ON sicop_3014042058.fact_procurement(nro_sicop);
CREATE INDEX idx_fact_fecha ON sicop_3014042058.fact_procurement(fecha_tramite);

-- ============================================================================
-- PIPELINE METADATA
-- ============================================================================

CREATE TABLE sicop_3014042058.pipeline_runs (
    run_id SERIAL PRIMARY KEY,
    run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source VARCHAR(200),
    dataset VARCHAR(100),
    records_extracted INT,
    records_loaded INT,
    status VARCHAR(50),
    duration_seconds DECIMAL(10,2),
    notes TEXT
);
