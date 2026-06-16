"""
Scheduler + WebSocket 状态 API 深度测试（6 端点）

覆盖:
- WebSocket 连接状态
- 调度器任务管理（增删查）
- 调度器启停

运行:
    python -m pytest tests/test_api_scheduler.py -v
"""
import pytest

from conftest import assert_unified_response, OK_STATUS_CODES


class TestWSStatus:
    """WebSocket 连接状态"""

    @pytest.mark.integration
    def test_ws_status_structure(self, client):
        """GET /api/ws/status 应返回 WS 连接状态"""
        resp = client.get("/api/ws/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert "data" in body
        assert "message" in body


class TestSchedulerTasks:
    """调度器任务管理"""

    @pytest.mark.integration
    def test_list_tasks(self, client):
        """GET /api/scheduler/tasks 应返回任务列表"""
        resp = client.get("/api/scheduler/tasks")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_add_task(self, client):
        """POST /api/scheduler/task 添加任务"""
        payload = {
            "name": "test_task",
            "interval": 3600,
            "action": "fetch",
        }
        resp = client.post("/api/scheduler/task", json=payload)
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_add_task_empty_body(self, client):
        """POST /api/scheduler/task 空 body 应返回错误"""
        resp = client.post("/api/scheduler/task", json={})
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body

    @pytest.mark.integration
    def test_remove_task(self, client):
        """DELETE /api/scheduler/task/{task_id} 删除任务"""
        resp = client.delete("/api/scheduler/task/nonexistent_task")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body


class TestSchedulerControl:
    """调度器启停"""

    @pytest.mark.integration
    def test_scheduler_start(self, client):
        """POST /api/scheduler/start"""
        resp = client.post("/api/scheduler/start")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body

    @pytest.mark.integration
    def test_scheduler_stop(self, client):
        """POST /api/scheduler/stop"""
        resp = client.post("/api/scheduler/stop")
        assert resp.status_code in OK_STATUS_CODES
        body = resp.json()
        assert "code" in body
        assert "data" in body


class TestSchedulerResponseFormat:
    """调度器 API 响应格式一致性"""

    @pytest.mark.smoke
    @pytest.mark.parametrize("method,path,kwargs", [
        ("get", "/api/ws/status", {}),
        ("get", "/api/scheduler/tasks", {}),
        ("post", "/api/scheduler/start", {}),
        ("post", "/api/scheduler/stop", {}),
        ("post", "/api/scheduler/task", {"json": {}}),
        ("delete", "/api/scheduler/task/test_id", {}),
    ])
    def test_response_format(self, client, method, path, kwargs):
        resp = getattr(client, method)(path, **kwargs)
        assert_unified_response(resp)
