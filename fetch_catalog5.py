"""Try all possible API patterns for SICOP catalog, then try detalle_pliego as fallback"""
import requests
import zipfile
import io

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
})
session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"

# Try catalog with all parameter combinations
attempts = [
    {"cmd": "second_report", "call": "CE_DA_CB_CONTROLLER_CSV.java", "cateId": "92"},
    {"cmd": "create", "call": "CE_DA_CB_CONTROLLER_CSV.java", "cateId": "92"},
    {"cmd": "second_report", "cateId": "92"},
    {"cmd": "create", "cateId": "92"},
    {"cmd": "second_report", "call": "CE_DA_CB_CONTROLLER.java", "cateId": "92"},
    {"cmd": "create", "call": "CE_DA_CB_CONTROLLER.java", "cateId": "92"},
]

for i, params in enumerate(attempts):
    resp = session.post(BASE, data=params, timeout=30)
    result = resp.text.strip()[:200] if resp.text else "(empty)"
    print(f"Attempt {i+1} {params}: status={resp.status_code}, size={len(resp.content)}, response={result}")

# Try detalle_pliego for just 1 month to get product descriptions
print(f"\n{'='*60}")
print("Trying detalle_pliego for 1 month (may have product descriptions)...")
resp = session.post(BASE, data={
    "cmd": "create",
    "call": "CE_DA_DC_CONTROLLER_CSV.java",
    "instCdDC": "3014042058",
    "startDt": "01/01/2025",
    "endDt": "01/02/2025",
}, timeout=300)
text = resp.text.strip()
print(f"  Status: {resp.status_code}, Response: {text[:300]}")

if text.endswith(".zip"):
    resp2 = session.get(BASE, params={"cmd": "download", "fileZipName": text}, timeout=300)
    if resp2.status_code == 200 and len(resp2.content) > 100:
        zf = zipfile.ZipFile(io.BytesIO(resp2.content))
        for fname in zf.namelist():
            with zf.open(fname) as f:
                content = f.read().decode('utf-8', errors='replace')
                lines = content.split('\n')
                print(f"  File: {fname}, lines: {len(lines)}")
                for j, line in enumerate(lines[:4]):
                    print(f"  L{j}: {line[:400]}")
        with open("data/detalle_pliego_sample.zip", 'wb') as f:
            f.write(resp2.content)
        print("  Saved!")
