"""Debug SICOP API with full parameter sets from pipeline.py."""
import requests
import time

SICOP_BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
CEDULA = '3014042053'

session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0 (Municipalidad San Jose Pipeline)',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-CR,es;q=0.9,en;q=0.8',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Try multiple session establishment approaches
print("1. Try main SICOP page...")
try:
    r = session.get("https://www.sicop.go.cr", timeout=30)
    print(f"   Status: {r.status_code}, Length: {len(r.text)}")
except Exception as e:
    print(f"   Error: {e}")
time.sleep(2)

print("2. Try portal page...")
try:
    r = session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)
    print(f"   Status: {r.status_code}, Length: {len(r.text)}")
except Exception as e:
    print(f"   Error: {e}")
time.sleep(2)

print(f"   Session cookies: {dict(session.cookies)}")

# Try adjudicaciones with full parameters (like pipeline.py)
print("\n3. Adjudicaciones with FULL params (pipeline.py style)...")
url = f"{SICOP_BASE}/CE_DA_AF_CONTROLLER_CSV.java"
params = {
    'cmd': 'create',
    'bgnYmdAF': '01012026',
    'endYmdAF': '11062026',
    'instNmAF': '',
    'instCdAF': CEDULA,
    'supplierCdAF': '',
    'instCartelNoAF': '',
    'proceTypeAF': '',
}
resp = session.post(url, data=params, timeout=600)
print(f"   Status: {resp.status_code}")
print(f"   Content-Length: {resp.headers.get('content-length')}")
print(f"   Response: {repr(resp.text[:500])}")

# Try with date format without slashes (DDMMYYYY)
time.sleep(3)
print("\n4. Contratos with full params...")
url2 = f"{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java"
params2 = {
    'cmd': 'create',
    'bgnYmdC': '01012026',
    'endYmdC': '11062026',
    'instNmC': '',
    'instCdC': CEDULA,
    'supplierC': '',
    'instCartelNoC': '',
    'proceTypeC': '',
}
resp2 = session.post(url2, data=params2, timeout=600)
print(f"   Status: {resp2.status_code}")
print(f"   Response: {repr(resp2.text[:500])}")

# Try solicitudes (a different endpoint)
time.sleep(3)
print("\n5. Solicitudes...")
url3 = f"{SICOP_BASE}/CE_DA_SC_LINES_CONTROLLER.java"
params3 = {
    'cmd': 'create',
    'bgnYmd': '01012026',
    'endYmd': '11062026',
    'instNmSC': '',
    'instCdSC': CEDULA,
    'proceTypeSC': '',
}
resp3 = session.post(url3, data=params3, timeout=600)
print(f"   Status: {resp3.status_code}")
print(f"   Response: {repr(resp3.text[:500])}")

# Try detalle pliego
time.sleep(3)
print("\n6. Detalle Pliego...")
url4 = f"{SICOP_BASE}/CE_DA_DC_CONTROLLER_CSV.java"
params4 = {
    'cmd': 'create',
    'bgnYmdDC': '01012026',
    'endYmdDC': '11062026',
    'instNmDC': '',
    'instCdDC': CEDULA,
    'instCartelNoDC': '',
    'proceTypeDC': '',
}
resp4 = session.post(url4, data=params4, timeout=600)
print(f"   Status: {resp4.status_code}")
print(f"   Response: {repr(resp4.text[:500])}")
