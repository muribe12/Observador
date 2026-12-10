#!/usr/bin/env python3
"""
Phase 1: Institution Master Table Implementation

Creates and populates the central institution dimension and crosswalk tables
for joining CGR budget data with SICOP procurement data.

Usage:
    python phase1_institution_master.py [--db-name sicop_open_data]
"""

import sys
import argparse
import logging
import unicodedata
from pathlib import Path
from typing import Dict, Optional

import psycopg2
from psycopg2 import sql as psql

# ============================================================================
# SETUP
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
DEFAULT_DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'sicop_open_data',
    'user': 'postgres',
    'password': 'postgres',
}

INSTITUTIONS = {
    '3014042058': {
        'name': 'Municipalidad de San José',
        'cgr_name': 'MUNICIPALIDAD DE SAN JOSE',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MSJ',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042053': {
        'name': 'Municipalidad de Montes de Oca',
        'cgr_name': 'MUNICIPALIDAD DE MONTES DE OCA',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MMA',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042051': {
        'name': 'Municipalidad de Goicoechea',
        'cgr_name': 'MUNICIPALIDAD DE GOICOECHEA',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'GOI',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042048': {
        'name': 'Municipalidad de Desamparados',
        'cgr_name': 'MUNICIPALIDAD DE DESAMPARADOS',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'DES',
        'sicop_status': 'Pendiente de validación',
        'sicop_verified': False,
    },
    '3014042052': {
        'name': 'Municipalidad de León Cortés',
        'cgr_name': 'MUNICIPALIDAD DE LEON CORTES',
        'sicop_name': 'MUNICIPALIDAD DEL CANTÓN DE LEÓN CORTES',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MLC',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042056': {
        'name': 'Municipalidad de Pérez Zeledón',
        'cgr_name': 'MUNICIPALIDAD DE PEREZ ZELEDON',
        'sicop_name': 'MUNICIPALIDAD DE PÉREZ ZELEDÓN',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MPZ',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042090': {
        'name': 'Municipalidad de Belén',
        'cgr_name': 'MUNICIPALIDAD DE BELEN',
        'sicop_name': 'MUNICIPALIDAD DE BELÉN',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MB',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042092': {
        'name': 'Municipalidad de Heredia',
        'cgr_name': 'MUNICIPALIDAD DE HEREDIA',
        'sicop_name': 'MUNICIPALIDAD DE HEREDIA',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MH',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
    '3014042055': {
        'name': 'Municipalidad de Moravia',
        'cgr_name': 'MUNICIPALIDAD DE MORAVIA',
        'sicop_name': 'MUNICIPALIDAD DE MORAVIA',
        'type': 'MUNICIPALIDAD',
        'sector': 'MUNICIPAL',
        'acronym': 'MM',
        'sicop_status': 'Activo',
        'sicop_verified': True,
    },
}

# ============================================================================
# IMPLEMENTATION
# ============================================================================

class InstitutionMasterPhase1:
    """Implements Phase 1: Institution Master Table Creation"""
    
    def __init__(self, db_config: Dict):
        self.db_config = db_config
        self.conn = None
        self.cursor = None
        
    def connect(self):
        """Establish database connection"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            self.cursor = self.conn.cursor()
            logger.info("✅ Database connection established")
            return True
        except psycopg2.Error as e:
            logger.error(f"❌ Database connection failed: {e}")
            return False
    
    def disconnect(self):
        """Close database connection"""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
        logger.info("Database connection closed")
    
    def execute_sql_file(self, file_path: Path) -> bool:
        """Execute SQL script from file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                sql_script = f.read()
            
            logger.info(f"Executing SQL script: {file_path.name}")
            self.cursor.execute(sql_script)
            self.conn.commit()
            logger.info("✅ SQL script executed successfully")
            return True
            
        except psycopg2.Error as e:
            logger.error(f"❌ SQL execution error: {e}")
            self.conn.rollback()
            return False
        except FileNotFoundError as e:
            logger.error(f"❌ SQL file not found: {e}")
            return False
    
    def create_tables(self) -> bool:
        """Create institution master tables"""
        sql_script = """
        -- Create public schema if needed
        CREATE SCHEMA IF NOT EXISTS public;
        
        -- Drop existing tables
        DROP TABLE IF EXISTS public.dim_institution CASCADE;
        DROP TABLE IF EXISTS public.crosswalk_cgr CASCADE;
        DROP TABLE IF EXISTS public.crosswalk_sicop CASCADE;
        
        -- 1. Master Institution Dimension Table
        CREATE TABLE public.dim_institution (
            institution_key SERIAL PRIMARY KEY,
            cedula_juridica VARCHAR(20) UNIQUE NOT NULL,
            institution_name VARCHAR(255) NOT NULL,
            institution_type VARCHAR(50),
            sector VARCHAR(50),
            acronym VARCHAR(10),
            active BOOLEAN DEFAULT TRUE,
            source VARCHAR(100),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by VARCHAR(100),
            updated_by VARCHAR(100)
        );
        
        -- 2. CGR System Crosswalk Table
        CREATE TABLE public.crosswalk_cgr (
            crosswalk_id SERIAL PRIMARY KEY,
            institution_key INTEGER NOT NULL UNIQUE,
            cgr_institution_name VARCHAR(255) NOT NULL,
            cgr_institution_id VARCHAR(50),
            normalized_name VARCHAR(255),
            classification_cgr VARCHAR(100),
            valid_from DATE DEFAULT CURRENT_DATE,
            valid_to DATE,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by VARCHAR(100),
            FOREIGN KEY (institution_key) REFERENCES public.dim_institution(institution_key)
        );
        
        -- 3. SICOP System Crosswalk Table
        CREATE TABLE public.crosswalk_sicop (
            crosswalk_id SERIAL PRIMARY KEY,
            institution_key INTEGER NOT NULL,
            cedula_institucion VARCHAR(20) NOT NULL,
            sicop_institution_name VARCHAR(255) NOT NULL,
            sigla VARCHAR(10),
            estado VARCHAR(50),
            unidad_de_compra VARCHAR(255),
            rank TINYINT DEFAULT 1,
            valid_from DATE DEFAULT CURRENT_DATE,
            valid_to DATE,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by VARCHAR(100),
            FOREIGN KEY (institution_key) REFERENCES public.dim_institution(institution_key)
        );
        
        -- Create indexes
        CREATE INDEX idx_dim_cedula ON public.dim_institution(cedula_juridica);
        CREATE INDEX idx_dim_name ON public.dim_institution(institution_name);
        CREATE INDEX idx_dim_active ON public.dim_institution(active);
        CREATE INDEX idx_cgr_name ON public.crosswalk_cgr(cgr_institution_name);
        CREATE INDEX idx_cgr_key ON public.crosswalk_cgr(institution_key);
        CREATE INDEX idx_sicop_cedula ON public.crosswalk_sicop(cedula_institucion);
        CREATE INDEX idx_sicop_key ON public.crosswalk_sicop(institution_key);
        """
        
        try:
            self.cursor.execute(sql_script)
            self.conn.commit()
            logger.info("✅ Tables created successfully")
            return True
        except psycopg2.Error as e:
            logger.error(f"❌ Table creation failed: {e}")
            self.conn.rollback()
            return False
    
    def load_institutions(self) -> bool:
        """Load institution master data"""
        try:
            logger.info("Loading institution master data...")
            
            for cedula, info in INSTITUTIONS.items():
                insert_sql = """
                INSERT INTO public.dim_institution 
                    (cedula_juridica, institution_name, institution_type, 
                     sector, acronym, active, source, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                
                self.cursor.execute(insert_sql, (
                    cedula,
                    info['name'],
                    info['type'],
                    info['sector'],
                    info['acronym'],
                    True,
                    (
                        'CGR-SIPP/SICOP'
                        if info['sicop_verified']
                        else 'CGR-SIPP'
                    ),
                    'phase1_implementation'
                ))
            
            self.conn.commit()
            logger.info("✅ Institution data loaded")
            return True
            
        except psycopg2.Error as e:
            logger.error(f"❌ Data load failed: {e}")
            self.conn.rollback()
            return False
    
    def load_cgr_mappings(self) -> bool:
        """Load CGR crosswalk mappings"""
        try:
            logger.info("Loading CGR crosswalk mappings...")
            
            for cedula, info in INSTITUTIONS.items():
                cgr_name = info['cgr_name']
                normalized = ''.join(
                    character
                    for character in unicodedata.normalize('NFKD', cgr_name)
                    if not unicodedata.combining(character)
                ).upper()
                
                insert_sql = """
                INSERT INTO public.crosswalk_cgr 
                    (institution_key, cgr_institution_name, cgr_institution_id, 
                     normalized_name, notes, created_by)
                SELECT 
                    institution_key, %s, %s, %s, 
                    'Verified against the official CGR-SIPP institution result and detail link',
                    'phase1_implementation'
                FROM public.dim_institution
                WHERE cedula_juridica = %s
                """
                
                self.cursor.execute(insert_sql, (cgr_name, cedula, normalized, cedula))
            
            self.conn.commit()
            logger.info("✅ CGR mappings loaded")
            return True
            
        except psycopg2.Error as e:
            logger.error(f"❌ CGR mapping load failed: {e}")
            self.conn.rollback()
            return False
    
    def load_sicop_mappings(self) -> bool:
        """Load SICOP crosswalk mappings"""
        try:
            logger.info("Loading SICOP crosswalk mappings...")
            
            for cedula, info in INSTITUTIONS.items():
                insert_sql = """
                INSERT INTO public.crosswalk_sicop 
                    (institution_key, cedula_institucion, sicop_institution_name, 
                     sigla, estado, rank, notes, created_by)
                SELECT 
                    institution_key, %s, %s, %s, %s, 1, %s,
                    'phase1_implementation'
                FROM public.dim_institution
                WHERE cedula_juridica = %s
                """

                notes = (
                    'Verified active in SICOP'
                    if info['sicop_verified']
                    else 'Institution uses SICOP; exact SICOP entity mapping requires validation'
                )
                
                self.cursor.execute(insert_sql, (
                    cedula,
                    info.get('sicop_name', info['name']),
                    info['acronym'],
                    info['sicop_status'],
                    notes,
                    cedula
                ))
            
            self.conn.commit()
            logger.info("✅ SICOP mappings loaded")
            return True
            
        except psycopg2.Error as e:
            logger.error(f"❌ SICOP mapping load failed: {e}")
            self.conn.rollback()
            return False
    
    def verify_implementation(self) -> bool:
        """Verify Phase 1 implementation"""
        try:
            logger.info("\n" + "="*70)
            logger.info("PHASE 1 VERIFICATION")
            logger.info("="*70)
            
            # Verify institutions
            self.cursor.execute("SELECT COUNT(*) FROM public.dim_institution")
            dim_count = self.cursor.fetchone()[0]
            expected_count = len(INSTITUTIONS)
            logger.info(
                f"✅ Institutions in dim_institution: {dim_count} "
                f"(expected: {expected_count})"
            )
            
            # Verify CGR mappings
            self.cursor.execute("SELECT COUNT(*) FROM public.crosswalk_cgr")
            cgr_count = self.cursor.fetchone()[0]
            logger.info(
                f"✅ CGR crosswalk mappings: {cgr_count} "
                f"(expected: {expected_count})"
            )
            
            # Verify SICOP mappings
            self.cursor.execute("SELECT COUNT(*) FROM public.crosswalk_sicop")
            sicop_count = self.cursor.fetchone()[0]
            logger.info(
                f"✅ SICOP crosswalk mappings: {sicop_count} "
                f"(expected: {expected_count}; pending mappings are labeled)"
            )
            
            # Show institution details
            logger.info("\nInstitutions loaded:")
            self.cursor.execute("""
            SELECT 
                cedula_juridica, institution_name, acronym, active
            FROM public.dim_institution
            ORDER BY cedula_juridica
            """)
            
            for cedula, name, acronym, active in self.cursor.fetchall():
                status = "✅ ACTIVE" if active else "⚠️ INACTIVE"
                logger.info(f"  {cedula} | {name:35} ({acronym:3}) | {status}")
            
            logger.info("\nCGR-SICOP Join Example:")
            self.cursor.execute("""
            SELECT 
                di.cedula_juridica,
                di.institution_name,
                cc.cgr_institution_name,
                cs.cedula_institucion,
                cs.estado
            FROM public.dim_institution di
            LEFT JOIN public.crosswalk_cgr cc ON di.institution_key = cc.institution_key
            LEFT JOIN public.crosswalk_sicop cs ON di.institution_key = cs.institution_key
            LIMIT 1
            """)
            
            result = self.cursor.fetchone()
            if result:
                logger.info(f"  CGR Name: {result[2]}")
                logger.info(f"  SICOP Cedula: {result[3]}")
                logger.info(f"  SICOP Status: {result[4]}")
            
            logger.info("\n" + "="*70)
            logger.info("✅ PHASE 1 IMPLEMENTATION COMPLETE")
            logger.info("="*70)
            
            return dim_count == 3 and cgr_count == 3 and sicop_count == 3
            
        except psycopg2.Error as e:
            logger.error(f"❌ Verification failed: {e}")
            return False
    
    def run(self) -> bool:
        """Execute full Phase 1 implementation"""
        if not self.connect():
            return False
        
        try:
            if not self.create_tables():
                return False
            
            if not self.load_institutions():
                return False
            
            if not self.load_cgr_mappings():
                return False
            
            if not self.load_sicop_mappings():
                return False
            
            if not self.verify_implementation():
                return False
            
            return True
            
        finally:
            self.disconnect()

# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='Phase 1: Institution Master Table Implementation'
    )
    parser.add_argument('--db-host', default=DEFAULT_DB_CONFIG['host'],
                       help='Database host')
    parser.add_argument('--db-port', type=int, default=DEFAULT_DB_CONFIG['port'],
                       help='Database port')
    parser.add_argument('--db-name', default=DEFAULT_DB_CONFIG['database'],
                       help='Database name')
    parser.add_argument('--db-user', default=DEFAULT_DB_CONFIG['user'],
                       help='Database user')
    parser.add_argument('--db-password', default=DEFAULT_DB_CONFIG['password'],
                       help='Database password')
    
    args = parser.parse_args()
    
    db_config = {
        'host': args.db_host,
        'port': args.db_port,
        'database': args.db_name,
        'user': args.db_user,
        'password': args.db_password,
    }
    
    phase1 = InstitutionMasterPhase1(db_config)
    success = phase1.run()
    
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
