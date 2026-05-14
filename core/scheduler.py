"""
简易任务调度器
基于 threading + time 实现，无额外依赖
支持间隔任务和每日定时任务
"""
import threading
import time
import logging
from datetime import datetime, timedelta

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


class TaskScheduler:
    """简易任务调度器"""

    def __init__(self):
        self.tasks = {}        # task_id -> TaskConfig
        self.running = False
        self._thread = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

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
        logger.info(f"Added daily task '{task_id}' at {hour:02d}:{minute:02d}")

    def remove_task(self, task_id):
        """移除任务"""
        with self._lock:
            if task_id in self.tasks:
                del self.tasks[task_id]
                logger.info(f"Removed task '{task_id}'")
                return True
        return False

    def enable_task(self, task_id):
        """启用任务"""
        with self._lock:
            if task_id in self.tasks:
                self.tasks[task_id].enabled = True
                return True
        return False

    def disable_task(self, task_id):
        """禁用任务"""
        with self._lock:
            if task_id in self.tasks:
                self.tasks[task_id].enabled = False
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
                logger.info(f"Task '{cfg.task_id}' completed (run #{cfg.run_count})")
            except Exception as e:
                cfg.last_error = str(e)
                logger.error(f"Task '{cfg.task_id}' failed: {e}")

        t = threading.Thread(target=_wrapper, daemon=True, name=f"task-{cfg.task_id}")
        t.start()


# 全局调度器实例
scheduler = TaskScheduler()
