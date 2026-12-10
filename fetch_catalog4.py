"""Download SICOP product catalog with correct API pattern"""
import requests
import zipfile
import io
import os
import csv

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
})

# First get the page to establish session
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

# The catalog endpoint is called directly (not via `call` param)
# with cmd=second_report and cateId parameter
CATALOG_URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_CB_CONTROLLER_CSV.java"

# Our products start with 92 and 90 - try fetching both segments
for cate_id in ["92", "90"]:
    print(f"\n{'='*60}")
    print(f"Fetching catalog for cateId={cate_id}")
    print(f"{'='*60}")
    
    try:
        resp = session.post(CATALOG_URL, data={
            "cmd": "second_report",
            "cateId": cate_id,
        }, timeout=120)
        
        print(f"  Status: {resp.status_code}")
        print(f"  Content-Type: {resp.headers.get('Content-Type', 'N/A')}")
        print(f"  Size: {len(resp.content):,} bytes")
        
        if resp.status_code == 200 and len(resp.content) > 100:
            # Check if it's a ZIP
            try:
                zf = zipfile.ZipFile(io.BytesIO(resp.content))
                for fname in zf.namelist():
                    with zf.open(fname) as f:
                        content = f.read().decode('utf-8', errors='replace')
                        lines = content.split('\n')
                        print(f"  ZIP file: {fname}")
                        print(f"  Lines: {len(lines)}")
                        for i, line in enumerate(lines[:5]):
                            print(f"  L{i}: {line[:400]}")
                
                os.makedirs("data", exist_ok=True)
                with open(f"data/catalogo_{cate_id}.zip", 'wb') as f:
                    f.write(resp.content)
                print(f"  Saved!")
            except zipfile.BadZipFile:
                # Maybe it's CSV directly
                text = resp.text
                lines = text.split('\n')
                print(f"  Not a ZIP, checking if CSV...")
                print(f"  Lines: {len(lines)}")
                for i, line in enumerate(lines[:5]):
                    print(f"  L{i}: {line[:400]}")
        else:
            # Show error content
            print(f"  Response: {resp.text[:500]}")
            
    except Exception as e:
        print(f"  Error: {e}")

# Also try without cmd parameter (direct GET)
print(f"\n{'='*60}")
print("Trying direct GET for catalog...")
for cate_id in ["92"]:
    resp = session.get(CATALOG_URL, params={"cateId": cate_id, "cmd": "second_report"}, timeout=60)
    print(f"  GET status: {resp.status_code}, size={len(resp.content)}")
    if resp.status_code == 200 and len(resp.content) > 0:
        print(f"  Content: {resp.text[:300]}")

# Try the JSON endpoint instead
JSON_URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/CE_DA_CB_CONTROLLER_JSON.java"
print(f"\n{'='*60}")
print("Trying JSON endpoint...")
resp = session.post(JSON_URL, data={"cateId": "92"}, timeout=60)
print(f"  Status: {resp.status_code}, size={len(resp.content)}")
if resp.status_code == 200 and len(resp.content) > 0:
    print(f"  Content: {resp.text[:500]}")

resp = session.get(JSON_URL, params={"cateId": "92"}, timeout=60)
print(f"  GET Status: {resp.status_code}, size={len(resp.content)}")
if resp.status_code == 200 and len(resp.content) > 0:
    print(f"  Content: {resp.text[:500]}")
