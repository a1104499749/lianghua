"""
路径常量（v2 DDD config/paths.py）

集中管理项目内所有路径常量，避免硬编码。
所有路径相对于项目根目录（backend/ 的父目录）。
"""
from __future__ import annotations

import os
from pathlib import Path

# 项目根目录（backend/ 的父目录）
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent

# 后端根目录
BACKEND_ROOT: Path = PROJECT_ROOT / "backend"

# 数据目录
DATA_DIR: Path = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# SQLite 数据库
SQLITE_PATH: Path = DATA_DIR / "quant_cache.db"
ALERT_DB_PATH: Path = DATA_DIR / "alerts.db"
STRATEGY_DB_PATH: Path = DATA_DIR / "strategy.db"
BACKTEST_DB_PATH: Path = DATA_DIR / "backtests.db"
PORTFOLIO_DB_PATH: Path = DATA_DIR / "portfolio.db"
RISK_DB_PATH: Path = DATA_DIR / "risk.db"
REPORT_DB_PATH: Path = DATA_DIR / "reports.db"

# DuckDB（OLAP）
DUCKDB_PATH: Path = DATA_DIR / "quant.duckdb"

# K 线缓存
KLINE_CACHE_DIR: Path = DATA_DIR / "kline_cache"
KLINE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# diskcache
DISKCACHE_DIR: Path = DATA_DIR / "diskcache"
DISKCACHE_DIR.mkdir(parents=True, exist_ok=True)

# 报告导出
REPORTS_EXPORT_DIR: Path = DATA_DIR / "reports_export"
REPORTS_EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# 日志
LOGS_DIR: Path = PROJECT_ROOT / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# 前端静态资源
FRONTEND_STATIC_DIR: Path = BACKEND_ROOT / "web" / "static" / "react"

# 配置文件
ENV_FILE: Path = PROJECT_ROOT / ".env"


def ensure_dirs() -> None:
    """确保所有关键目录存在（启动时调用）"""
    for d in [DATA_DIR, KLINE_CACHE_DIR, DISKCACHE_DIR, REPORTS_EXPORT_DIR, LOGS_DIR]:
        d.mkdir(parents=True, exist_ok=True)
