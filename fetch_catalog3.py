"""Check SICOP page JS to understand how catalog download works"""
import requests
import re

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
})

# Get the page first to establish cookies
resp = session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)
print(f"Page status: {resp.status_code}")
print(f"Cookies: {dict(session.cookies)}")

# Find the JavaScript section related to catalog/bienes
html = resp.text

# Find all JS function definitions and calls near "catálogo" or "CB"
lines = html.split('\n')
for i, line in enumerate(lines):
    if any(k in line.lower() for k in ['cb_controller', 'catálogo', 'catalogo', 'bienes y servicio']):
        # Print surrounding context
        start = max(0, i-3)
        end = min(len(lines), i+10)
        for j in range(start, end):
            marker = ">>>" if j == i else "   "
            print(f"{marker} L{j}: {lines[j].rstrip()}")
        print("---")

# Also check if CB uses a different call pattern
for i, line in enumerate(lines):
    if 'CE_DA_CB' in line:
        start = max(0, i-5)
        end = min(len(lines), i+5)
        for j in range(start, end):
            marker = ">>>" if j == i else "   "
            print(f"{marker} L{j}: {lines[j].rstrip()}")
        print("---")

# Now try with session cookies
BASE = "https://www.sicop.go.cr/moduloPcont/servlet/cont/rp"
for controller in ["CE_DA_CB_CONTROLLER_CSV.java", "CE_DA_IC_CONTROLLER_CSV.java"]:
    print(f"\nTrying {controller} with session...")
    resp = session.post(BASE, data={"cmd": "create", "call": controller}, timeout=60)
    print(f"  Status: {resp.status_code}, Response: {resp.text[:200]}")
