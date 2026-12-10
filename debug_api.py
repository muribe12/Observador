"""Debug SICOP API connectivity and session handling."""
import requests
import time

SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
CEDULA = '3014042053'

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Step 1: Establish session
print("1. Establishing SICOP session...")
resp = session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)
print(f"   Status: {resp.status_code}")
print(f"   Cookies: {dict(session.cookies)}")
print(f"   Response length: {len(resp.text)}")
time.sleep(2)

# Step 2: Try a small download - adjudicaciones for last month
url = f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java"
params = {
    'cmd': 'create',
    'bgnYmdAF': '01052026',
    'endYmdAF': '11062026',
    'instCdAF': CEDULA,
}

print(f"\n2. POST to {url}")
print(f"   Params: {params}")
resp = session.post(url, data=params, timeout=600)
print(f"   Status: {resp.status_code}")
print(f"   Headers: {dict(resp.headers)}")
print(f"   Response text (first 500 chars): {repr(resp.text[:500])}")

if resp.text.strip() and resp.text.strip().endswith('.zip'):
    fname = resp.text.strip()
    print(f"\n3. Downloading: {fname}")
    resp2 = session.get(url, params={'cmd': 'download', 'fileZipName': fname}, timeout=600)
    print(f"   Status: {resp2.status_code}")
    print(f"   Content length: {len(resp2.content)}")
    print(f"   Content-Type: {resp2.headers.get('Content-Type')}")
else:
    print("\n   No ZIP filename returned. Trying without institution filter...")
    params2 = {
        'cmd': 'create',
        'bgnYmdAF': '01052026',
        'endYmdAF': '11062026',
        'instCdAF': '',
    }
    resp3 = session.post(url, data=params2, timeout=600)
    print(f"   Status: {resp3.status_code}")
    print(f"   Response: {repr(resp3.text[:500])}")

# Step 3: Try contratos
print("\n4. Trying contratos endpoint...")
url2 = f"{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java"
params3 = {
    'cmd': 'create',
    'bgnYmdC': '01052026',
    'endYmdC': '11062026',
    'instCdC': CEDULA,
}
resp4 = session.post(url2, data=params3, timeout=600)
print(f"   Status: {resp4.status_code}")
print(f"   Response: {repr(resp4.text[:500])}")

# Step 4: Try with broader date range
print("\n5. Trying adjudicaciones with broader range (2026)...")
params5 = {
    'cmd': 'create',
    'bgnYmdAF': '01012026',
    'endYmdAF': '11062026',
    'instCdAF': CEDULA,
}
resp5 = session.post(f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java", data=params5, timeout=600)
print(f"   Status: {resp5.status_code}")
print(f"   Response: {repr(resp5.text[:500])}")
