#!/usr/bin/env python
"""Test MEP cedula format against SICOP API"""
import requests
import time

SICOP_BASE = 'https://www.sicop.go.cr/moduloPcont/servlet/cont/rp'
session = requests.Session()
session.headers.update({
    'User-Agent': 'SICOP-ETL/2.0',
    'Origin': 'https://www.sicop.go.cr',
    'Referer': 'https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp',
})

# Test both cedula formats
for cedula_fmt in ['2100042002', '2-100-042002']:
    print(f'\n--- Testing cedula format: {cedula_fmt} ---')
    params = {
        'cmd': 'create',
        'bgnYmdC': '20260601',
        'endYmdC': '20260624',
        'instCdC': cedula_fmt,
    }
    try:
        resp = session.post(f'{SICOP_BASE}/CE_DA_C_CONTROLLER_CSV.java', data=params, timeout=30)
        resp.raise_for_status()
        result = resp.text.strip()
        print(f'  Status: {resp.status_code}')
        print(f'  Response: {result[:100] if result else "(empty)"}')
    except Exception as e:
        print(f'  Error: {e}')
    time.sleep(2)
