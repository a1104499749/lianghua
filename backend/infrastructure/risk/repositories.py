"""
risk 仓储实现（v2.7 DDD infrastructure/risk/repositories.py）

实现 domains/risk/repositories.py 的 2 个 Protocol：
- RiskProfileRepository: 风控配置持久化
- PositionTrackingRepository: 风控持仓追踪（可选）

risk 上下文通常运行时计算，仓储仅用于配置持久化。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Optional

from domains.risk.entities import RiskProfile


class InMemoryRiskProfileRepository:
    """内存风控配置仓储（测试用）"""

    def __init__(self):
        self._profile: Optional[RiskProfile] = None

    def save(self, profile: RiskProfile) -> None:
        self._profile = profile

    def load(self) -> Optional[RiskProfile]:
        return self._profile


class InMemoryPositionTrackingRepository:
    """内存持仓追踪仓储（测试用）"""

    def __init__(self):
        self._positions: dict = {}

    def save_positions(self, positions: dict) -> None:
        self._positions = positions

    def load_positions(self) -> dict:
        return self._positions


class SQLiteRiskProfileRepository:
    """SQLite 风控配置仓储"""

    def __init__(self, db_path: str = "data/risk.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS risk_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT NOT NULL,
                    updated_at TEXT DEFAULT (datetime('now'))
                );
            """)
            conn.commit()

    def save(self, profile: RiskProfile) -> None:
        payload = json.dumps(profile.to_dict(), ensure_ascii=False, default=str)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO risk_profile (id, payload) VALUES (1, ?)",
                (payload,),
            )
            conn.commit()

    def load(self) -> Optional[RiskProfile]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT payload FROM risk_profile WHERE id=1"
            ).fetchone()
        if row is None:
            return None
        return _dict_to_risk_profile(json.loads(row["payload"]))


def _dict_to_risk_profile(d: dict) -> RiskProfile:
    """反序列化 dict → RiskProfile"""
    from domains.risk.entities import (
        StopLossRule, TakeProfitRule, PositionSizeRule,
        DrawdownRule, ConcentrationRule,
        StopLossType, TakeProfitType, PositionSizerType,
    )
    sl = d.get("stop_loss", {})
    tp = d.get("take_profit", {})
    ps = d.get("position_size", {})
    dd = d.get("drawdown", {})
    cc = d.get("concentration", {})
    return RiskProfile(
        stop_loss=StopLossRule(
            type=StopLossType(sl.get("type", "fixed")),
            pct=sl.get("pct", 0.05),
            trailing_pct=sl.get("trailing_pct", 0.03),
            atr_multiplier=sl.get("atr_multiplier", 2.0),
            time_stop_days=sl.get("time_stop_days", 10),
        ),
        take_profit=TakeProfitRule(
            type=TakeProfitType(tp.get("type", "fixed")),
            pct=tp.get("pct", 0.10),
            trailing_pct=tp.get("trailing_pct", 0.05),
            partial_levels=tp.get("partial_levels", [0.05, 0.10, 0.15]),
            partial_pcts=tp.get("partial_pcts", [0.3, 0.3, 0.4]),
        ),
        position_size=PositionSizeRule(
            type=PositionSizerType(ps.get("type", "fixed")),
            fixed_pct=ps.get("fixed_pct", 0.10),
            kelly_fraction=ps.get("kelly_fraction", 0.5),
            volatility_target=ps.get("volatility_target", 0.02),
            max_position_pct=ps.get("max_position_pct", 0.20),
        ),
        drawdown=DrawdownRule(
            max_drawdown_pct=dd.get("max_drawdown_pct", 0.15),
            consecutive_loss_limit=dd.get("consecutive_loss_limit", 3),
            cooldown_days=dd.get("cooldown_days", 5),
        ),
        concentration=ConcentrationRule(
            max_single_position=cc.get("max_single_position", 0.30),
            max_sector_exposure=cc.get("max_sector_exposure", 0.50),
            max_correlation=cc.get("max_correlation", 0.80),
        ),
        include_slippage=d.get("include_slippage", True),
        slippage_pct=d.get("slippage_pct", 0.001),
        stop_loss_enabled=d.get("stop_loss_enabled", True),
        take_profit_enabled=d.get("take_profit_enabled", True),
    )
