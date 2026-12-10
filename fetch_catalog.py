"""Download the SICOP product catalog (Catálogo de bienes y servicios)"""
import requests
import zipfile
import io
import csv
import psycopg2
import os

BASE_URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

# Try to download the catalog - based on SICOP's pattern, the controller might be:
# CE_DA_CBS_CONTROLLER_CSV.java (Catalogo Bienes Servicios)
# or similar patterns

# Let's try the two-step download process
session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
})

# Try possible controller names for the catalog
catalogs = [
    "CE_DA_CBS_CONTROLLER_CSV.java",  # Catalogo Bienes Servicios
    "CE_DA_CAT_CONTROLLER_CSV.java",  # Catalogo
    "CE_DA_PROD_CONTROLLER_CSV.java",  # Productos
    "CE_DA_BS_CONTROLLER_CSV.java",  # Bienes Servicios
    "CE_DA_CB_CONTROLLER_CSV.java",  # Catalogo Bienes
]

# Also try the "Instituciones compradoras" and "Proveedores" endpoints
other_endpoints = [
    "CE_DA_IC_CONTROLLER_CSV.java",  # Instituciones Compradoras
    "CE_DA_P_CONTROLLER_CSV.java",   # Proveedores
    "CE_DA_PROV_CONTROLLER_CSV.java", # Proveedores
]

for controller in catalogs + other_endpoints:
    print(f"Trying: {controller}")
    try:
        # Step 1: Create
        resp = session.post(BASE_URL, data={
            "cmd": "create",
            "call": controller,
        }, timeout=60)
        
        if resp.status_code == 200:
            text = resp.text.strip()
            print(f"  Response: {text[:200]}")
            
            if text.endswith(".zip"):
                # Step 2: Download
                print(f"  Got ZIP name: {text}")
                resp2 = session.get(BASE_URL, params={
                    "cmd": "download",
                    "fileZipName": text,
                }, timeout=120)
                
                if resp2.status_code == 200 and len(resp2.content) > 100:
                    print(f"  Downloaded: {len(resp2.content)} bytes")
                    
                    # Extract and peek at the CSV
                    zf = zipfile.ZipFile(io.BytesIO(resp2.content))
                    for name in zf.namelist():
                        print(f"  File in ZIP: {name}")
                        with zf.open(name) as f:
                            lines = f.read().decode('utf-8', errors='replace').split('\n')
                            print(f"  Title row: {lines[0][:200]}")
                            print(f"  Headers: {lines[1][:300]}")
                            print(f"  Row 1: {lines[2][:300]}")
                            print(f"  Total lines: {len(lines)}")
                    
                    # Save the ZIP
                    save_path = f"data/catalog_{controller.replace('.java','')}.zip"
                    os.makedirs("data", exist_ok=True)
                    with open(save_path, 'wb') as f:
                        f.write(resp2.content)
                    print(f"  Saved to: {save_path}")
                    break
                else:
                    print(f"  Download failed: {resp2.status_code}")
            else:
                print(f"  Not a ZIP response")
        else:
            print(f"  HTTP {resp.status_code}")
    except Exception as e:
        print(f"  Error: {e}")
