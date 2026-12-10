"""Check SICOP portal 500 error response content."""
import requests

session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
})

# Get main page first
r1 = session.get("https://www.sicop.go.cr", timeout=30)
print(f"Main page: {r1.status_code}")

# Get the portal page
r2 = session.get("https://www.sicop.go.cr/moduloPcont/pcont/rp/CE_MOD_DATOSABIERTOSVIEW.jsp", timeout=30)
print(f"Portal page: {r2.status_code}")
print(f"Response:\n{r2.text}")
