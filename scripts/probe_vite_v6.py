"""Probe Vite on both IPv4 and IPv6."""
import urllib.request
import urllib.error

for url in [
    "http://127.0.0.1:3000/",
    "http://localhost:3000/",
    "http://[::1]:3000/",
    "http://127.0.0.1:3000/react/",
    "http://localhost:3000/react/",
    "http://127.0.0.1:3000/src/main.tsx",
    "http://localhost:3000/src/main.tsx",
]:
    try:
        r = urllib.request.urlopen(url, timeout=2)
        body = r.read()
        print(f"  [OK]   {url:50s} HTTP {r.status}  {len(body)}B  ct={r.getheader('Content-Type', '?')[:30]}")
    except urllib.error.HTTPError as e:
        print(f"  [HTTP] {url:50s} HTTP {e.code}  {e.reason}")
    except Exception as e:
        print(f"  [ERR]  {url:50s} {type(e).__name__}: {e}")
