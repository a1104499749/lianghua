"""通过 OpenAPI schema 直接验证所有 9 个端点已注册"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from web.main import app

print("=" * 70)
print("9 个遗留端点 OpenAPI 注册验证（不发起真实请求）")
print("=" * 70)

# 9 个待验证端点
target_paths = {
    "/api/anomaly/{code}": ["GET"],
    "/api/anomaly_detail/{code}": ["GET"],
    "/api/capital_flow/{code}": ["GET"],
    "/api/industry/{code}": ["GET"],
    "/api/industry/{code}/analysis": ["GET"],
    "/api/industry/{code}/volume": ["GET"],
    "/api/multi_period/{code}": ["GET"],
    "/api/optimize/{code}": ["GET", "POST"],
    "/api/ws/status": ["GET"],
}

schema = app.openapi()
paths = schema.get("paths", {})

print(f"\nOpenAPI 总路径数: {len(paths)}")
print(f"OpenAPI 总端点数: {sum(len([m for m in ops if m in ('get','post','put','delete','patch')]) for ops in paths.values())}")
print()

ok = 0
total = 0
for path, methods in target_paths.items():
    for method in methods:
        total += 1
        m = method.lower()
        if path in paths and m in paths[path]:
            op = paths[path][m]
            op_id = op.get("operationId", "???")
            print(f"  [OK]   [{method:4s}] {path:45s} operationId={op_id}")
            ok += 1
        else:
            print(f"  [FAIL] [{method:4s}] {path:45s} NOT REGISTERED")

print()
print("=" * 70)
print(f"9 个端点（按 method 数 = 10）: {ok}/{total} 已注册到 OpenAPI")
print("=" * 70)
sys.exit(0 if ok == total else 1)
