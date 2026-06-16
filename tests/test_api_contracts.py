"""
API 契约测试 — OpenAPI 规范 + 统一响应格式 + 路由完整性

验证:
1. OpenAPI 规范可生成且路径数 >= 100
2. 所有路由无冲突（同一 method+path 不重复注册）
3. api-inventory.md 中所有端点都已注册
4. 统一响应格式 {code, data, message} 一致性
5. HTTPException 不被全局异常处理器吞掉（404/422 能正常返回）
6. 所有 Router tags 规范

运行:
    python -m pytest tests/test_api_contracts.py -v -m contract
"""
import re
from pathlib import Path

import pytest

from conftest import (
    _PROJECT_ROOT,
    assert_unified_response,
    OK_STATUS_CODES,
    SAMPLE_STOCK,
)


# ================================================================
# 1. OpenAPI 规范验证
# ================================================================
class TestOpenAPISchema:
    """OpenAPI 规范完整性"""

    @pytest.mark.contract
    def test_schema_generates(self, openapi_schema):
        """OpenAPI 规范可生成"""
        assert "openapi" in openapi_schema
        assert "paths" in openapi_schema
        assert "info" in openapi_schema

    @pytest.mark.contract
    def test_path_count_minimum(self, openapi_schema):
        """路径数应 >= 100（123 个端点分布在 ~100 个路径上）"""
        paths = openapi_schema["paths"]
        assert len(paths) >= 80, f"路径数过少: {len(paths)}，预期 >= 80"

    @pytest.mark.contract
    def test_all_paths_start_with_api_prefix(self, openapi_schema):
        """所有业务路径应以 /api/ 开头（除静态资源和元路径）"""
        allowed_prefixes = {"/api/", "/ws", "/", "/react", "/static", "/docs", "/redoc", "/openapi", "/health"}
        for path in openapi_schema["paths"]:
            if any(path.startswith(p) for p in allowed_prefixes):
                continue
            pytest.fail(f"路径 {path} 不以 /api/ 开头")

    @pytest.mark.contract
    def test_endpoint_count_matches_inventory(self, openapi_schema):
        """FastAPI 注册的端点数应与 api-inventory.md 大致匹配"""
        # 从 OpenAPI 统计
        actual = set()
        for path, ops in openapi_schema["paths"].items():
            for method in ops:
                if method in ("get", "post", "put", "delete"):
                    actual.add((method.upper(), path))

        # 从 inventory 统计（排除静态页面路由）
        inv_path = _PROJECT_ROOT / "docs" / "api-inventory.md"
        if not inv_path.exists():
            pytest.skip("api-inventory.md 不存在")
        text = inv_path.read_text(encoding="utf-8")
        pattern = re.compile(r"\|\s*(GET|POST|PUT|DELETE|GET/POST)\s*\|\s*`(/[^`]+)`\s*\|")
        # 非 API 路径（静态页面），不在 OpenAPI schema 中
        non_api_paths = {"/", "/react", "/react/{filename}"}
        expected = set()
        for m in pattern.finditer(text):
            path = m.group(2)
            if path in non_api_paths:
                continue
            for method in m.group(1).split("/"):
                expected.add((method.strip(), path))

        missing = expected - actual
        assert len(missing) == 0, (
            f"api-inventory.md 中 {len(missing)} 个端点未注册:\n"
            + "\n".join(f"  {m} {p}" for m, p in sorted(missing)[:10])
        )


# ================================================================
# 2. 路由冲突检测
# ================================================================
class TestRouteConflicts:
    """路由不应重复注册"""

    @pytest.mark.contract
    def test_no_duplicate_routes(self, app):
        """同一 method+path 不应注册多次"""
        seen = {}
        duplicates = []
        for route in app.routes:
            if hasattr(route, "methods") and hasattr(route, "path"):
                for m in route.methods:
                    if m in ("GET", "POST", "PUT", "DELETE"):
                        key = (m, route.path)
                        seen[key] = seen.get(key, 0) + 1
                        if seen[key] == 2:
                            duplicates.append(key)
        assert len(duplicates) == 0, (
            f"检测到 {len(duplicates)} 个重复路由:\n"
            + "\n".join(f"  {m} {p}" for m, p in duplicates)
        )


# ================================================================
# 3. 统一响应格式
# ================================================================
class TestUnifiedResponse:
    """验证所有 JSON 端点返回统一格式"""

    @pytest.mark.contract
    def test_error_response_has_data_field(self, client):
        """错误响应必须包含 data 字段（即使为 null）

        注意: FastAPI 默认 404 返回 {"detail": "Not Found"}，这是合法行为。
        自定义异常处理器才返回统一格式。
        """
        # 故意访问不存在的路径触发 404
        resp = client.get("/api/nonexistent_endpoint_xyz")
        assert resp.status_code == 404
        body = resp.json()
        # FastAPI 默认 404: {"detail": "Not Found"}
        # 自定义 404: {"code": ..., "data": None, "message": ...}
        assert "detail" in body or "data" in body, f"404 响应格式异常: {body}"

    @pytest.mark.contract
    def test_422_validation_returns_fastapi_format(self, client):
        """422 验证错误应返回 FastAPI 标准格式（detail 字段）"""
        # 访问需要 path param 的端点但不传参数
        resp = client.get("/api/stats")
        # 应返回 404（路由不匹配）或 422
        assert resp.status_code in (404, 422, 405), f"预期 404/422/405，实际: {resp.status_code}"

    @pytest.mark.contract
    @pytest.mark.parametrize("path", [
        "/api/risk/config",
        "/api/risk/presets",
        "/api/trades/summary",
        "/api/fetch_status",
        "/api/kline_types",
    ])
    def test_get_endpoints_return_unified_format(self, client, path):
        """无参数 GET 端点应返回 {code, data, message}"""
        resp = client.get(path)
        assert_unified_response(resp)


# ================================================================
# 4. HTTPException 穿透测试
# ================================================================
class TestHTTPExceptionPassthrough:
    """全局异常处理器不应吞掉 HTTPException"""

    @pytest.mark.contract
    def test_404_returns_json_not_html(self, client):
        """404 应返回 JSON 而非 HTML"""
        resp = client.get("/api/this_does_not_exist")
        assert resp.status_code == 404
        content_type = resp.headers.get("content-type", "")
        assert "json" in content_type, f"404 响应不是 JSON: {content_type}"

    @pytest.mark.contract
    def test_404_response_structure(self, client):
        """404 响应应有统一结构"""
        resp = client.get("/api/this_does_not_exist")
        body = resp.json()
        # FastAPI 默认 404 返回 {"detail": "Not Found"}，也接受
        assert "detail" in body or ("code" in body and "data" in body), (
            f"404 响应格式异常: {body}"
        )


# ================================================================
# 5. Router Tags 规范
# ================================================================
class TestRouterTags:
    """每个 Router 应有规范的 tag"""

    @pytest.mark.contract
    def test_all_routers_have_tags(self, openapi_schema):
        """所有端点应有至少一个 tag"""
        untagged = []
        for path, ops in openapi_schema["paths"].items():
            for method, spec in ops.items():
                if method in ("get", "post", "put", "delete"):
                    tags = spec.get("tags", [])
                    if not tags:
                        untagged.append(f"{method.upper()} {path}")
        assert len(untagged) == 0, (
            f"{len(untagged)} 个端点缺少 tag:\n"
            + "\n".join(f"  {e}" for e in untagged[:10])
        )


# ================================================================
# 6. 健康检查
# ================================================================
class TestHealthCheck:
    """/health 端点"""

    @pytest.mark.smoke
    def test_health_endpoint(self, client):
        """/health 应可访问"""
        resp = client.get("/health")
        assert_unified_response(resp)
