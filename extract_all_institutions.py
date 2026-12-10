"""
Comprehensive institution extraction from all available sources.
Searches multiple tables to find all institutions.
"""

import psycopg2
import os
import csv
from dotenv import load_dotenv
from typing import List, Dict, Set

# Load environment
load_dotenv()

DB_HOST = os.getenv('POSTGRES_HOST') or os.getenv('DB_HOST', 'localhost')
DB_NAME = os.getenv('POSTGRES_DB') or os.getenv('DB_NAME', 'sicop_open_data')
DB_USER = os.getenv('POSTGRES_USER') or os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('POSTGRES_PASSWORD') or os.getenv('DB_PASSWORD', '')
DB_PORT = int(os.getenv('POSTGRES_PORT') or os.getenv('DB_PORT', 5432))

def get_all_tables() -> List[str]:
    """Get all tables in the database."""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            port=DB_PORT
        )
        cursor = conn.cursor()
        cursor.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        return tables
    except Exception as e:
        print(f"[ERROR] Error listing tables: {e}")
        return []


def extract_from_table(table_name: str, cedula_col: str, name_col: str, sigla_col: str = None) -> List[Dict]:
    """
    Extract institutions from a specific table.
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
        
        # Check if columns exist
        cursor.execute(f"""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = '{table_name}'
        """)
        cols = {row[0] for row in cursor.fetchall()}
        
        if cedula_col not in cols or name_col not in cols:
            cursor.close()
            conn.close()
            return []
        
        # Build query
        select_cols = f"{cedula_col}, {name_col}"
        if sigla_col and sigla_col in cols:
            select_cols += f", {sigla_col}"
        
        query = f"""
            SELECT DISTINCT {select_cols}
            FROM {table_name}
            WHERE {cedula_col} IS NOT NULL
            AND {name_col} IS NOT NULL
            ORDER BY {name_col}
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        for row in rows:
            cedula = row[0]
            name = row[1]
            sigla = row[2] if len(row) > 2 else None
            
            if cedula and name:
                institutions.append({
                    'cedula': cedula,
                    'name': name,
                    'sigla': sigla,
                    'source': table_name
                })
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"[WARN] Error extracting from {table_name}: {e}")
    
    return institutions


def search_all_sources() -> List[Dict]:
    """
    Search all potential tables for institutions.
    """
    all_institutions = {}
    
    print("[*] Listing all database tables...")
    tables = get_all_tables()
    print(f"[OK] Found {len(tables)} tables\n")
    
    # Define search patterns for different table structures
    patterns = [
        # Table, cedula column, name column, acronym/sigla column
        ('instituciones_compradoras', 'cedula_institucion', 'nombre_institucion', 'sigla'),
        ('institutions', 'cedula', 'nombre', 'sigla'),
        ('dim_institution', 'cedula_juridica', 'institution_name', 'acronym'),
        ('institutions_buyers', 'cedula_institucion', 'nombre_institucion', None),
        ('compras', 'cedula_institucion', 'nombre_institucion', None),
        ('proveedores', 'cedula_juridica', 'razon_social', None),
    ]
    
    print("[*] Searching for institutions in known tables...")
    for table, cedula_col, name_col, sigla_col in patterns:
        if table in tables:
            print(f"  Checking {table}...", end=" ")
            institutions = extract_from_table(table, cedula_col, name_col, sigla_col)
            if institutions:
                print(f"Found {len(institutions)}")
                for inst in institutions:
                    key = inst['cedula'].replace('-', '') if inst['cedula'] else None
                    if key and key not in all_institutions:
                        all_institutions[key] = inst
            else:
                print("No results")
    
    print(f"\n[OK] Total unique institutions: {len(all_institutions)}")
    return list(all_institutions.values())


def classify_and_save(institutions: List[Dict], filename: str = 'all_dashboard_institutions.csv') -> str:
    """
    Classify institutions and save to CSV.
    """
    def determine_institution_type(name: str) -> str:
        name_upper = name.upper()
        if 'MUNICIPALIDAD' in name_upper or 'MUNICIPIO' in name_upper:
            return 'MUNICIPALIDAD'
        elif 'MINISTERIO' in name_upper:
            return 'MINISTERIO'
        elif 'INSTITUTO' in name_upper:
            return 'INSTITUTO'
        elif 'UNIVERSIDAD' in name_upper:
            return 'UNIVERSIDAD'
        elif 'CAJA' in name_upper:
            return 'CAJA'
        elif 'MEP' in name_upper or 'EDUCACION' in name_upper:
            return 'MINISTERIO'
        else:
            return 'OTRO'
    
    def determine_sector(inst_type: str) -> str:
        if inst_type == 'MUNICIPALIDAD':
            return 'MUNICIPAL'
        elif inst_type in ['MINISTERIO']:
            return 'CENTRAL'
        elif inst_type == 'UNIVERSIDAD':
            return 'EDUCACION'
        elif inst_type == 'CAJA':
            return 'FINANCIERO'
        else:
            return 'OTROS'
    
    classified = []
    for inst in institutions:
        cedula_norm = inst['cedula'].replace('-', '') if inst['cedula'] else ''
        name = inst['name'].strip() if inst['name'] else ''
        sigla = inst.get('sigla', '').strip() if inst.get('sigla') else name[:3].upper()
        
        inst_type = determine_institution_type(name)
        sector = determine_sector(inst_type)
        
        classified.append({
            'cedula_juridica': cedula_norm,
            'institution_name': name,
            'institution_type': inst_type,
            'sector': sector,
            'acronym': sigla,
            'active': 'true',
            'source': inst.get('source', 'unknown')
        })
    
    filepath = os.path.join(
        os.path.dirname(__file__),
        filename
    )
    
    try:
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=['cedula_juridica', 'institution_name', 'institution_type', 'sector', 'acronym', 'active', 'source']
            )
            writer.writeheader()
            writer.writerows(classified)
        
        print(f"[OK] Saved {len(classified)} institutions to {filepath}")
        return filepath
        
    except Exception as e:
        print(f"[ERROR] Error saving CSV: {e}")
        return None


def print_summary(institutions: List[Dict]) -> None:
    """Print summary statistics."""
    print("\n" + "="*80)
    print("ALL INSTITUTIONS FROM DATABASE")
    print("="*80)
    
    print(f"\nTotal Unique Institutions: {len(institutions)}")
    
    # Group by type
    type_counts = {}
    for inst in institutions:
        inst_type = determine_institution_type(inst['name'])
        type_counts[inst_type] = type_counts.get(inst_type, 0) + 1
    
    print("\nBy Type:")
    for t in sorted(type_counts.keys()):
        print(f"  {t:20} {type_counts[t]:3} institutions")
    
    # Sample
    print("\nSample Institutions:")
    for inst in sorted(institutions, key=lambda x: x['name'])[:15]:
        print(f"  {inst['cedula']:15} | {inst['name']:40} | {inst.get('source', 'unknown')}")
    
    if len(institutions) > 15:
        print(f"  ... and {len(institutions) - 15} more")
    
    print("\n" + "="*80)


def determine_institution_type(name: str) -> str:
    name_upper = name.upper()
    if 'MUNICIPALIDAD' in name_upper or 'MUNICIPIO' in name_upper:
        return 'MUNICIPALIDAD'
    elif 'MINISTERIO' in name_upper:
        return 'MINISTERIO'
    elif 'INSTITUTO' in name_upper:
        return 'INSTITUTO'
    elif 'UNIVERSIDAD' in name_upper:
        return 'UNIVERSIDAD'
    elif 'CAJA' in name_upper:
        return 'CAJA'
    elif 'MEP' in name_upper or 'EDUCACION' in name_upper:
        return 'MINISTERIO'
    else:
        return 'OTRO'


def main():
    print("[*] Comprehensive Institution Extraction")
    print(f"    Database: {DB_NAME} @ {DB_HOST}\n")
    
    institutions = search_all_sources()
    
    if institutions:
        classify_and_save(institutions, 'all_dashboard_institutions.csv')
        print_summary(institutions)
        
        print(f"\n[OK] Ready for Phase 1 Extended!")
        print(f"     File: all_dashboard_institutions.csv")
    else:
        print("[WARN] No institutions found in any table")


if __name__ == '__main__':
    main()
