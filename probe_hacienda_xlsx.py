import io
import requests
import pandas as pd

CEDULA = "3014042051"
url = "https://datos.go.cr/dataset/59be358e-c837-47b8-afd3-64294c63d086/resource/b4b5c794-33fe-44f1-8afb-19f0093f0b57/download/2-detalle-pliego-de-condiciones-glinny-mondragon.xlsx"

# Check size first
h = requests.head(url, timeout=30, allow_redirects=True)
print("HEAD status:", h.status_code, "size:", h.headers.get("Content-Length"), "type:", h.headers.get("Content-Type"))

print("Downloading...")
r = requests.get(url, timeout=300)
print("GET status:", r.status_code, "bytes:", len(r.content))

df = pd.read_excel(io.BytesIO(r.content), dtype=str)
print("rows:", len(df), "cols:", len(df.columns))
print("columns:", list(df.columns)[:25])

# Find any column that may contain institution cedula
mask_cols = [c for c in df.columns if any(k in str(c).lower() for k in ["ced", "insti", "nit", "identif"])]
print("candidate id columns:", mask_cols)

hit = False
for c in df.columns:
    try:
        col = df[c].astype(str).str.replace("-", "", regex=False).str.strip()
        n = (col == CEDULA).sum()
        if n > 0:
            print(f"  MATCH in column '{c}': {n} rows for {CEDULA}")
            hit = True
    except Exception:
        pass
if not hit:
    print("No exact cedula match; sample of institution-like values:")
    for c in mask_cols[:3]:
        print(f"  {c}: {df[c].dropna().unique()[:5]}")
