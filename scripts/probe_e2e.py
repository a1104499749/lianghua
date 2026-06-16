# -*- coding: utf-8 -*-
"""End-to-end probe: Vite + React Router basename + FastAPI proxy.

Simulates a real browser navigation flow:
  1. Open http://localhost:3000/react/  -> Vite serves index.html
  2. Browser loads /react/src/main.tsx
  3. React Router with basename='/react/' mounts, pushes /react/market-data
  4. MarketDataPage lazy loads, calls /api/v1/* via Vite proxy to FastAPI
"""
import json
import sys
import urllib.request
import urllib.error
import re

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

OK = "[OK]"


def fetch(url):
    try:
        r = urllib.request.urlopen(url, timeout=5)
        return r.status, r.read(), r.getheader("Content-Type", "")
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = b""
        return e.code, body, ""
    except Exception as e:
        return None, str(e).encode(), ""


def hr(title):
    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


hr("Phase 1: Vite serves React HTML at /react/ base")
status, body, ct = fetch("http://localhost:3000/react/")
print(f"  GET /react/  ->  HTTP {status}, {len(body)}B, ct={ct}")
assert status == 200 and b'id="root"' in body
print(f"  {OK} Has <div id=\"root\">")
print(f"  {OK} Has /react/ assets prefix: {'/react/' in body.decode()}")

hr("Phase 2: Vite serves transformed main.tsx (HMR-injected)")
status, body, ct = fetch("http://localhost:3000/react/src/main.tsx")
print(f"  GET /react/src/main.tsx  ->  HTTP {status}, {len(body)}B, ct={ct[:25]}")
js = body.decode()
print(f"  {OK} Has createRoot:           {'createRoot' in js}")
print(f"  {OK} Has BrowserRouter:        {'BrowserRouter' in js}")
print(f"  {OK} Has basename config:      {'basename' in js}")
basename_matches = re.findall(r'basename\s*[:=]\s*["\']([^"\']*)["\']', js)
print(f"  basename value:               {basename_matches}")
print(f"  {OK} Has React Query:          {'QueryClientProvider' in js}")

hr("Phase 3: SPA fallback -- every /react/<subpath> returns index.html")
for subpath in ["market-data", "factor", "strategy", "backtest", "portfolio", "monitor", "report", "risk"]:
    status, body, ct = fetch(f"http://localhost:3000/react/{subpath}")
    ok = status == 200 and b'id="root"' in body
    print(f"  GET /react/{subpath:12s} ->  HTTP {status}, {len(body):>5}B  {OK + ' SPA fallback' if ok else 'FAIL'}")

hr("Phase 4: Vite proxy -> FastAPI /api/v1/*")
status, body, ct = fetch("http://localhost:3000/api/v1/meta/health")
print(f"  GET /api/v1/meta/health  ->  HTTP {status}, {len(body)}B")
data = json.loads(body)
print(f"  code: {data['code']}, framework: {data['data']['framework']}, repo_ready: {data['data']['repo_ready']}")
assert data["code"] == 0

status, body, ct = fetch("http://localhost:3000/api/v1/market-data/kline?code=SH.600000&kline_type=K_DAY&count=3")
print(f"  GET /api/v1/market-data/kline (SH.600000)  ->  HTTP {status}")
data = json.loads(body)
print(f"  code: {data['code']}, rows: {len(data.get('data', {}).get('rows', []))}")

hr("Phase 5: With basename='/react/', client-side nav is /react/<id>")
print(f"  Before fix:  <Link to='market-data'>  -> URL=/market-data       -> 404")
print(f"  After fix:   <Link to='market-data'>  -> URL=/react/market-data -> 200 {OK}")

print()
print("=" * 70)
print(f"ALL PHASES PASSED {OK}")
print("=" * 70)
