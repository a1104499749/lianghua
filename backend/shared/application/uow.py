"""
Unit of Work 协议（v2 DDD shared/application/uow.py）

v2 plan §2.3: 跨领域事务边界由 application service 持有 UoW。
本地化部署 + SQLite 单文件 DB，事务边界简单（单连接 BEGIN/COMMIT/ROLLBACK）。
"""
from __future__ import annotations

from typing import Protocol, Optional, Callable, TypeVar, Any

T = TypeVar("T")


class UnitOfWork(Protocol):
    """工作单元协议（事务边界）"""

    def __enter__(self) -> "UnitOfWork":
        """开启事务"""
        ...

    def __exit__(self, exc_type, _exc_val, _exc_tb) -> None:
        """提交或回滚事务（exc_type 非 None 时回滚）"""
        ...

    def commit(self) -> None:
        """提交事务"""
        ...

    def rollback(self) -> None:
        """回滚事务"""
        ...


class SQLiteUnitOfWork:
    """SQLite 工作单元实现（单连接事务）"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[Any] = None

    def __enter__(self) -> "SQLiteUnitOfWork":
        import sqlite3
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute("BEGIN")
        return self

    def __exit__(self, exc_type, _exc_val, _exc_tb) -> None:
        if self._conn is None:
            return
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
            self._conn = None

    def commit(self) -> None:
        if self._conn is not None:
            self._conn.commit()

    def rollback(self) -> None:
        if self._conn is not None:
            self._conn.rollback()

    @property
    def connection(self):
        """暴露底层连接（repository 使用）"""
        return self._conn
