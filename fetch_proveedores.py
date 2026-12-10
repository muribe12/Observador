"""Download proveedores catalog from SICOP"""
import requests
import zipfile
import io

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_P_CONTROLLER_CSV.java"

# Try with cmd=create (no date params needed for catalog-style endpoints)
print("Trying proveedores download...")
resp = session.post(URL, data={'cmd': 'create'}, timeout=300)
text = resp.text.strip()
print(f"Status: {resp.status_code}, Response: {text[:300]}")

if text.endswith('.zip'):
    resp2 = session.get(URL, params={'cmd': 'download', 'fileZipName': text}, timeout=300)
    print(f"Download: {resp2.status_code}, Size: {len(resp2.content):,} bytes")
    if resp2.status_code == 200 and len(resp2.content) > 100:
        zf = zipfile.ZipFile(io.BytesIO(resp2.content))
        for fname in zf.namelist():
            with zf.open(fname) as f:
                lines = f.read().decode('utf-8', errors='replace').split('\n')
                print(f"\nFile: {fname}, Lines: {len(lines)}")
                for i in range(min(5, len(lines))):
                    print(f"  L{i}: {lines[i][:400]}")
        with open("data/proveedores.zip", 'wb') as f:
            f.write(resp2.content)
        print("\nSaved!")

# Also try instituciones
URL2 = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_IC_CONTROLLER_CSV.java"
print("\n\nTrying instituciones download...")
resp = session.post(URL2, data={'cmd': 'create'}, timeout=300)
text = resp.text.strip()
print(f"Status: {resp.status_code}, Response: {text[:300]}")

if text.endswith('.zip'):
    resp2 = session.get(URL2, params={'cmd': 'download', 'fileZipName': text}, timeout=300)
    print(f"Download: {resp2.status_code}, Size: {len(resp2.content):,} bytes")
    if resp2.status_code == 200 and len(resp2.content) > 100:
        zf = zipfile.ZipFile(io.BytesIO(resp2.content))
        for fname in zf.namelist():
            with zf.open(fname) as f:
                lines = f.read().decode('utf-8', errors='replace').split('\n')
                print(f"\nFile: {fname}, Lines: {len(lines)}")
                for i in range(min(5, len(lines))):
                    print(f"  L{i}: {lines[i][:400]}")
        with open("data/instituciones.zip", 'wb') as f:
            f.write(resp2.content)
        print("\nSaved!")
