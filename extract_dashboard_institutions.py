"""
Extract all institutions from the Observador Dashboard database.
Generates CSV file with all institutions ready for Phase 1 Extended.
"""

import psycopg2
import os
import csv
from dotenv import load_dotenv
from typing import List, Dict

# Load environment
load_dotenv()

DB_HOST = os.getenv('POSTGRES_HOST') or os.getenv('DB_HOST', 'localhost')
DB_NAME = os.getenv('POSTGRES_DB') or os.getenv('DB_NAME', 'sicop_open_data')
DB_USER = os.getenv('POSTGRES_USER') or os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('POSTGRES_PASSWORD') or os.getenv('DB_PASSWORD', '')
DB_PORT = int(os.getenv('POSTGRES_PORT') or os.getenv('DB_PORT', 5432))

def extract_institutions_from_sicop() -> List[Dict]:
    """
    Extract all unique institutions from SICOP database.
    
    Returns list of institutions with:
    - cedula_juridica (cedula)
    - institution_name (nombre)
    - acronym (sigla)
    """
    institutions = []
    
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            port=DB_PORT
        )
        
        cursor = conn.cursor()
        
        # Query unique institutions from SICOP's instituciones_compradoras table
        query = """
        SELECT DISTINCT
            cedula_institucion,
            nombre_institucion,
            sigla
        FROM instituciones_compradoras
        WHERE cedula_institucion IS NOT NULL
        AND nombre_institucion IS NOT NULL
        ORDER BY nombre_institucion
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        for row in rows:
            cedula, name, sigla = row
            
            # Determine institution type (heuristic based on name)
            inst_type = determine_institution_type(name)
            sector = determine_sector(inst_type)
            
            institutions.append({
                'cedula_juridica': cedula.replace('-', ''),  # Normalize: remove hyphens
                'institution_name': name,
                'institution_type': inst_type,
                'sector': sector,
                'acronym': sigla if sigla else derive_acronym(name),
                'active': 'true'
            })
        
        cursor.close()
        conn.close()
        
        print(f"[OK] Extracted {len(institutions)} institutions from SICOP")
        
    except Exception as e:
        print(f"[ERROR] Error querying SICOP: {e}")
    
    return institutions


def extract_institutions_from_cgr() -> List[Dict]:
    """
    Extract institutions from CGR data.
    Uses SICOP data as source for consistency.
    """
    # CGR data comes through SICOP, so use SICOP extraction
    return extract_institutions_from_sicop()


def determine_institution_type(name: str) -> str:
    """
    Classify institution type based on name.
    """
    name_upper = name.upper()
    
    if 'MUNICIPALIDAD' in name_upper or 'MUNICIPIO' in name_upper:
        return 'MUNICIPALIDAD'
    elif 'MINISTERIO' in name_upper or 'MINISTRO' in name_upper:
        return 'MINISTERIO'
    elif 'INSTITUTO' in name_upper:
        return 'INSTITUTO'
    elif 'UNIVERSIDAD' in name_upper:
        return 'UNIVERSIDAD'
    elif 'CAJA' in name_upper:
        return 'CAJA'
    elif 'JUNTA' in name_upper:
        return 'JUNTA'
    elif 'CONSEJO' in name_upper:
        return 'CONSEJO'
    elif 'TRIBUNAL' in name_upper or 'CORTE' in name_upper:
        return 'TRIBUNAL'
    elif 'AUTORIDAD' in name_upper:
        return 'AUTORIDAD'
    elif 'BANCO' in name_upper:
        return 'BANCO'
    elif 'COLEGIO' in name_upper:
        return 'COLEGIO'
    elif 'SOCIEDAD' in name_upper:
        return 'EMPRESA'
    else:
        return 'OTRO'


def determine_sector(inst_type: str) -> str:
    """
    Classify institution sector based on type.
    """
    if inst_type in ['MUNICIPALIDAD']:
        return 'MUNICIPAL'
    elif inst_type in ['MINISTERIO', 'TRIBUNAL', 'CONSEJO', 'AUTORIDAD']:
        return 'CENTRAL'
    elif inst_type in ['UNIVERSIDAD', 'INSTITUTO', 'COLEGIO']:
        return 'EDUCACION'
    elif inst_type in ['CAJA', 'BANCO']:
        return 'FINANCIERO'
    elif inst_type in ['EMPRESA', 'SOCIEDAD']:
        return 'EMPRESA'
    else:
        return 'OTROS'


def derive_acronym(name: str) -> str:
    """
    Derive acronym from institution name.
    Takes first letter of each word (up to 5 letters max).
    """
    words = name.split()
    acronym = ''.join([word[0].upper() for word in words if word])[:5]
    return acronym if acronym else name[:3].upper()


def save_to_csv(institutions: List[Dict], filename: str = 'dashboard_institutions.csv') -> str:
    """
    Save institutions to CSV file.
    """
    if not institutions:
        print("[ERROR] No institutions to save")
        return None
    
    filepath = os.path.join(
        os.path.dirname(__file__),
        filename
    )
    
    try:
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['cedula_juridica', 'institution_name', 'institution_type', 'sector', 'acronym', 'active']
            )
            writer.writeheader()
            writer.writerows(institutions)
        
        print(f"[OK] Saved {len(institutions)} institutions to {filepath}")
        return filepath
        
    except Exception as e:
        print(f"[ERROR] Error saving CSV: {e}")
        return None


def print_summary(institutions: List[Dict]) -> None:
    """
    Print summary statistics.
    """
    print("\n" + "="*80)
    print("INSTITUTIONS EXTRACTED FROM OBSERVADOR DASHBOARD")
    print("="*80)
    
    print(f"\nTotal Institutions: {len(institutions)}")
    
    # By Type
    type_counts = {}
    for inst in institutions:
        t = inst['institution_type']
        type_counts[t] = type_counts.get(t, 0) + 1
    
    print("\nBy Type:")
    for t in sorted(type_counts.keys()):
        print(f"  {t:20} {type_counts[t]:3} institutions")
    
    # By Sector
    sector_counts = {}
    for inst in institutions:
        s = inst['sector']
        sector_counts[s] = sector_counts.get(s, 0) + 1
    
    print("\nBy Sector:")
    for s in sorted(sector_counts.keys()):
        print(f"  {s:20} {sector_counts[s]:3} institutions")
    
    # Sample institutions
    print("\nSample Institutions:")
    for inst in institutions[:10]:
        print(f"  {inst['cedula_juridica']} | {inst['institution_name']:40} | {inst['acronym']}")
    
    if len(institutions) > 10:
        print(f"  ... and {len(institutions) - 10} more")
    
    print("\n" + "="*80)


def main():
    """
    Main extraction workflow.
    """
    print("[*] Extracting institutions from Observador Dashboard...")
    print(f"    Database: {DB_NAME} @ {DB_HOST}")
    
    # Extract from SICOP (authoritative source)
    institutions = extract_institutions_from_sicop()
    
    if institutions:
        # Save to CSV
        csv_file = save_to_csv(institutions, 'dashboard_institutions.csv')
        
        # Print summary
        print_summary(institutions)
        
        if csv_file:
            print(f"\n[OK] Ready for Phase 1 Extended!")
            print(f"     Next step: python phase1_scalable_institution_manager.py")
    else:
        print("[ERROR] No institutions found")


if __name__ == '__main__':
    main()
