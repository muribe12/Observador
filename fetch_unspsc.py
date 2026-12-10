"""Try to download UNSPSC catalog from UNGM and lookup Costa Rica SICOP product descriptions"""
import requests
import json

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})

# Try UNGM Excel download
print("Trying UNGM Excel download...")
resp = session.get("https://www.ungm.org/Public/UNSPSC/Excel", timeout=60, allow_redirects=True)
print(f"  Status: {resp.status_code}, Size: {len(resp.content):,} bytes")
print(f"  Content-Type: {resp.headers.get('Content-Type', 'N/A')}")
if len(resp.content) > 1000:
    with open("data/unspsc_catalog.xlsx", 'wb') as f:
        f.write(resp.content)
    print("  Saved to data/unspsc_catalog.xlsx")
elif resp.status_code == 200:
    print(f"  Content: {resp.text[:300]}")

# Try UNGM API for UNSPSC search 
print("\nTrying UNGM UNSPSC search API...")
for code in ["92", "9231", "92313181"]:
    try:
        resp = session.get(f"https://www.ungm.org/Public/UNSPSC/Search?keyword={code}", timeout=30)
        print(f"  Search '{code}': Status={resp.status_code}, Size={len(resp.content)}")
        if resp.status_code == 200 and len(resp.content) > 100:
            # Try to parse JSON
            try:
                data = resp.json()
                print(f"  JSON: {json.dumps(data, indent=2)[:500]}")
            except:
                pass
    except Exception as e:
        print(f"  Error: {e}")

# Try SICOP's own catalogo search
print("\nTrying SICOP catalogo search...")
sicop_session = requests.Session()
sicop_session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp",
})
# Get page first
sicop_session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)

# Try the Excel controller (CE_DA_CB_CONTROLLER.java - without CSV)
for controller in ["CE_DA_CB_CONTROLLER.java"]:
    url = f"https://www.sicop.go.cr/moduloPcont/servlet/cont/rp/{controller}"
    for cate_id in ["92", "9231", "92313181"]:
        print(f"\n  POST to {controller} cateId={cate_id}")
        resp = sicop_session.post(url, data={"cmd": "second_report", "cateId": cate_id}, timeout=60)
        print(f"    Status: {resp.status_code}, Size: {len(resp.content)}")
        ct = resp.headers.get('Content-Type', '')
        print(f"    Content-Type: {ct}")
        if len(resp.content) > 100 and 'html' not in ct.lower():
            with open(f"data/cb_{cate_id}.dat", 'wb') as f:
                f.write(resp.content)
            print(f"    Saved!")
        elif len(resp.content) > 0:
            print(f"    Content: {resp.text[:200]}")
