#!/usr/bin/env python
"""Debug SICOP API responses in detail"""
import requests
import time

SICOP_BASE = 'https://www.sicop.go.cr/moduloPcont/servlet/cont/rp'
session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Test one institution
cedula = '3014042058'
print(f'Testing cedula: {cedula}')
params = {
    'cmd': 'create',
    'bgnYmdC': '20260101',
    'endYmdC': '20260630',
    'instCdC': cedula,
}

try:
    print(f'Posting to: {SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java')
    print(f'Params: {params}')
    resp = session.post(f'{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java', data=params, timeout=30)
    print(f'\nStatus Code: {resp.status_code}')
    print(f'Content-Type: {resp.headers.get("Content-Type", "N/A")}')
    print(f'Content Length: {len(resp.text)}')
    print(f'Response Text (first 500 chars): {repr(resp.text[:500])}')
    
    # Check if HTML (error page)
    if '<html' in resp.text.lower() or '<body' in resp.text.lower():
        print('\n*** Response appears to be HTML (error page) ***')
except Exception as e:
    print(f'Error: {type(e).__name__}: {e}')
