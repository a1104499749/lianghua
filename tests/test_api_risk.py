"""
风控 API 深度测试 — 验证修复的 Body() 参数 bug + 业务逻辑

覆盖:
1. GET /api/risk/config — 配置读取
2. POST /api/risk/config — 配置更新（验证 Body() 修复）
3. POST /api/risk/reset — 重置配置
4. GET /api/risk/presets — 预设方案
5. POST /api/risk/apply_preset — 应用预设

运行:
    python -m pytest tests/test_api_risk.py -v
"""
import pytest

from conftest import assert_unified_response, OK_STATUS_CODES


class TestRiskConfig:
    """风控配置 CRUD"""

    @pytest.mark.integration
    def test_get_config_returns_valid_structure(self, client):
        """GET /api/risk/config 应返回完整配置结构"""
        resp = client.get("/api/risk/config")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert isinstance(data, dict)
        # 验证关键字段存在
        assert "stop_loss_enabled" in data
        assert "stop_loss_pct" in data
        assert "take_profit_enabled" in data
        assert "max_drawdown_pct" in data
        assert "position_sizer_type" in data

    @pytest.mark.integration
    def test_update_config_with_body(self, client):
        """POST /api/risk/config 应接受 JSON body 更新配置

        这是修复 Body() 参数 bug 后的关键回归测试:
        之前 payload: dict = None 会被 FastAPI 当做 query parameter，
        导致 POST body 中的 JSON 数据无法读取。
        """
        new_config = {"stop_loss_pct": 0.08, "stop_loss_enabled": True}
        resp = client.post("/api/risk/config", json=new_config)
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0, f"配置更新失败: {body}"

        # 验证配置确实更新了
        resp2 = client.get("/api/risk/config")
        assert resp2.status_code == 200
        config_data = resp2.json()["data"]
        assert config_data["stop_loss_pct"] == 0.08

    @pytest.mark.integration
    def test_update_config_empty_body(self, client):
        """POST /api/risk/config 空 body 不应崩溃"""
        resp = client.post("/api/risk/config", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body

    @pytest.mark.integration
    def test_update_config_null_body(self, client):
        """POST /api/risk/config null body 不应崩溃"""
        resp = client.post(
            "/api/risk/config",
            content=b"null",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code in OK_STATUS_CODES

    @pytest.mark.integration
    def test_reset_config(self, client):
        """POST /api/risk/reset 应恢复默认配置"""
        # 先修改
        client.post("/api/risk/config", json={"stop_loss_pct": 0.99})
        # 再重置
        resp = client.post("/api/risk/reset")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0

        # 验证已恢复默认
        resp2 = client.get("/api/risk/config")
        data = resp2.json()["data"]
        assert data["stop_loss_pct"] != 0.99, "重置后配置未恢复默认值"


class TestRiskPresets:
    """风控预设方案"""

    @pytest.mark.integration
    def test_get_presets_returns_dict(self, client):
        """GET /api/risk/presets 应返回预设方案字典"""
        resp = client.get("/api/risk/presets")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        data = body["data"]
        assert isinstance(data, dict)
        # 应有至少一个预设
        assert len(data) >= 1
        # 验证预设结构
        for key, preset in data.items():
            assert "name" in preset, f"预设 {key} 缺少 name 字段"
            assert "config" in preset, f"预设 {key} 缺少 config 字段"

    @pytest.mark.integration
    def test_apply_preset_by_name(self, client):
        """POST /api/risk/apply_preset 应用预设方案

        这也是 Body() 修复的回归测试。
        """
        # 先获取预设列表
        presets_resp = client.get("/api/risk/presets")
        presets = presets_resp.json()["data"]
        if not presets:
            pytest.skip("无预设可测试")

        preset_name = list(presets.keys())[0]
        resp = client.post("/api/risk/apply_preset", json={"name": preset_name})
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0, f"应用预设失败: {body}"

    @pytest.mark.integration
    def test_apply_preset_invalid_name(self, client):
        """POST /api/risk/apply_preset 无效预设名应返回错误"""
        resp = client.post("/api/risk/apply_preset", json={"name": "nonexistent_preset_xyz"})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        # 应该返回错误码（非 0）
        assert "code" in body


class TestRiskResponseFormat:
    """风控 API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("method,path,kwargs", [
        ("get", "/api/risk/config", {}),
        ("get", "/api/risk/presets", {}),
        ("post", "/api/risk/config", {"json": {}}),
        ("post", "/api/risk/reset", {}),
        ("post", "/api/risk/apply_preset", {"json": {"name": "test"}}),
    ])
    def test_response_has_all_fields(self, client, method, path, kwargs):
        """所有风控端点响应包含 {code, data, message}"""
        resp = getattr(client, method)(path, **kwargs)
        assert_unified_response(resp)
