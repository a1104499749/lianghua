"""Full frontend smoke test: Vite serves HTML, Vite proxies /api to FastAPI."""
import json
import urllib.request
import urllib.error

def fetch(url, label):
    try:
        r = urllib.request.urlopen(url, timeout=10)
        body = r.read()
        return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        return None, str(e).encode()

# 1. Vite serves the React HTML
status, body = fetch("http://localhost:3000/react/", "Vite HTML")
print(f"=== 1. Vite serves React HTML ===")
print(f"  status: {status}")
if body:
    text = body.decode()
    print(f"  has #root:           {'id=\"root\"' in text}")
    print(f"  has /react/ base:    {'/react/' in text}")
    print(f"  has /react/@vite:    {'/react/@vite/client' in text or '/@vite/client' in text}")
    print(f"  has /react/src/main: {'/react/src/main.tsx' in text or '/src/main.tsx' in text}")
    print(f"  first 250 chars:")
    print(f"    {text[:250]!r}")

# 2. Vite serves main.tsx (Vite transforms TSX on the fly)
status, body = fetch("http://localhost:3000/src/main.tsx", "Vite main.tsx")
print(f"\n=== 2. Vite serves /src/main.tsx (TS transform) ===")
print(f"  status: {status}")
if body:
    text = body.decode()
    print(f"  has React imports:   {'createRoot' in text or 'react-dom' in text}")
    print(f"  has BrowserRouter:   {'BrowserRouter' in text or 'Router' in text}")
    print(f"  has AppLayout:       {'AppLayout' in text}")
    print(f"  first 200 chars:")
    print(f"    {text[:200]!r}")

# 3. Vite proxies /api/v1 to FastAPI
status, body = fetch("http://localhost:3000/api/v1/meta/health", "Vite -> FastAPI proxy")
print(f"\n=== 3. Vite /api proxy to FastAPI ===")
print(f"  status: {status}")
if body:
    try:
        data = json.loads(body)
        print(f"  code: {data.get('code')}")
        print(f"  data.framework: {data.get('data', {}).get('framework')}")
        print(f"  data.repo_ready: {data.get('data', {}).get('repo_ready')}")
    except Exception as e:
        print(f"  raw: {body[:200]!r}")

# 4. Vite proxies /api/v1/market-data to FastAPI
status, body = fetch("http://localhost:3000/api/v1/market-data/kline?code=SH.600000&kline_type=K_DAY&count=2", "Vite -> FastAPI kline")
print(f"\n=== 4. Vite /api/v1/market-data/kline proxy ===")
print(f"  status: {status}")
if body:
    try:
        data = json.loads(body)
        print(f"  code: {data.get('code')}")
        rows = data.get('data', {}).get('rows', [])
        print(f"  rows: {len(rows)}")
        if rows:
            print(f"  first row keys: {list(rows[0].keys())[:5]}")
    except Exception as e:
        print(f"  raw: {body[:200]!r}")
