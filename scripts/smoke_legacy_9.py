"""FastAPI 9 个遗留端点专项冒烟测试"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient
from web.main import app

client = TestClient(app)

print("=" * 70)
print("9 个遗留端点专项冒烟测试（api-inventory §15 + §16）")
print("=" * 70)

cases = [
    # (§15 行业联动 + 异动 + 资金流) - 不需要实际数据的纯返回
    ("anomaly", "GET", "/api/anomaly/000001.HK", 3),
    ("anomaly_detail", "GET", "/api/anomaly_detail/000001.HK", 3),
    ("capital_flow", "GET", "/api/capital_flow/000001.HK", 3),
    ("industry", "GET", "/api/industry/000001.HK", 5),
    ("industry_analysis", "GET", "/api/industry/000001.HK/analysis", 5),
    ("industry_volume", "GET", "/api/industry/000001.HK/volume", 5),
    # (§16 多周期 / 优化 / WebSocket 状态)
    ("multi_period", "GET", "/api/multi_period/000001.HK", 5),
    ("optimize_get", "GET", "/api/optimize/000001.HK", 5),
    ("optimize_post", "POST", "/api/optimize/000001.HK", 5),
    ("ws_status", "GET", "/api/ws/status", 3),
]

ok = 0
total = len(cases)
for case in cases:
    name, method, path = case[0], case[1], case[2]
    try:
        if method == "GET":
            r = client.get(path, timeout=3)
        else:
            r = client.post(path, timeout=3)
        is_ok = 200 <= r.status_code < 500
        status_icon = "[OK]" if is_ok else "[FAIL]"
        print(f"  {status_icon} [{r.status_code}] {name:20s} {method:4s} {path}")
        if is_ok:
            ok += 1
    except Exception as e:
        print(f"  [EXC] {name:20s} {method:4s} {path} err={str(e)[:80]}")

print("=" * 70)
print(f"结果: {ok}/{total} 端点正常")
print("=" * 70)
sys.exit(0 if ok == total else 1)
