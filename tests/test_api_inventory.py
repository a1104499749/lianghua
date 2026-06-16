"""
FastAPI 端点对照 + 冒烟测试

1. 对照 docs/api-inventory.md 中所有端点与 FastAPI app 实际注册的端点
2. 通过 TestClient 测试每个端点是否可正常返回 200/400/422/500 中的合法值
   （不验证业务正确性，仅验证路由可访问 + 响应格式正确）

运行：
    cd i:\\Project\\lianghua
    python -m pytest tests/test_api_inventory.py -v
"""
import os
import sys
import re
import json
import logging
from pathlib import Path

# ---- 1) path setup ---------------------------------------------------
_TESTS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _TESTS_DIR.parent
_BACKEND_DIR = _PROJECT_ROOT / "backend"

for p in (str(_PROJECT_ROOT), str(_BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# 抑制 SQL / Web 警告
logging.basicConfig(level=logging.WARNING)
logging.getLogger("uvicorn").setLevel(logging.WARNING)

# 在导入前给 sys.modules 注入轻量级替身，避免 lifespan 真正拉起
# 真实初始化由 FastAPI app 的 lifespan 处理


# =====================================================================
# 1. 解析 docs/api-inventory.md 期望端点列表
# =====================================================================
def parse_inventory_expected() -> list:
    """解析 api-inventory.md 中所有端点 → [(method, path), ...]"""
    inv_path = _PROJECT_ROOT / "docs" / "api-inventory.md"
    if not inv_path.exists():
        return []
    text = inv_path.read_text(encoding="utf-8")

    # 匹配: | GET | `/api/xxx` | ... | 或 | GET/POST | ... |
    # 路径可能包含 *通配符, 跳过此类
    pattern = re.compile(
        r"\|\s*(GET|POST|PUT|DELETE|GET/POST|WS)\s*\|\s*`(/[^`]+)`\s*\|",
    )
    endpoints = []
    for m in pattern.finditer(text):
        methods = m.group(1)
        path = m.group(2)
        for method in methods.split("/"):
            method = method.strip()
            if method and method != "WS":
                endpoints.append((method, path))
    return endpoints


# =====================================================================
# 2. 解析 FastAPI app 实际注册的端点（通过 OpenAPI 规范）
# =====================================================================
def parse_app_registered() -> set:
    """从 FastAPI app 的 OpenAPI 规范解析所有 (method, path) 元组

    FastAPI 0.100+ 使用 _IncludedRouter 包装子路由，直接遍历 app.routes
    无法获取所有端点。改用 app.openapi()['paths']，最稳定。
    """
    from web.main import app
    schema = app.openapi()
    registered = set()
    for path, ops in schema.get("paths", {}).items():
        for method in ops.keys():
            if method in ("get", "post", "put", "delete"):
                registered.add((method.upper(), path))
    return registered


# =====================================================================
# 3. 对照
# =====================================================================
def compare_endpoints():
    expected = parse_inventory_expected()
    actual = parse_app_registered()

    expected_set = set(expected)
    missing = expected_set - actual  # 文档有，app 没有
    extra = actual - expected_set    # app 有，文档无

    print("=" * 70)
    print(f"文档端点总数: {len(expected_set)}")
    print(f"App 注册端点: {len(actual)}")
    print(f"❌ 缺失 (文档有/代码无): {len(missing)}")
    print(f"➕ 多余 (代码有/文档无): {len(extra)}")
    print("=" * 70)
    if missing:
        print("\n缺失端点:")
        for m, p in sorted(missing):
            print(f"  - {m:6s} {p}")
    if extra:
        print("\n额外端点（app 已有，文档未列）:")
        for m, p in sorted(extra):
            print(f"  - {m:6s} {p}")
    return missing, extra


# =====================================================================
# 4. 端点冒烟测试（TestClient）
# =====================================================================
def smoke_test_endpoints():
    """对每个非参数化的 GET 端点做空调用，验证路由可达 + 响应格式"""
    from fastapi.testclient import TestClient
    from web.main import app

    # 跳过需要参数 path param 的端点（无法空调）
    # 跳过需要真实数据的 POST
    SKIP_PATTERNS = [
        re.compile(r"/\{[^}]+\}"),          # 含 path param
        re.compile(r"/ws$"),                 # WebSocket
        re.compile(r"/scheduler/task/\{"),   # 调度器任务
    ]

    client = TestClient(app, raise_server_exceptions=False)
    actual = parse_app_registered()

    results = {"pass": [], "fail": [], "skip": []}

    for method, path in sorted(actual):
        # 跳过 WebSocket
        if method == "WS" or path.endswith("/ws"):
            results["skip"].append((method, path, "websocket"))
            continue
        # 跳过含 path param 的端点
        if any(p.search(path) for p in SKIP_PATTERNS):
            results["skip"].append((method, path, "path-param"))
            continue
        # 跳过静态资源
        if path in {"/", "/react", "/react/{filename}", "/static", "/docs", "/openapi.json", "/redoc"}:
            results["skip"].append((method, path, "static/meta"))
            continue

        # 发起测试请求
        try:
            if method == "GET":
                resp = client.get(path, timeout=5)
            elif method == "POST":
                resp = client.post(path, json={}, timeout=5)
            elif method == "PUT":
                resp = client.put(path, json={}, timeout=5)
            elif method == "DELETE":
                resp = client.delete(path, timeout=5)
            else:
                continue

            # 接受: 200/400/404/422/500/503/501 - 即路由可达
            # 200: 成功, 400/422: 参数错误但路由可达, 500/501/503: 业务异常但路由可达
            if resp.status_code in (200, 201, 204, 400, 401, 404, 422, 500, 501, 503):
                # 验证响应是 JSON 且含统一格式字段
                try:
                    body = resp.json()
                    if isinstance(body, dict) and ("code" in body or "detail" in body):
                        results["pass"].append((method, path, resp.status_code))
                    else:
                        # 静态资源 / 文件响应 - skip
                        results["skip"].append((method, path, "non-json"))
                except Exception:
                    results["skip"].append((method, path, "non-json"))
            elif resp.status_code in (405,):  # Method Not Allowed
                results["fail"].append((method, path, f"{resp.status_code}"))
            else:
                results["fail"].append((method, path, f"{resp.status_code}"))
        except Exception as e:
            results["fail"].append((method, path, f"exception: {e}"))

    return results


def report_smoke(results):
    print("\n" + "=" * 70)
    print(f"冒烟测试: 通过={len(results['pass'])} 失败={len(results['fail'])} 跳过={len(results['skip'])}")
    print("=" * 70)
    if results["fail"]:
        print("\n失败端点:")
        for m, p, err in results["fail"][:20]:
            print(f"  ❌ {m:6s} {p}  → {err}")
        if len(results["fail"]) > 20:
            print(f"  ... 还有 {len(results['fail'])-20} 个")
    if results["pass"]:
        print(f"\n通过 {len(results['pass'])} 个端点 (前 5 个):")
        for m, p, code in results["pass"][:5]:
            print(f"  ✅ {m:6s} {p}  → {code}")


# =====================================================================
# 5. 单元测试（pytest）
# =====================================================================
def test_api_inventory_completeness():
    """对照 api-inventory.md 检查所有端点都已迁移到 FastAPI"""
    expected = parse_inventory_expected()
    actual = parse_app_registered()
    expected_set = set(expected)

    missing = expected_set - actual
    assert len(missing) == 0, (
        f"api-inventory.md 中 {len(missing)} 个端点未在 FastAPI app 中注册:\n"
        + "\n".join(f"  - {m} {p}" for m, p in sorted(missing))
    )


def test_no_route_conflict():
    """验证没有重复路由（同一个 method+path 注册多次）"""
    from web.main import app
    paths = []
    for route in app.routes:
        if hasattr(route, "methods") and hasattr(route, "path"):
            for m in route.methods:
                if m in ("GET", "POST", "PUT", "DELETE"):
                    paths.append((m, route.path))

    seen = {}
    duplicates = []
    for p in paths:
        seen[p] = seen.get(p, 0) + 1
        if seen[p] == 2:
            duplicates.append(p)
    assert len(duplicates) == 0, f"检测到重复路由:\n" + "\n".join(f"  - {m} {p}" for m, p in duplicates)


def test_health_endpoint():
    """测试 /health 端点"""
    from fastapi.testclient import TestClient
    from web.main import app
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/health")
    assert resp.status_code in (200, 503), f"health 端点异常: {resp.status_code}"
    body = resp.json()
    assert "code" in body, f"响应缺少 code 字段: {body}"
    assert "data" in body, f"响应缺少 data 字段: {body}"


def test_finance_overview():
    """测试 /api/finance/SH.601138/overview 端点"""
    from fastapi.testclient import TestClient
    from web.main import app
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/finance/SH.601138/overview")
    assert resp.status_code in (200, 404, 500), f"finance overview 异常: {resp.status_code}"
    body = resp.json()
    assert "code" in body, f"响应缺少 code 字段: {body}"


def test_strategies_list():
    """测试 /api/strategies/list 端点（无需业务依赖）"""
    from fastapi.testclient import TestClient
    from web.main import app
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/strategies/list")
    assert resp.status_code in (200, 500), f"strategies/list 异常: {resp.status_code}"
    body = resp.json()
    assert "code" in body, f"响应缺少 code 字段: {body}"


def test_openapi_schema():
    """测试 OpenAPI 规范可生成"""
    from web.main import app
    schema = app.openapi()
    assert "paths" in schema
    assert "openapi" in schema
    assert len(schema["paths"]) > 100, f"端点数量过少: {len(schema['paths'])}"


# =====================================================================
# 6. main entry
# =====================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("FastAPI 端点对照 + 冒烟测试")
    print("=" * 70)

    # 对照
    missing, extra = compare_endpoints()

    # 冒烟测试
    print("\n开始冒烟测试...")
    results = smoke_test_endpoints()
    report_smoke(results)

    # 退出码
    if missing or results["fail"]:
        sys.exit(1)
    sys.exit(0)
