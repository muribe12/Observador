"""Download the SICOP product catalog using the correct endpoint"""
import requests
import zipfile
import io
import os

BASE_URL = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
})

endpoints = {
    "catalogo": "CE_DA_CB_CONTROLLER_CSV.java",
    "instituciones": "CE_DA_IC_CONTROLLER_CSV.java",
    "proveedores": "CE_DA_P_CONTROLLER_CSV.java",
}

for name, controller in endpoints.items():
    print(f"\n{'='*60}")
    print(f"Downloading: {name} ({controller})")
    print(f"{'='*60}")
    
    # Try two-step process
    try:
        # Step 1: POST to create
        resp = session.post(BASE_URL, data={
            "cmd": "create",
            "call": controller,
        }, timeout=120)
        print(f"  Step 1 status: {resp.status_code}")
        text = resp.text.strip()
        print(f"  Response: {text[:300]}")
        
        if resp.status_code == 200 and text.endswith(".zip"):
            # Step 2: GET to download
            resp2 = session.get(BASE_URL, params={
                "cmd": "download",
                "fileZipName": text,
            }, timeout=180)
            
            if resp2.status_code == 200 and len(resp2.content) > 100:
                print(f"  Downloaded: {len(resp2.content):,} bytes")
                
                zf = zipfile.ZipFile(io.BytesIO(resp2.content))
                for fname in zf.namelist():
                    with zf.open(fname) as f:
                        content = f.read().decode('utf-8', errors='replace')
                        lines = content.split('\n')
                        print(f"  File: {fname}")
                        print(f"  Total lines: {len(lines)}")
                        print(f"  Title: {lines[0][:200]}")
                        print(f"  Headers: {lines[1][:400]}")
                        if len(lines) > 2:
                            print(f"  Row 1: {lines[2][:400]}")
                        if len(lines) > 3:
                            print(f"  Row 2: {lines[3][:400]}")
                
                os.makedirs("data", exist_ok=True)
                save_path = f"data/{name}.zip"
                with open(save_path, 'wb') as f:
                    f.write(resp2.content)
                print(f"  Saved: {save_path}")
            else:
                print(f"  Download failed: HTTP {resp2.status_code}, size={len(resp2.content)}")
        else:
            # Try direct GET
            print("  Trying direct GET...")
            url = f"{BASE_URL}/{controller}"
            resp3 = session.get(url, timeout=120)
            print(f"  Direct GET status: {resp3.status_code}, size={len(resp3.content)}")
            if resp3.status_code == 200:
                print(f"  Content: {resp3.text[:300]}")
    except Exception as e:
        print(f"  Error: {e}")
