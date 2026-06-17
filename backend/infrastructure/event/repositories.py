"""
事件日历仓储实现（v3.0 DDD infrastructure/event/repositories.py）

持久化 event_calendar（财报/停牌/重组/解禁/龙虎榜/新闻等事件）。
为后续事件过滤引擎提供数据基础。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional


class SQLiteEventCalendarRepository:
    """SQLite 事件日历仓储"""

    def __init__(self, db_path: str = "data/events.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS event_calendar (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    disclosure_date TEXT,
                    end_date TEXT,
                    title TEXT,
                    detail TEXT,
                    source TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(code, event_type, event_date)
                );
                CREATE INDEX IF NOT EXISTS idx_event_calendar_code_type
                    ON event_calendar(code, event_type);
                CREATE INDEX IF NOT EXISTS idx_event_calendar_date
                    ON event_calendar(event_date);
            """)
            conn.commit()

    def save_event(self, event: Dict) -> int:
        """保存事件（幂等：UNIQUE 约束防止重复）"""
        with sqlite3.connect(self.db_path) as conn:
            try:
                cur = conn.execute(
                    """INSERT OR REPLACE INTO event_calendar
                       (code, event_type, event_date, disclosure_date, end_date, title, detail, source)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (
                        event.get("code", ""),
                        event.get("event_type", ""),
                        event.get("event_date", ""),
                        event.get("disclosure_date"),
                        event.get("end_date"),
                        event.get("title"),
                        json.dumps(event.get("detail", {}), ensure_ascii=False),
                        event.get("source", "manual"),
                    ),
                )
                conn.commit()
                return cur.lastrowid or 0
            except sqlite3.IntegrityError:
                return 0

    def get_events(
        self,
        code: Optional[str] = None,
        event_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict]:
        """查询事件"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            query = "SELECT * FROM event_calendar WHERE 1=1"
            params: list = []

            if code:
                query += " AND code=?"
                params.append(code)
            if event_type:
                query += " AND event_type=?"
                params.append(event_type)
            if start_date:
                query += " AND event_date>=?"
                params.append(start_date)
            if end_date:
                query += " AND event_date<=?"
                params.append(end_date)

            query += " ORDER BY event_date DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()

        return [
            {
                "id": r["id"],
                "code": r["code"],
                "event_type": r["event_type"],
                "event_date": r["event_date"],
                "disclosure_date": r["disclosure_date"],
                "end_date": r["end_date"],
                "title": r["title"],
                "detail": json.loads(r["detail"] or "{}"),
                "source": r["source"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def has_event(
        self,
        code: str,
        event_type: str,
        event_date: str,
    ) -> bool:
        """检查某事件是否存在"""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM event_calendar WHERE code=? AND event_type=? AND event_date=?",
                (code, event_type, event_date),
            ).fetchone()
        return row is not None

    def get_events_in_range(
        self,
        code: str,
        event_date: str,
        buffer_days: int = 3,
        event_types: Optional[List[str]] = None,
    ) -> List[Dict]:
        """获取某日前后 N 天内的事件"""
        from datetime import datetime, timedelta

        try:
            dt = datetime.strptime(event_date[:10], "%Y-%m-%d")
        except ValueError:
            return []

        start = (dt - timedelta(days=buffer_days)).strftime("%Y-%m-%d")
        end = (dt + timedelta(days=buffer_days)).strftime("%Y-%m-%d")

        events = self.get_events(
            code=code,
            start_date=start,
            end_date=end,
            limit=50,
        )

        if event_types:
            events = [e for e in events if e["event_type"] in event_types]

        return events
