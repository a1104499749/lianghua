"""
TaskScheduler 持久化测试（v2.5 I-001）

覆盖:
1. SQLite 表结构初始化
2. add_interval_task 持久化
3. add_daily_task 持久化
4. remove_task 从 DB 删除
5. enable/disable_task 同步到 DB
6. restore_from_db 通过 factory 重建任务
7. 无 DB 路径时（legacy）行为不变
"""
import sys
import os
import tempfile
import sqlite3
import time
import threading
import pytest

# Ensure backend is in path BEFORE imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from core.scheduler import TaskScheduler, TaskConfig


@pytest.fixture
def temp_db():
    """创建临时 SQLite 数据库路径"""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    yield tmp.name
    try:
        os.unlink(tmp.name)
    except Exception:
        pass


# ============================================================
# 持久化基础
# ============================================================

class TestSchedulerPersistence:
    def test_init_creates_task_state_table(self, temp_db):
        """初始化时创建 task_state 表"""
        sch = TaskScheduler(db_path=temp_db)
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='task_state'"
        )
        assert cursor.fetchone() is not None
        conn.close()

    def test_no_db_path_works_as_legacy(self):
        """无 db_path 时调度器仍能工作（向后兼容）"""
        sch = TaskScheduler()
        assert sch.db_path is None
        sch.add_interval_task("test_legacy", lambda: None, 60)
        sch.add_daily_task("test_daily_legacy", lambda: None, 3, 0)
        assert "test_legacy" in sch.tasks
        assert "test_daily_legacy" in sch.tasks

    def test_add_interval_task_persisted(self, temp_db):
        """add_interval_task 应写入 SQLite"""
        sch = TaskScheduler(db_path=temp_db)
        sch.add_interval_task("interval_1", lambda: None, 30)

        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT task_id, task_type, interval_seconds, enabled "
            "FROM task_state WHERE task_id = 'interval_1'"
        ).fetchone()
        conn.close()
        assert row is not None
        assert row[0] == "interval_1"
        assert row[1] == "interval"
        assert row[2] == 30
        assert row[3] == 1

    def test_add_daily_task_persisted(self, temp_db):
        """add_daily_task 应写入 SQLite"""
        sch = TaskScheduler(db_path=temp_db)
        sch.add_daily_task("daily_1", lambda: None, 9, 30)

        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT task_id, task_type, hour, minute "
            "FROM task_state WHERE task_id = 'daily_1'"
        ).fetchone()
        conn.close()
        assert row[0] == "daily_1"
        assert row[1] == "daily"
        assert row[2] == 9
        assert row[3] == 30

    def test_remove_task_deletes_from_db(self, temp_db):
        """remove_task 应从 SQLite 删除"""
        sch = TaskScheduler(db_path=temp_db)
        sch.add_interval_task("to_remove", lambda: None, 60)
        assert sch.remove_task("to_remove")

        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT * FROM task_state WHERE task_id = 'to_remove'"
        ).fetchone()
        conn.close()
        assert row is None

    def test_disable_task_persists(self, temp_db):
        """disable_task 应将 enabled 同步到 DB"""
        sch = TaskScheduler(db_path=temp_db)
        sch.add_interval_task("dis", lambda: None, 60)
        sch.disable_task("dis")

        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT enabled FROM task_state WHERE task_id = 'dis'"
        ).fetchone()
        conn.close()
        assert row[0] == 0

    def test_enable_task_persists(self, temp_db):
        """enable_task 应将 enabled 同步到 DB"""
        sch = TaskScheduler(db_path=temp_db)
        sch.add_interval_task("ena", lambda: None, 60)
        sch.disable_task("ena")
        sch.enable_task("ena")

        conn = sqlite3.connect(temp_db)
        row = conn.execute(
            "SELECT enabled FROM task_state WHERE task_id = 'ena'"
        ).fetchone()
        conn.close()
        assert row[0] == 1


# ============================================================
# 启动恢复
# ============================================================

class TestSchedulerRestore:
    def test_restore_uses_factory(self, temp_db):
        """restore_from_db 应通过 factory 重建任务"""
        # 第一阶段：写入任务
        sch1 = TaskScheduler(db_path=temp_db)
        counter = {"v": 0}

        def make_counter_func(tid):
            def _f():
                counter["v"] += 1
            return _f

        sch1.register_task_factory("interval_x", make_counter_func)
        sch1.add_interval_task("interval_x", make_counter_func("interval_x"), 60)
        sch1.add_daily_task("daily_y", make_counter_func("daily_y"), 5, 0)

        # 第二阶段：模拟重启（新 scheduler 实例）
        sch2 = TaskScheduler(db_path=temp_db)
        sch2.register_task_factory("interval_x", make_counter_func)
        sch2.register_task_factory("daily_y", make_counter_func)

        n = sch2.restore_from_db()
        assert n == 2
        assert "interval_x" in sch2.tasks
        assert "daily_y" in sch2.tasks
        assert sch2.tasks["interval_x"].task_type == "interval"
        assert sch2.tasks["interval_x"].interval_seconds == 60
        assert sch2.tasks["daily_y"].task_type == "daily"
        assert sch2.tasks["daily_y"].hour == 5
        assert sch2.tasks["daily_y"].minute == 0

    def test_restore_skips_unknown_task(self, temp_db):
        """未注册 factory 的任务应被跳过"""
        sch1 = TaskScheduler(db_path=temp_db)
        sch1.add_interval_task("known", lambda: None, 60)
        sch1.add_interval_task("unknown", lambda: None, 120)

        sch2 = TaskScheduler(db_path=temp_db)
        sch2.register_task_factory("known", lambda tid: lambda: None)

        n = sch2.restore_from_db()
        # 只有 known 被恢复
        assert n == 1
        assert "known" in sch2.tasks
        assert "unknown" not in sch2.tasks

    def test_restore_without_db_returns_zero(self):
        """无 db_path 时 restore_from_db 应返回 0"""
        sch = TaskScheduler()
        n = sch.restore_from_db()
        assert n == 0

    def test_restore_restores_disabled_state(self, temp_db):
        """恢复后 disabled 状态应保留"""
        sch1 = TaskScheduler(db_path=temp_db)
        sch1.add_interval_task("t1", lambda: None, 60)
        sch1.disable_task("t1")

        sch2 = TaskScheduler(db_path=temp_db)
        sch2.register_task_factory("t1", lambda tid: lambda: None)
        sch2.restore_from_db()
        assert "t1" in sch2.tasks
        assert sch2.tasks["t1"].enabled is False


# ============================================================
# 端到端：模拟"重启后任务仍在"
# ============================================================

class TestSchedulerRestart:
    def test_interval_task_survives_restart(self, temp_db):
        """间隔任务在重启后应被恢复并能继续工作"""
        call_count = {"n": 0}

        def make_func(tid):
            def _f():
                call_count["n"] += 1
            return _f

        # Phase 1: 注册并添加
        sch1 = TaskScheduler(db_path=temp_db)
        sch1.register_task_factory("tick", make_func)
        sch1.add_interval_task("tick", make_func("tick"), 1)  # 1 秒间隔

        # Phase 2: 模拟重启
        sch2 = TaskScheduler(db_path=temp_db)
        sch2.register_task_factory("tick", make_func)
        n = sch2.restore_from_db()
        assert n == 1
        assert "tick" in sch2.tasks
        assert sch2.tasks["tick"].interval_seconds == 1

    def test_concurrent_add_does_not_lose_data(self, temp_db):
        """并发添加任务不丢失"""
        sch = TaskScheduler(db_path=temp_db)
        threads = []
        for i in range(10):
            t = threading.Thread(
                target=lambda i=i: sch.add_interval_task(
                    f"task_{i}", lambda: None, 10
                )
            )
            t.start()
            threads.append(t)
        for t in threads:
            t.join()

        conn = sqlite3.connect(temp_db)
        count = conn.execute("SELECT COUNT(*) FROM task_state").fetchone()[0]
        conn.close()
        assert count == 10
