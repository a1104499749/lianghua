"""
任务调度器（v2.7 DDD shared/infrastructure/scheduler.py）

- 基于 threading + time 实现，零额外依赖
- 支持间隔任务（interval）和每日定时任务（daily）
- SQLite 持久化（task_state 表）
- 注册可重建的 task factory，支持启动时恢复

v2 plan §2.3: 跨领域共享基础设施。
"""
import threading
import time
import json
import logging
import sqlite3
import os
from datetime import datetime, timedelta
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)


class TaskConfig:
    """单个任务配置"""

    def __init__(self, task_id, func, task_type, args=None, kwargs=None, **extra):
        self.task_id = task_id
        self.func = func
        self.task_type = task_type  # 'interval' or 'daily'
        self.args = args or ()
        self.kwargs = kwargs or {}
        self.enabled = True
        self.created_at = datetime.now()
        self.last_run = None
        self.run_count = 0
        self.last_error = None

        # interval 任务
        self.interval_seconds = extra.get('interval_seconds', 0)

        # daily 任务
        self.hour = extra.get('hour', 0)
        self.minute = extra.get('minute', 0)

    def to_dict(self):
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat(),
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "run_count": self.run_count,
            "last_error": self.last_error,
            "interval_seconds": self.interval_seconds,
            "schedule": f"{self.hour:02d}:{self.minute:02d}" if self.task_type == 'daily' else None,
        }

    def to_persist_dict(self) -> dict:
        """序列化为可持久化字典（不含函数引用）"""
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat(),
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "run_count": self.run_count,
            "last_error": self.last_error,
            "interval_seconds": self.interval_seconds,
            "hour": self.hour,
            "minute": self.minute,
        }

    @staticmethod
    def from_persist_dict(d: dict, func: Callable) -> "TaskConfig":
        """从持久化字典反序列化（需外部提供 func）"""
        cfg = TaskConfig(
            task_id=d["task_id"],
            func=func,
            task_type=d["task_type"],
            interval_seconds=d.get("interval_seconds", 0),
        )
        cfg.enabled = bool(d.get("enabled", True))
        try:
            cfg.created_at = datetime.fromisoformat(d["created_at"]) if d.get("created_at") else datetime.now()
        except Exception:
            cfg.created_at = datetime.now()
        try:
            cfg.last_run = datetime.fromisoformat(d["last_run"]) if d.get("last_run") else None
        except Exception:
            cfg.last_run = None
        cfg.run_count = int(d.get("run_count", 0))
        cfg.last_error = d.get("last_error")
        cfg.hour = int(d.get("hour", 0))
        cfg.minute = int(d.get("minute", 0))
        return cfg


class TaskScheduler:
    """简易任务调度器（v2.5 支持持久化）"""

    def __init__(self, db_path: Optional[str] = None):
        """
        Args:
            db_path: 持久化 SQLite 路径；为 None 则不启用持久化
        """
        self.tasks = {}        # task_id -> TaskConfig
        self.running = False
        self._thread = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        # v2.5 I-001 持久化相关
        self.db_path = db_path
        self._task_factories: Dict[str, Callable] = {}  # task_id -> factory(task_id) -> Callable
        self._enable_persistence = db_path is not None
        if self._enable_persistence:
            self._init_persistence_db()

    # ------------------------------------------------------------------
    # v2.5 I-001 持久化 API
    # ------------------------------------------------------------------

    def _init_persistence_db(self):
        """初始化持久化表结构"""
        if not self.db_path:
            return
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS task_state (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT,
                    last_run TEXT,
                    run_count INTEGER DEFAULT 0,
                    last_error TEXT,
                    interval_seconds INTEGER DEFAULT 0,
                    hour INTEGER DEFAULT 0,
                    minute INTEGER DEFAULT 0
                )
            """)
            conn.commit()
        except Exception as e:
            logger.warning("Scheduler persistence init failed: %s", e)
        finally:
            if conn:
                conn.close()

    def register_task_factory(self, task_id: str, factory: Callable[[str], Callable]):
        """
        注册可重建的 task factory。

        Args:
            task_id: 任务 ID
            factory: 接受 task_id 返回可调用对象的工厂函数。

        用法：
            scheduler.register_task_factory("daily_cleanup", lambda tid: cleanup_func)
            scheduler.add_daily_task("daily_cleanup", cleanup_func, 3, 0)
            # 重启后 scheduler.restore_from_db() 通过 factory 重建
        """
        with self._lock:
            self._task_factories[task_id] = factory

    def _save_task_state(self, cfg: TaskConfig):
        """将单个任务状态写入 SQLite"""
        if not self.db_path:
            return
        conn = None
        try:
            d = cfg.to_persist_dict()
            conn = sqlite3.connect(self.db_path)
            conn.execute("""
                INSERT OR REPLACE INTO task_state
                (task_id, task_type, enabled, created_at, last_run, run_count,
                 last_error, interval_seconds, hour, minute)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                d["task_id"], d["task_type"], 1 if d["enabled"] else 0,
                d["created_at"], d["last_run"], d["run_count"],
                d["last_error"], d["interval_seconds"],
                d["hour"], d["minute"],
            ))
            conn.commit()
        except Exception as e:
            logger.warning("Scheduler save state for '%s' failed: %s", cfg.task_id, e)
        finally:
            if conn:
                conn.close()

    def _delete_task_state(self, task_id: str):
        """从 SQLite 删除任务状态"""
        if not self.db_path:
            return
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            conn.execute("DELETE FROM task_state WHERE task_id = ?", (task_id,))
            conn.commit()
        except Exception as e:
            logger.warning("Scheduler delete state for '%s' failed: %s", task_id, e)
        finally:
            if conn:
                conn.close()

    def _load_all_task_states(self) -> list:
        """从 SQLite 加载所有任务状态"""
        if not self.db_path or not os.path.exists(self.db_path):
            return []
        conn = None
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.execute("""
                SELECT task_id, task_type, enabled, created_at, last_run,
                       run_count, last_error, interval_seconds, hour, minute
                FROM task_state
            """)
            rows = cursor.fetchall()
            return [
                {
                    "task_id": r[0], "task_type": r[1], "enabled": bool(r[2]),
                    "created_at": r[3], "last_run": r[4],
                    "run_count": r[5], "last_error": r[6],
                    "interval_seconds": r[7], "hour": r[8], "minute": r[9],
                }
                for r in rows
            ]
        except Exception as e:
            logger.warning("Scheduler load state failed: %s", e)
            return []
        finally:
            if conn:
                conn.close()

    def restore_from_db(self) -> int:
        """
        从 SQLite 恢复任务。要求每个 task_id 已通过 register_task_factory 注册。

        Returns:
            成功恢复的任务数
        """
        if not self.db_path:
            logger.warning("Persistence not enabled, cannot restore")
            return 0

        states = self._load_all_task_states()
        restored = 0

        with self._lock:
            for d in states:
                task_id = d["task_id"]
                factory = self._task_factories.get(task_id)
                if factory is None:
                    logger.warning("No factory registered for task '%s', skip restore", task_id)
                    continue
                try:
                    func = factory(task_id)
                    cfg = TaskConfig.from_persist_dict(d, func)
                    self.tasks[task_id] = cfg
                    restored += 1
                except Exception as e:
                    logger.warning("Restore task '%s' failed: %s", task_id, e)

        if restored:
            logger.info("Restored %d task(s) from persistence", restored)
        return restored

    # ------------------------------------------------------------------
    # 原有 API
    # ------------------------------------------------------------------

    def add_interval_task(self, task_id, func, interval_seconds, args=None, kwargs=None):
        """添加间隔任务（每隔 N 秒执行一次）"""
        with self._lock:
            self.tasks[task_id] = TaskConfig(
                task_id=task_id,
                func=func,
                task_type='interval',
                args=args,
                kwargs=kwargs,
                interval_seconds=interval_seconds,
            )
            self._save_task_state(self.tasks[task_id])
        logger.info(f"Added interval task '{task_id}' every {interval_seconds}s")

    def add_daily_task(self, task_id, func, hour, minute, args=None, kwargs=None):
        """添加每日定时任务（每天指定时刻执行）"""
        with self._lock:
            self.tasks[task_id] = TaskConfig(
                task_id=task_id,
                func=func,
                task_type='daily',
                args=args,
                kwargs=kwargs,
                hour=hour,
                minute=minute,
            )
            self._save_task_state(self.tasks[task_id])
        logger.info(f"Added daily task '{task_id}' at {hour:02d}:{minute:02d}")

    def remove_task(self, task_id):
        """移除任务"""
        with self._lock:
            if task_id in self.tasks:
                del self.tasks[task_id]
                self._delete_task_state(task_id)
                logger.info(f"Removed task '{task_id}'")
                return True
        return False

    def enable_task(self, task_id):
        """启用任务"""
        with self._lock:
            if task_id in self.tasks:
                self.tasks[task_id].enabled = True
                self._save_task_state(self.tasks[task_id])
                return True
        return False

    def disable_task(self, task_id):
        """禁用任务"""
        with self._lock:
            if task_id in self.tasks:
                self.tasks[task_id].enabled = False
                self._save_task_state(self.tasks[task_id])
                return True
        return False

    def list_tasks(self):
        """列出所有任务"""
        with self._lock:
            return [t.to_dict() for t in self.tasks.values()]

    def start(self):
        """启动调度器"""
        if self.running:
            logger.warning("Scheduler already running")
            return
        self.running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="task-scheduler")
        self._thread.start()
        logger.info("Task scheduler started")

    def stop(self):
        """停止调度器"""
        if not self.running:
            return
        self.running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Task scheduler stopped")

    def _run_loop(self):
        """调度主循环"""
        # 记录每个 interval 任务的下次执行时间
        next_run = {}
        with self._lock:
            for tid, cfg in self.tasks.items():
                if cfg.task_type == 'interval':
                    next_run[tid] = time.time()

        # 上次持久化时间（用于定期刷新 last_run 等运行时状态）
        last_persist_ts = time.time()

        while self.running and not self._stop_event.is_set():
            now = time.time()
            now_dt = datetime.now()

            with self._lock:
                tasks_snapshot = dict(self.tasks)

            for tid, cfg in tasks_snapshot.items():
                if not cfg.enabled:
                    continue

                try:
                    if cfg.task_type == 'interval':
                        # 间隔任务
                        if tid not in next_run:
                            next_run[tid] = now
                        if now >= next_run[tid]:
                            self._execute_task(cfg)
                            next_run[tid] = now + cfg.interval_seconds

                    elif cfg.task_type == 'daily':
                        # 每日任务 - 检查是否到了执行时刻（精确到分钟）
                        if (now_dt.hour == cfg.hour and
                                now_dt.minute == cfg.minute and
                                now_dt.second < 2):
                            # 避免同一分钟重复执行
                            if cfg.last_run is None or (now_dt - cfg.last_run).total_seconds() > 60:
                                self._execute_task(cfg)

                except Exception as e:
                    logger.error(f"Scheduler tick error for '{tid}': {e}")

            # 清理已删除的 interval 任务
            next_run = {k: v for k, v in next_run.items() if k in tasks_snapshot}

            # 每 30s 持久化一次运行时状态（last_run / run_count / last_error）
            if self.db_path and (now - last_persist_ts) >= 30:
                with self._lock:
                    for cfg in self.tasks.values():
                        self._save_task_state(cfg)
                last_persist_ts = now

            # 每秒检查一次
            self._stop_event.wait(timeout=1.0)

    def _execute_task(self, cfg: TaskConfig):
        """在新线程中执行任务"""
        def _wrapper():
            try:
                logger.info(f"Running task '{cfg.task_id}'")
                cfg.func(*cfg.args, **cfg.kwargs)
                cfg.last_run = datetime.now()
                cfg.run_count += 1
                cfg.last_error = None
                # 每次执行后立即持久化 last_run
                self._save_task_state(cfg)
                logger.info(f"Task '{cfg.task_id}' completed (run #{cfg.run_count})")
            except Exception as e:
                cfg.last_error = str(e)
                self._save_task_state(cfg)
                logger.error(f"Task '{cfg.task_id}' failed: {e}")

        t = threading.Thread(target=_wrapper, daemon=True, name=f"task-{cfg.task_id}")
        t.start()


# 全局调度器实例（向后兼容：无持久化）
scheduler = TaskScheduler()
