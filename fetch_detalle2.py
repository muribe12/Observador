"""Download detalle_pliego - fix download URL"""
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

URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_DC_CONTROLLER_CSV.java"

# Step 1: Create
resp = session.post(URL, data={
    'cmd': 'create',
    'bgnYmdDC': '01012025', 'endYmdDC': '31012025',
    'instNmDC': '', 'instCdDC': '3014042058',
    'instCartelNoDC': '', 'proceTypeDC': '',
}, timeout=300)
zip_name = resp.text.strip()
print(f"Step 1: {zip_name}")

# Step 2: Download from SAME controller URL (not BASE)
resp2 = session.get(URL, params={'cmd': 'download', 'fileZipName': zip_name}, timeout=300)
print(f"Step 2: status={resp2.status_code}, size={len(resp2.content):,} bytes")

if resp2.status_code == 200 and len(resp2.content) > 100:
    zf = zipfile.ZipFile(io.BytesIO(resp2.content))
    for fname in zf.namelist():
        with zf.open(fname) as f:
            content = f.read().decode('utf-8', errors='replace')
            lines = content.split('\n')
            print(f"\nFile: {fname}, Lines: {len(lines)}")
            for i, line in enumerate(lines[:5]):
                print(f"  L{i}: {line[:500]}")
    
    with open("data/detalle_pliego_jan2025.zip", 'wb') as f:
        f.write(resp2.content)
    print("\nSaved!")
else:
    # Try alternate download paths
    for base in [
        "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp",
        "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_DC_CONTROLLER_CSV.java",
    ]:
        resp3 = session.post(base, data={'cmd': 'download', 'fileZipName': zip_name}, timeout=120)
        print(f"POST download from {base}: status={resp3.status_code}, size={len(resp3.content)}")
        if resp3.status_code == 200 and len(resp3.content) > 100:
            print(f"Content type: {resp3.headers.get('Content-Type')}")
            try:
                zf = zipfile.ZipFile(io.BytesIO(resp3.content))
                for fname in zf.namelist():
                    with zf.open(fname) as f:
                        lines = f.read().decode('utf-8', errors='replace').split('\n')
                        print(f"File: {fname}, Lines: {len(lines)}")
                        for j, line in enumerate(lines[:4]):
                            print(f"  L{j}: {line[:400]}")
                with open("data/detalle_pliego_jan2025.zip", 'wb') as f:
                    f.write(resp3.content)
                print("Saved!")
                break
            except:
                print(f"Not a ZIP: {resp3.text[:200]}")
