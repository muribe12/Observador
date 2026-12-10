#!/usr/bin/env python
"""Test municipalidad cedulas to verify SICOP API is working"""
import requests
import time

SICOP_BASE = 'https://www.sicop.go.cr/moduloPcont/servlet/cont/rp'
session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Test municipalidades that should have data
test_cedulas = {
    '3014042058': 'Municipalidad San Jose',
    '3014042053': 'Municipalidad Montes de Oca',
    '2100042002': 'MEP',
}

for cedula, nombre in test_cedulas.items():
    print(f'\n--- Testing {nombre} ({cedula}) ---')
    params = {
        'cmd': 'create',
        'bgnYmdC': '20260101',
        'endYmdC': '20260630',
        'instCdC': cedula,
    }
    try:
        resp = session.post(f'{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java', data=params, timeout=30)
        resp.raise_for_status()
        result = resp.text.strip()
        print(f'  Status: {resp.status_code}')
        has_data = bool(result and result.endswith('.zip'))
        print(f'  Has data: {has_data}')
        if result:
            print(f'  Response: {result}')
    except Exception as e:
        print(f'  Error: {type(e).__name__}: {e}')
    time.sleep(2)
