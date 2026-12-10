import requests

s = requests.Session()
base = "https://www.datos.go.cr/api/3/action"
r = s.get(f"{base}/package_search", params={"q": "sicop", "rows": 30}, timeout=30)
j = r.json()
result = j.get("result", {})
print("count:", result.get("count"))
for d in result.get("results", []):
    org = d.get("organization", {}) or {}
    title = (d.get("title", "?") or "?")
    print(f"* {title}  | org={org.get('title','?')}")
    for rs in d.get("resources", []):
        fmt = rs.get("format", "?") or "?"
        name = (rs.get("name", "?") or "?")
        url = rs.get("url", "") or ""
        print(f"    [{fmt:6s}] {name[:45]:45s} {url}")
