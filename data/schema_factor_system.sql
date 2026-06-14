-- 因子系统数据库 Schema v1.0
-- 创建日期: 2026-06-14
-- 关联文档: docs/因子系统-架构与边界.md
--           docs/因子系统-实操规则手册.md
--           docs/因子系统-项目落地实操指南.md
--
-- 本脚本为增量添加,不会覆盖现有表
-- 不删旧表（anomaly_events, stat_results, factor_results）

-- ============================================================
-- 1. 因子值缓存表
-- ============================================================
CREATE TABLE IF NOT EXISTS factor_value (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    factor_id TEXT NOT NULL,
    params_hash TEXT NOT NULL DEFAULT '',
    time_key TEXT NOT NULL,
    value REAL,
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(code, kline_type, factor_id, params_hash, time_key)
);

CREATE INDEX IF NOT EXISTS idx_fv_code_ktype_factor
    ON factor_value(code, kline_type, factor_id, params_hash);
CREATE INDEX IF NOT EXISTS idx_fv_time
    ON factor_value(time_key);
CREATE INDEX IF NOT EXISTS idx_fv_factor
    ON factor_value(factor_id);


-- ============================================================
-- 2. 事件日志表
-- ============================================================
CREATE TABLE IF NOT EXISTS event_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    feature_id TEXT NOT NULL,
    sub_type TEXT NOT NULL,
    direction INTEGER NOT NULL DEFAULT 0,
    params_hash TEXT NOT NULL DEFAULT '',
    params_json TEXT DEFAULT '{}',
    time_key TEXT NOT NULL,
    trigger_price REAL,
    factor_values TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(code, kline_type, feature_id, sub_type, params_hash, time_key)
);

CREATE INDEX IF NOT EXISTS idx_el_code_type_feature
    ON event_log(code, kline_type, feature_id, params_hash);
CREATE INDEX IF NOT EXISTS idx_el_time
    ON event_log(time_key);
CREATE INDEX IF NOT EXISTS idx_el_sub_type
    ON event_log(feature_id, sub_type);


-- ============================================================
-- 3. 事件评测表
-- ============================================================
CREATE TABLE IF NOT EXISTS event_evaluation (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    feature_id TEXT NOT NULL,
    sub_type TEXT NOT NULL,
    params_hash TEXT NOT NULL DEFAULT '',
    hold_period INTEGER NOT NULL,
    sample_size INTEGER,
    win_count INTEGER,
    win_rate REAL,
    avg_return REAL,
    median_return REAL,
    max_return REAL,
    min_return REAL,
    profit_loss_ratio REAL,
    event_ids_json TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    UNIQUE(code, kline_type, feature_id, sub_type, params_hash, hold_period)
);

CREATE INDEX IF NOT EXISTS idx_ee_lookup
    ON event_evaluation(code, kline_type, feature_id, sub_type, params_hash, hold_period);


-- ============================================================
-- 4. 信号订阅表
-- ============================================================
CREATE TABLE IF NOT EXISTS signal_subscription (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    feature_id TEXT NOT NULL,
    sub_type TEXT DEFAULT '',
    params_json TEXT NOT NULL DEFAULT '{}',
    params_hash TEXT NOT NULL DEFAULT '',
    direction TEXT NOT NULL DEFAULT 'both',
    alert_enabled INTEGER NOT NULL DEFAULT 1,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_ss_code
    ON signal_subscription(code, kline_type);
CREATE INDEX IF NOT EXISTS idx_ss_feature
    ON signal_subscription(feature_id);


-- ============================================================
-- 5. 预计算任务队列表（用于异步计算跟踪）
-- ============================================================
CREATE TABLE IF NOT EXISTS precompute_task (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT UNIQUE NOT NULL,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    task_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    progress INTEGER DEFAULT 0,
    total INTEGER DEFAULT 0,
    detail TEXT,
    error TEXT,
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_pt_status
    ON precompute_task(status, created_at);
CREATE INDEX IF NOT EXISTS idx_pt_code
    ON precompute_task(code, kline_type);
