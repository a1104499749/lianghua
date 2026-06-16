"""列出 FastAPI 全部路由."""
import sys
sys.path.insert(0, "backend")
from web.main import app

spec = app.openapi()
paths = spec.get("paths", {})
print(f"Total paths: {len(paths)}")
print()
for p in sorted(paths.keys()):
    methods = [m.upper() for m in paths[p].keys() if m.upper() in ("GET", "POST", "PUT", "DELETE")]
    print(f"  {','.join(methods):10s} {p}")
