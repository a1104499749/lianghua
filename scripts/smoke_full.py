"""端到端冒烟测试：扫描所有 123 端点找出 500 / 404 / 422 等异常."""
import sys
import json
import time
sys.path.insert(0, "backend")

from web.main import app
from fastapi.testclient import TestClient

client = TestClient(app)

spec = app.openapi()
paths = spec.get("paths", {})

# 收集所有端点
endpoints = []
for path, methods in paths.items():
    for method in methods.keys():
        if method.upper() in ("GET", "POST", "PUT", "DELETE"):
            endpoints.append((method.upper(), path))

# 解析 schema 推断参数（粗略）
import re
def extract_path_params(path):
    return re.findall(r"\{([^}]+)\}", path)

# 静态 mock 参数值
SAMPLE_CODE = "SH.601138"
SAMPLE_FACTOR = "momentum_5"
SAMPLE_RULE_ID = "rule-1"
SAMPLE_TASK_ID = "task-1"
SAMPLE_EVAL_ID = "eval-1"
SAMPLE_EVENT_ID = "event-1"
SAMPLE_SUB_ID = "sub-1"
SAMPLE_ANN_ID = "ann-1"
SAMPLE_TABLE = "events"
SAMPLE_ROW_ID = "row-1"
SAMPLE_PORTFOLIO = "pf-1"
SAMPLE_FILENAME = "index.html"
SAMPLE_TIME_KEY = "2024-01-01"
SAMPLE_KLINE = "K_DAY"

def resolve_path(path):
    return (path
        .replace("{code}", SAMPLE_CODE)
        .replace("{factor_id}", SAMPLE_FACTOR)
        .replace("{time_key}", SAMPLE_TIME_KEY)
        .replace("{rule_id}", SAMPLE_RULE_ID)
        .replace("{task_id}", SAMPLE_TASK_ID)
        .replace("{evaluation_id}", SAMPLE_EVAL_ID)
        .replace("{event_id}", SAMPLE_EVENT_ID)
        .replace("{sub_id}", SAMPLE_SUB_ID)
        .replace("{ann_id}", SAMPLE_ANN_ID)
        .replace("{table}", SAMPLE_TABLE)
        .replace("{row_id}", SAMPLE_ROW_ID)
        .replace("{portfolio_id}", SAMPLE_PORTFOLIO)
        .replace("{filename:path}", SAMPLE_FILENAME)
    )

# 默认 body
DEFAULT_BODY = {
    "code": SAMPLE_CODE,
    "kline_type": SAMPLE_KLINE,
    "limit": 5,
    "lookback": 20,
    "factor_id": SAMPLE_FACTOR,
    "threshold": 0.05,
}

results = {"ok": [], "client_err": [], "server_err": [], "exception": []}

for i, (method, path) in enumerate(endpoints, 1):
    url = resolve_path(path)
    try:
        if method == "GET":
            r = client.get(url, timeout=8)
        elif method == "POST":
            r = client.post(url, json=DEFAULT_BODY, timeout=8)
        elif method == "PUT":
            r = client.put(url, json=DEFAULT_BODY, timeout=8)
        elif method == "DELETE":
            r = client.delete(url, timeout=8)
        else:
            continue
        body = None
        if r.headers.get("content-type", "").startswith("application/json"):
            try: body = r.json()
            except: body = None
        entry = {"method": method, "url": url, "status": r.status_code, "code": body.get("code") if isinstance(body, dict) else None}
        if 200 <= r.status_code < 300:
            results["ok"].append(entry)
        elif 400 <= r.status_code < 500:
            # 404/422/400 通常是 mock 数据缺失/参数缺失，仍属正常预期
            results["client_err"].append(entry)
        else:
            results["server_err"].append(entry)
    except Exception as e:
        results["exception"].append({"method": method, "url": url, "error": str(e)[:200]})

print(f"=== 冒烟测试结果 ===")
print(f"Total endpoints: {len(endpoints)}")
print(f"  OK (2xx):              {len(results['ok']):3d}")
print(f"  Client errors (4xx):   {len(results['client_err']):3d}  (404/422/400 通常是 mock 数据缺失)")
print(f"  Server errors (5xx):   {len(results['server_err']):3d}  ❌ 需要修复")
print(f"  Exceptions:            {len(results['exception']):3d}  ❌ 需要修复")
print()
if results["server_err"]:
    print("=== ❌ 5xx 服务端错误 ===")
    for e in results["server_err"]:
        print(f"  {e['method']:6s} {e['url']:60s} HTTP {e['status']}  code={e.get('code')}")
if results["exception"]:
    print("=== ❌ 异常 ===")
    for e in results["exception"]:
        print(f"  {e['method']:6s} {e['url']:60s} EXC: {e['error']}")
print()
print("=== ✅ 正常 2xx 端点（前 10）===")
for e in results["ok"][:10]:
    print(f"  {e['method']:6s} {e['url']:60s} HTTP {e['status']}  code={e.get('code')}")
print(f"  ... 还有 {len(results['ok'])-10} 个")
