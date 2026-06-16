"""Diagnose market-data 404 in Vite 6 dev server."""
import urllib.request
import urllib.error

# When user is on http://localhost:3000/react/ (the base) and clicks "market-data" nav link,
# React Router pushes the new path. The question: does it produce /react/market-data or /market-data?

cases = [
    "http://localhost:3000/react/",          # base path (loads)
    "http://localhost:3000/react/market-data",  # if Router uses basename=/react/
    "http://localhost:3000/market-data",     # if Router does NOT use basename
    "http://localhost:3000/react/factor",
    "http://localhost:3000/factor",
    "http://localhost:3000/@react-refresh",  # Vite internal
    "http://localhost:3000/react/@react-refresh",
    "http://localhost:3000/react/src/main.tsx",
    "http://localhost:3000/src/main.tsx",
    "http://localhost:3000/react/infrastructure/api/generated/lianghuaQuantAPI.ts",
    "http://localhost:3000/infrastructure/api/generated/lianghuaQuantAPI.ts",
]
for url in cases:
    try:
        r = urllib.request.urlopen(url, timeout=3)
        body = r.read()
        is_html = r.getheader('Content-Type', '').startswith('text/html')
        print(f"  [{r.status}] {url:75s} {len(body):>6}B  ct={r.getheader('Content-Type','')[:20]:<20} {'<-- HTML (SPA fallback)' if is_html else ''}")
    except urllib.error.HTTPError as e:
        body = b''
        try: body = e.read()
        except: pass
        print(f"  [{e.code}] {url:75s} {len(body):>6}B  <-- 404 means: file not found, no SPA fallback")
    except Exception as e:
        print(f"  [ERR] {url:75s} {type(e).__name__}: {e}")
