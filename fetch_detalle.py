"""Download detalle_pliego to get DESCRIPCIÓN using the pipeline's exact API pattern"""
import requests
import zipfile
import io
import pandas as pd

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0 (Municipalidad San Jose Pipeline)',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-CR,es;q=0.9,en;q=0.8',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Establish session
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

# Try detalle_pliego with pipeline's exact URL pattern (POST directly to controller URL)
URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_DC_CONTROLLER_CSV.java"

# Just 1 month, for our institution
params = {
    'cmd': 'create',
    'bgnYmdDC': '01012025',
    'endYmdDC': '31012025',
    'instNmDC': '',
    'instCdDC': '3014042058',
    'instCartelNoDC': '',
    'proceTypeDC': '',
}

print(f"POST to {URL}")
print(f"Params: {params}")
resp = session.post(URL, data=params, timeout=300)
text = resp.text.strip()
print(f"Status: {resp.status_code}, Response: {text[:300]}")

if text.endswith('.zip'):
    BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
    resp2 = session.get(BASE, params={'cmd': 'download', 'fileZipName': text}, timeout=300)
    print(f"Download: {resp2.status_code}, Size: {len(resp2.content):,} bytes")
    
    if resp2.status_code == 200 and len(resp2.content) > 100:
        zf = zipfile.ZipFile(io.BytesIO(resp2.content))
        for fname in zf.namelist():
            with zf.open(fname) as f:
                content = f.read().decode('utf-8', errors='replace')
                lines = content.split('\n')
                print(f"\nFile: {fname}, Lines: {len(lines)}")
                for i, line in enumerate(lines[:4]):
                    print(f"  L{i}: {line[:400]}")
        
        with open("data/detalle_pliego_sample.zip", 'wb') as f:
            f.write(resp2.content)
        print("\nSaved!")
elif resp.status_code == 200 and len(text) > 0:
    print(f"Non-zip response: {text[:500]}")
else:
    # Also try without institution filter
    print("\nTrying without institution filter...")
    params2 = {**params, 'instCdDC': ''}
    resp3 = session.post(URL, data=params2, timeout=300)
    text3 = resp3.text.strip()
    print(f"Status: {resp3.status_code}, Response: {text3[:300]}")
    
    if text3.endswith('.zip'):
        resp4 = session.get(BASE, params={'cmd': 'download', 'fileZipName': text3}, timeout=300)
        print(f"Download: {resp4.status_code}, Size: {len(resp4.content):,} bytes")
        if resp4.status_code == 200 and len(resp4.content) > 100:
            zf = zipfile.ZipFile(io.BytesIO(resp4.content))
            for fname in zf.namelist():
                with zf.open(fname) as f:
                    content = f.read().decode('utf-8', errors='replace')
                    lines = content.split('\n')
                    print(f"\nFile: {fname}, Lines: {len(lines)}")
                    for i, line in enumerate(lines[:4]):
                        print(f"  L{i}: {line[:400]}")
