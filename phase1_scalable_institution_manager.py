"""
Phase 1 Extended: Scalable Institution Manager

Extends the base Phase 1 implementation to support dynamic institution discovery,
registration, and mapping from multiple sources (dashboard, API, manual).

Maintains the core dim_institution and crosswalk tables while adding capabilities
to efficiently add new institutions without modifying code.
"""

import psycopg2
import logging
import json
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from abc import ABC, abstractmethod

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class Institution:
    """Represents a Costa Rican institution."""
    cedula_juridica: str
    institution_name: str
    institution_type: str
    sector: str
    acronym: str
    parent_institution_key: Optional[int] = None
    active: bool = True
    
    def __post_init__(self):
        """Normalize data."""
        self.cedula_juridica = self.cedula_juridica.strip()
        self.institution_name = self.institution_name.strip()
        self.institution_type = self.institution_type.strip().upper()
        self.sector = self.sector.strip().upper()
        self.acronym = self.acronym.strip().upper()


@dataclass
class CGRMapping:
    """Maps institution to CGR-SIPP system."""
    cgr_institution_name: str
    normalized_name: str
    cgr_sector: Optional[str] = None
    cgr_subsector: Optional[str] = None
    valid_from: str = None
    valid_to: Optional[str] = None
    
    def __post_init__(self):
        if self.valid_from is None:
            self.valid_from = datetime.now().strftime('%Y-%m-%d')


@dataclass
class SICOPMapping:
    """Maps institution to SICOP system."""
    cedula_institucion: str
    sigla: str
    estado: str = "Activo"
    rank: int = 1  # 1=main, >1=procurement unit
    valid_from: str = None
    valid_to: Optional[str] = None
    
    def __post_init__(self):
        if self.valid_from is None:
            self.valid_from = datetime.now().strftime('%Y-%m-%d')


class InstitutionSource(ABC):
    """Abstract base class for institution data sources."""
    
    @abstractmethod
    def discover_institutions(self) -> List[Institution]:
        """Discover institutions from this source."""
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Get source name for logging."""
        pass


class ManualInstitutionSource(InstitutionSource):
    """Allows manual registration of institutions via Python dicts."""
    
    def __init__(self):
        self.institutions = []
    
    def add_institution(self, institution_data: Dict) -> None:
        """Add a single institution."""
        inst = Institution(**institution_data)
        self.institutions.append(inst)
        logger.info(f"Added institution: {inst.institution_name} ({inst.cedula_juridica})")
    
    def add_batch(self, institutions_data: List[Dict]) -> None:
        """Add multiple institutions."""
        for data in institutions_data:
            self.add_institution(data)
    
    def discover_institutions(self) -> List[Institution]:
        return self.institutions
    
    def get_name(self) -> str:
        return "Manual Registration"


class CSVInstitutionSource(InstitutionSource):
    """Loads institutions from CSV file."""
    
    def __init__(self, csv_file_path: str):
        self.csv_file_path = csv_file_path
    
    def discover_institutions(self) -> List[Institution]:
        """Load institutions from CSV."""
        import csv
        institutions = []
        
        try:
            with open(self.csv_file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        institution = Institution(
                            cedula_juridica=row['cedula_juridica'],
                            institution_name=row['institution_name'],
                            institution_type=row.get('institution_type', 'OTRO'),
                            sector=row.get('sector', 'OTROS'),
                            acronym=row.get('acronym', ''),
                            active=row.get('active', 'true').lower() == 'true'
                        )
                        institutions.append(institution)
                    except Exception as e:
                        logger.warning(f"Skipping row due to error: {e}")
            
            logger.info(f"Loaded {len(institutions)} institutions from {self.csv_file_path}")
        except FileNotFoundError:
            logger.error(f"CSV file not found: {self.csv_file_path}")
        
        return institutions
    
    def get_name(self) -> str:
        return f"CSV File ({self.csv_file_path})"


class JSONInstitutionSource(InstitutionSource):
    """Loads institutions from JSON file."""
    
    def __init__(self, json_file_path: str):
        self.json_file_path = json_file_path
    
    def discover_institutions(self) -> List[Institution]:
        """Load institutions from JSON."""
        institutions = []
        
        try:
            with open(self.json_file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                institutions_list = data if isinstance(data, list) else data.get('institutions', [])
                
                for item in institutions_list:
                    try:
                        institution = Institution(**item)
                        institutions.append(institution)
                    except Exception as e:
                        logger.warning(f"Skipping item due to error: {e}")
            
            logger.info(f"Loaded {len(institutions)} institutions from {self.json_file_path}")
        except FileNotFoundError:
            logger.error(f"JSON file not found: {self.json_file_path}")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {self.json_file_path}: {e}")
        
        return institutions
    
    def get_name(self) -> str:
        return f"JSON File ({self.json_file_path})"


class ScalableInstitutionManager:
    """
    Manages institution master data with support for multiple sources
    and dynamic institution discovery.
    """
    
    def __init__(self, db_host: str, db_name: str, db_user: str, db_password: str, db_port: int = 5432):
        self.db_host = db_host
        self.db_name = db_name
        self.db_user = db_user
        self.db_password = db_password
        self.db_port = db_port
        self.conn = None
        self.sources: List[InstitutionSource] = []
        self.discovered_institutions: Dict[str, Institution] = {}
    
    def connect(self) -> bool:
        """Connect to database."""
        try:
            self.conn = psycopg2.connect(
                host=self.db_host,
                database=self.db_name,
                user=self.db_user,
                password=self.db_password,
                port=self.db_port
            )
            logger.info("Database connection established")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    def disconnect(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")
    
    def add_source(self, source: InstitutionSource) -> None:
        """Add an institution data source."""
        self.sources.append(source)
        logger.info(f"Added source: {source.get_name()}")
    
    def discover_all(self) -> Dict[str, Institution]:
        """Discover institutions from all sources."""
        self.discovered_institutions = {}
        
        for source in self.sources:
            logger.info(f"Discovering institutions from {source.get_name()}...")
            try:
                institutions = source.discover_institutions()
                for inst in institutions:
                    # Use cédula as unique key; last source wins if duplicates
                    self.discovered_institutions[inst.cedula_juridica] = inst
                    logger.debug(f"Discovered: {inst.institution_name} ({inst.cedula_juridica})")
            except Exception as e:
                logger.error(f"Error discovering from {source.get_name()}: {e}")
        
        logger.info(f"Total unique institutions discovered: {len(self.discovered_institutions)}")
        return self.discovered_institutions
    
    def get_existing_institutions(self) -> Dict[str, Dict]:
        """Get all institutions already in dim_institution."""
        if not self.conn:
            logger.error("Not connected to database")
            return {}
        
        existing = {}
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                SELECT cedula_juridica, institution_name, institution_key
                FROM dim_institution
                WHERE active = true
            """)
            for row in cursor.fetchall():
                existing[row[0]] = {'name': row[1], 'key': row[2]}
            cursor.close()
            logger.info(f"Found {len(existing)} existing institutions in database")
        except Exception as e:
            logger.error(f"Error querying existing institutions: {e}")
        
        return existing
    
    def identify_new_institutions(self) -> Dict[str, Institution]:
        """Identify institutions not yet in database."""
        existing = self.get_existing_institutions()
        new_institutions = {}
        
        for cedula, inst in self.discovered_institutions.items():
            if cedula not in existing:
                new_institutions[cedula] = inst
        
        logger.info(f"Found {len(new_institutions)} new institutions to register")
        return new_institutions
    
    def register_institution(self, institution: Institution, 
                            cgr_mapping: CGRMapping, 
                            sicop_mapping: SICOPMapping) -> bool:
        """Register a new institution with CGR and SICOP mappings."""
        if not self.conn:
            logger.error("Not connected to database")
            return False
        
        try:
            cursor = self.conn.cursor()
            
            # 1. Insert into dim_institution
            cursor.execute("""
                INSERT INTO dim_institution 
                (cedula_juridica, institution_name, institution_type, sector, acronym, active)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING institution_key
            """, (
                institution.cedula_juridica,
                institution.institution_name,
                institution.institution_type,
                institution.sector,
                institution.acronym,
                institution.active
            ))
            
            institution_key = cursor.fetchone()[0]
            logger.info(f"Created institution record: {institution.institution_name} (key={institution_key})")
            
            # 2. Insert into crosswalk_cgr
            cursor.execute("""
                INSERT INTO crosswalk_cgr 
                (institution_key, cgr_institution_name, normalized_name, cgr_sector, cgr_subsector, valid_from)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                institution_key,
                cgr_mapping.cgr_institution_name,
                cgr_mapping.normalized_name,
                cgr_mapping.cgr_sector,
                cgr_mapping.cgr_subsector,
                cgr_mapping.valid_from
            ))
            logger.info(f"Created CGR mapping for institution_key={institution_key}")
            
            # 3. Insert into crosswalk_sicop
            cursor.execute("""
                INSERT INTO crosswalk_sicop 
                (institution_key, cedula_institucion, sigla, estado, rank, valid_from)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                institution_key,
                sicop_mapping.cedula_institucion,
                sicop_mapping.sigla,
                sicop_mapping.estado,
                sicop_mapping.rank,
                sicop_mapping.valid_from
            ))
            logger.info(f"Created SICOP mapping for institution_key={institution_key}")
            
            self.conn.commit()
            logger.info(f"✅ Successfully registered institution: {institution.institution_name}")
            cursor.close()
            return True
            
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error registering institution {institution.institution_name}: {e}")
            return False
    
    def bulk_register_with_mappings(self, 
                                   institutions_with_mappings: List[Dict]) -> Dict[str, bool]:
        """
        Bulk register multiple institutions with their mappings.
        
        Expected format for each item:
        {
            'institution': {...},  # Institution dict
            'cgr_mapping': {...},  # CGRMapping dict
            'sicop_mapping': {...}  # SICOPMapping dict
        }
        """
        results = {}
        
        for item in institutions_with_mappings:
            try:
                inst = Institution(**item['institution'])
                cgr_map = CGRMapping(**item['cgr_mapping'])
                sicop_map = SICOPMapping(**item['sicop_mapping'])
                
                success = self.register_institution(inst, cgr_map, sicop_map)
                results[inst.cedula_juridica] = success
                
            except Exception as e:
                logger.error(f"Error processing item: {e}")
                results[item.get('cedula_juridica', 'unknown')] = False
        
        return results
    
    def generate_registration_template(self, institutions: Dict[str, Institution]) -> str:
        """Generate a JSON template for manual registration of institutions."""
        template = []
        
        for cedula, inst in institutions.items():
            template.append({
                "institution": {
                    "cedula_juridica": inst.cedula_juridica,
                    "institution_name": inst.institution_name,
                    "institution_type": inst.institution_type,
                    "sector": inst.sector,
                    "acronym": inst.acronym,
                    "active": inst.active
                },
                "cgr_mapping": {
                    "cgr_institution_name": inst.institution_name,  # Usually matches
                    "normalized_name": inst.institution_name.upper().replace('Á', 'A').replace('É', 'E'),
                    "cgr_sector": None,  # Fill in if known
                    "cgr_subsector": None  # Fill in if known
                },
                "sicop_mapping": {
                    "cedula_institucion": cedula,
                    "sigla": inst.acronym,
                    "estado": "Activo",
                    "rank": 1
                }
            })
        
        return json.dumps(template, ensure_ascii=False, indent=2)
    
    def get_statistics(self) -> Dict:
        """Get statistics about registered institutions."""
        if not self.conn:
            return {}
        
        try:
            cursor = self.conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM dim_institution WHERE active = true")
            total_active = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(DISTINCT sector) FROM dim_institution WHERE active = true")
            sectors = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT institution_type, COUNT(*) as count
                FROM dim_institution WHERE active = true
                GROUP BY institution_type
                ORDER BY count DESC
            """)
            types = {row[0]: row[1] for row in cursor.fetchall()}
            
            cursor.close()
            
            return {
                'total_active': total_active,
                'unique_sectors': sectors,
                'by_type': types,
                'discovered': len(self.discovered_institutions),
                'new': len(self.identify_new_institutions())
            }
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {}
    
    def print_discovery_report(self) -> None:
        """Print a report of discovered vs existing institutions."""
        print("\n" + "="*80)
        print("INSTITUTION DISCOVERY REPORT")
        print("="*80)
        
        print(f"\nTotal Discovered: {len(self.discovered_institutions)}")
        print(f"Sources: {len(self.sources)}")
        
        existing = self.get_existing_institutions()
        new = self.identify_new_institutions()
        
        print(f"\nExisting in Database: {len(existing)}")
        print(f"New to Register: {len(new)}")
        
        if new:
            print("\n" + "-"*80)
            print("NEW INSTITUTIONS TO REGISTER:")
            print("-"*80)
            for cedula, inst in sorted(new.items()):
                print(f"  {cedula:12} | {inst.institution_name:50} | {inst.acronym}")
        
        stats = self.get_statistics()
        if stats:
            print("\n" + "-"*80)
            print("DATABASE STATISTICS:")
            print("-"*80)
            print(f"  Active Institutions: {stats.get('total_active', 'N/A')}")
            print(f"  Unique Sectors: {stats.get('unique_sectors', 'N/A')}")
            print(f"  By Type: {stats.get('by_type', {})}")
        
        print("\n" + "="*80 + "\n")


def main():
    """Example usage of the scalable institution manager."""
    import os
    from dotenv import load_dotenv
    
    # Load environment
    load_dotenv()
    
    db_config = {
        'db_host': os.getenv('DB_HOST', 'localhost'),
        'db_name': os.getenv('DB_NAME', 'sicop_open_data'),
        'db_user': os.getenv('DB_USER', 'postgres'),
        'db_password': os.getenv('DB_PASSWORD', ''),
        'db_port': int(os.getenv('DB_PORT', 5432))
    }
    
    # Initialize manager
    manager = ScalableInstitutionManager(**db_config)
    
    # Connect to database
    if not manager.connect():
        logger.error("Failed to connect to database")
        return
    
    # Example: Add multiple sources
    # 1. Manual source (hardcoded institutions)
    manual_source = ManualInstitutionSource()
    manual_source.add_batch([
        {
            'cedula_juridica': '3014042058',
            'institution_name': 'Municipalidad de San José',
            'institution_type': 'MUNICIPALIDAD',
            'sector': 'MUNICIPAL',
            'acronym': 'MSJ'
        },
        {
            'cedula_juridica': '3014042053',
            'institution_name': 'Municipalidad de Montes de Oca',
            'institution_type': 'MUNICIPALIDAD',
            'sector': 'MUNICIPAL',
            'acronym': 'MMA'
        }
    ])
    manager.add_source(manual_source)
    
    # 2. CSV source (if file exists)
    if os.path.exists('institutions.csv'):
        manager.add_source(CSVInstitutionSource('institutions.csv'))
    
    # 3. JSON source (if file exists)
    if os.path.exists('institutions.json'):
        manager.add_source(JSONInstitutionSource('institutions.json'))
    
    # Discover all institutions
    manager.discover_all()
    
    # Print discovery report
    manager.print_discovery_report()
    
    # Get new institutions to register
    new_institutions = manager.identify_new_institutions()
    
    if new_institutions:
        # Generate registration template
        print("\nGenerating registration template...")
        template_json = manager.generate_registration_template(new_institutions)
        
        # Save template to file
        with open('institutions_to_register.json', 'w', encoding='utf-8') as f:
            f.write(template_json)
        print("✅ Template saved to institutions_to_register.json")
        print("\nEdit this file and use bulk_register_with_mappings() to register all institutions")
    
    # Disconnect
    manager.disconnect()


if __name__ == '__main__':
    main()
