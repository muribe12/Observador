"""
Search for Municipalidad de Desamparados in SICOP database.
"""

import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv('POSTGRES_HOST', 'localhost')
DB_NAME = os.getenv('POSTGRES_DB', 'sicop_open_data')
DB_USER = os.getenv('POSTGRES_USER', 'postgres')
DB_PASSWORD = os.getenv('POSTGRES_PASSWORD', '')
DB_PORT = int(os.getenv('POSTGRES_PORT', 5432))

try:
    conn = psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        port=DB_PORT
    )
    
    cursor = conn.cursor()
    
    # Search for Desamparados
    cursor.execute("""
        SELECT DISTINCT
            cedula_institucion,
            nombre_institucion,
            sigla
        FROM instituciones_compradoras
        WHERE nombre_institucion ILIKE '%desamparado%'
        OR nombre_institucion ILIKE '%desamparo%'
        ORDER BY nombre_institucion
    """)
    
    results = cursor.fetchall()
    
    print("Search results for Desamparados:")
    print("-" * 80)
    
    if results:
        for cedula, name, sigla in results:
            print(f"Cedula: {cedula}")
            print(f"Name: {name}")
            print(f"Sigla: {sigla}")
            print()
    else:
        print("No results found for 'Desamparados'")
        
        # Try searching all municipalities
        print("\n" + "="*80)
        print("Searching all municipalities...")
        print("="*80 + "\n")
        
        cursor.execute("""
            SELECT DISTINCT
                cedula_institucion,
                nombre_institucion,
                sigla
            FROM instituciones_compradoras
            WHERE nombre_institucion ILIKE '%municipalidad%'
            ORDER BY nombre_institucion
        """)
        
        results = cursor.fetchall()
        print(f"Found {len(results)} municipalities\n")
        
        for cedula, name, sigla in sorted(results):
            print(f"{cedula:15} | {name:40} | {sigla}")
    
    cursor.close()
    conn.close()
    
except Exception as e:
    print(f"Error: {e}")
