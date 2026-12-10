#!/usr/bin/env python
"""Establish SICOP session before requesting data"""
import requests
import time

SICOP_BASE = 'https://www.sicop.go.cr/moduloPcont/servlet/cont/rp'
session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0 (Mozilla/5.0)',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-CR,es;q=0.9',
})

print('Step 1: Visit SICOP main page to establish session...')
try:
    resp = session.get('https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp', timeout=30)
    print(f'  Status: {resp.status_code}')
    print(f'  Cookies: {len(session.cookies)} cookie(s)')
except Exception as e:
    print(f'  Error: {e}')

time.sleep(2)

print('\nStep 2: Request contratos for 3014042058...')
cedula = '3014042058'
params = {
    'cmd': 'create',
    'bgnYmdC': '20260101',
    'endYmdC': '20260630',
    'instCdC': cedula,
}

try:
    resp = session.post(f'{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java', data=params, timeout=30)
    print(f'  Status: {resp.status_code}')
    print(f'  Content-Length: {len(resp.text)}')
    if resp.text.strip():
        print(f'  Response: {resp.text[:200]}')
        # If we got a filename, try to download it
        if resp.text.strip().endswith('.zip'):
            print(f'\nStep 3: Download file {resp.text.strip()}...')
            dl_resp = session.get(f'{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java?cmd=download&fileZipName={resp.text.strip()}', timeout=30)
            print(f'  Status: {dl_resp.status_code}')
            print(f'  Content-Length: {len(dl_resp.content)}')
    else:
        print('  (no data returned)')
except Exception as e:
    print(f'  Error: {e}')
