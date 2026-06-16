"""Diagnostic: check if Vite + FastAPI are reachable and what the root page returns."""
import sys
import urllib.request
import urllib.error

def probe(name, url, label_extra=""):
    try:
        r = urllib.request.urlopen(url, timeout=3)
        body = r.read()
        print(f"  [OK]   {name:20s} {url:55s} HTTP {r.status}  {len(body):>7}B  {label_extra}")
        return True
    except urllib.error.HTTPError as e:
        print(f"  [HTTP] {name:20s} {url:55s} HTTP {e.code}  {e.reason}")
        return False
    except Exception as e:
        print(f"  [ERR]  {name:20s} {url:55s} {type(e).__name__}: {e}")
        return False

print("=== Probe Vite (port 3000) ===")
probe("vite_root",      "http://127.0.0.1:3000/")
probe("vite_react",     "http://127.0.0.1:3000/react/")
probe("vite_main_tsx",  "http://127.0.0.1:3000/src/main.tsx")
probe("vite_openapi",   "http://127.0.0.1:3000/openapi.json")

print("\n=== Probe FastAPI (port 5023) ===")
probe("fastapi_health", "http://127.0.0.1:5023/api/v1/meta/health")
probe("fastapi_docs",   "http://127.0.0.1:5023/docs")
probe("fastapi_openapi","http://127.0.0.1:5023/openapi.json")
probe("fastapi_react",  "http://127.0.0.1:5023/react/")
probe("fastapi_static", "http://127.0.0.1:5023/react/index.html")
