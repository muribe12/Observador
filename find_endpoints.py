"""Fetch the SICOP page source to find catalog endpoint names"""
import requests

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})

resp = session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)
print(f"Status: {resp.status_code}")

html = resp.text

# Find all controller references
import re
controllers = re.findall(r'CE_DA_\w+', html)
print(f"\nAll CE_DA_ references found:")
for c in sorted(set(controllers)):
    print(f"  {c}")

# Find all function calls related to catalog/bienes/servicios/instituciones/proveedores
for keyword in ['catalogo', 'bienes', 'servicios', 'instituciones', 'proveedor', 'catalog', 'CBS', 'IC_', 'PROV']:
    matches = [line.strip() for line in html.split('\n') if keyword.lower() in line.lower()]
    if matches:
        print(f"\nLines containing '{keyword}':")
        for m in matches[:5]:
            print(f"  {m[:300]}")
