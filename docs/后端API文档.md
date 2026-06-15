# 量化分析平台 - 后端 API 文档

> 基于 Flask + Flask-Sock 构建的量化分析平台后端接口文档。  
> 后端通过富途 OpenAPI 获取行情、财务数据，提供 K 线分析、回测、异常检测、因子分析、风控、预警等完整功能。

---

## 1. 项目概览

### 1.1 目录结构

```
lianghua/
├── backend/           # 所有后端代码
│   ├── config.py      # 全局配置（股票列表、富途连接、数据库路径等）
│   ├── alerts/        # 预警引擎（AlertEngine、AlertEvaluator）
│   ├── core/          # 核心业务逻辑（Futu客户端、数据缓存、回测引擎、调度器等）
│   ├── detectors/     # 异常检测（AnomalyDetector）、行业分析（IndustryAnalyzer）
│   ├── factors/       # 因子分析框架（技术因子、IC分析、分层回测、多因子选股）
│   ├── risk/          # 风险管理（RiskConfig、RiskManager）
│   ├── strategies/    # 策略模块（MA均线交叉、MACD、RSI、策略优化器等）
│   └── web/           # Flask Web 层
│       ├── app.py     # 主应用（路由 + 蓝图注册）
│       ├── ws.py      # WebSocket
│       ├── api/       # 8 个 API 蓝图
│       │   ├── stats.py          # 统计分析
│       │   ├── data_ops.py       # 数据操作（批量获取、回测）
│       │   ├── risk.py           # 风控管理
│       │   ├── alerts.py         # 预警规则 CRUD
│       │   ├── factors.py        # 因子分析
│       │   ├── trade_records.py  # 交易记录
│       │   ├── finance.py        # 财务数据
│       │   └── indicators.py     # 技术指标
│       ├── frontend/  # React + Vite 前端源码
│       ├── static/    # 静态文件（Vanilla JS + React 构建产物）
│       └── templates/ # Jinja 模板
├── data/              # 数据文件（SQLite、stocks.json）
├── tests/             # 测试
├── docs/              # 文档
├── start.py           # 统一启动脚本
└── start.bat          # Windows 启动脚本
```

### 1.2 技术栈

| 组件 | 技术 |
|------|------|
| Web 框架 | Flask |
| WebSocket | flask_sock |
| 行情数据源 | 富途 OpenAPI (futu-api) |
| 数据存储 | SQLite + JSON 文件 |
| 前端（原版） | Vanilla JS + Lightweight Charts |
| 前端（新版） | React + Vite + TailwindCSS |

---

## 2. 启动方式

### 2.1 启动命令

| 命令 | 说明 |
|------|------|
| `python start.py` | 生产模式（仅 Flask 服务） |
| `python start.py --dev` | 开发模式（Flask + Vite 热更新） |
| `python start.py --port 8080` | 自定义端口 |
| `start.bat` | Windows 双击启动 |

### 2.2 双前端架构

| 路径 | 说明 |
|------|------|
| `/` | 原版 Vanilla JS 前端 |
| `/react/` | React 新版前端（渐进式迁移中） |

> 开发模式下，Vite 开发服务器会自动将 `/api/*` 和 `/ws` 请求代理到 Flask 后端。

---

## 3. WebSocket

### 3.1 连接方式

```
ws://<host>:<port>/ws
```

基于 `flask_sock` 实现，客户端连接后服务端保持长连接。客户端可发送 `{"type": "ping"}` 心跳，服务端回复 `{"type": "pong"}`。连接超时时间 30 秒。

### 3.2 消息类型

#### 3.2.1 `progress` - 任务进度

在数据获取、回测等长时间任务中推送实时进度。

```json
{
  "type": "progress",
  "task_id": "backtest",          // 任务标识: backtest, data_fetch, data_sync, anomaly_detect, backtest_all
  "progress": 50,                 // 进度百分比 0-100
  "current": 5,                   // 当前处理数量
  "total": 10,                    // 总数量
  "status": "running",            // 状态: running | done | error
  "detail": "正在回测 SH.601138..." // 详细描述
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `type` | string | 固定为 `"progress"` |
| `task_id` | string | 任务标识 |
| `progress` | number | 进度百分比 0-100 |
| `current` | number | 当前处理条目数 |
| `total` | number | 总条目数 |
| `status` | string | `running` / `done` / `error` |
| `detail` | string | 当前进度详情文本 |

#### 3.2.2 `anomaly` - 异常事件

当异常检测发现异常时实时推送。

```json
{
  "type": "anomaly",
  "code": "SH.601138",
  "data": {
    "time": "2024-06-15 10:30:00",
    "type": "volume_spike",
    "description": "成交量异常放大"
  }
}
```

#### 3.2.3 `backtest_result` - 回测结果

回测完成后推送结果。

```json
{
  "type": "backtest_result",
  "code": "SH.601138",
  "data": {
    "strategy": "ma_cross",
    "total_trades": 15,
    "win_rate": 0.6,
    "total_return": 0.25,
    "max_drawdown": 0.08,
    "sharpe_ratio": 1.5
  }
}
```

#### 3.2.4 `alert` - 预警触发

预警规则触发时推送通知。

```json
{
  "type": "alert",
  "code": "SH.601138",
  "rule_name": "价格突破",
  "rule_id": "rule_001",
  "trigger_data": { "price": 25.5, "threshold": 25.0 },
  "trigger_time": "2024-06-15 14:30:00"
}
```

---

## 4. API 接口列表

> **股票代码格式**: 市场前缀 + 代码，如 `SH.601138`（上海）、`SZ.002594`（深圳）、`HK.00700`（港股）、`US.AAPL`（美股）。

---

### 4.1 股票与 K 线

来源: `app.py` 直接路由

---

#### `GET /api/stocks`

获取股票列表（从 `stocks.json` 动态加载）。

**参数**: 无

**响应**:
```json
{
  "stocks": {
    "工商银行": { "a_share": "SH.601398", "code": "SH.601398" },
    "比亚迪":   { "a_share": "SZ.002594", "code": "SZ.002594" }
  }
}
```

---

#### `GET /api/kline/<code>`

获取 K 线数据（优先查缓存，缓存未命中则从富途 API 获取并写入缓存）。

**路径参数**:

| 参数 | 类型 | 说明 |
|------|------|------|
| `code` | string | 股票代码，如 `SH.601138` |

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | `day` | K 线类型: `1m`, `5m`, `15m`, `30m`, `60m`, `day`, `week`, `month` |
| `start` | string | 180天前 | 起始日期 `YYYY-MM-DD` |
| `end` | string | 今天 | 结束日期 `YYYY-MM-DD` |

**响应**:
```json
{
  "code": "SH.601138",
  "type": "day",
  "data": [
    {
      "time_key": "2024-06-01 00:00:00",
      "open": 5.20,
      "high": 5.35,
      "low": 5.18,
      "close": 5.30,
      "volume": 12345678,
      "turnover": 65432100.0,
      "change_rate": 1.25,
      "turnover_rate": 0.35
    }
  ],
  "source": "cache"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | string | 股票代码 |
| `type` | string | K 线周期 |
| `data` | array | K 线数据记录数组 |
| `source` | string | 数据来源: `"cache"` 或 `"api"` |

---

#### `GET /api/kline/<code>/with_ma`

获取带均线指标的 K 线数据。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | `day` | K 线类型 |
| `ma_type` | string | `EMA` | 均线类型: `EMA` 或 `SMA` |
| `periods` | string | `10,20,30,60` | 逗号分隔的均线周期 |
| `time_range` | string | `1y` | 时间范围: `30d`, `90d`, `1y`, `3y`, `5y`, `10y` |
| `start_date` | string | 由 time_range 推算 | 自定义起始日期（覆盖 `time_range`） |
| `end_date` | string | 当前日期 | 自定义结束日期（覆盖 `time_range`） |

**响应**:
```json
{
  "code": "SH.601138",
  "type": "day",
  "ma_type": "EMA",
  "periods": [10, 20, 30, 60],
  "data": [
    {
      "time_key": "2024-06-01 00:00:00",
      "open": 5.20,
      "high": 5.35,
      "low": 5.18,
      "close": 5.30,
      "volume": 12345678,
      "EMA_10": 5.25,
      "EMA_20": 5.22,
      "EMA_30": 5.18,
      "EMA_60": 5.10
    }
  ]
}
```

---

### 4.2 回测

来源: `app.py` 直接路由

---

#### `GET /api/backtest/<code>`

运行策略回测。回测过程中会通过 WebSocket 实时推送进度。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy` | string | `ma_cross` | 策略: `ma_cross`（均线交叉）, `multi_ma`（多周期MA） |
| `type` | string | `day` | K 线类型 |
| `fast` | int | `10` | 快线周期 |
| `slow` | int | `30` | 慢线周期 |
| `ma_type` | string | `EMA` | 均线类型 |
| `start` | string | `2020-01-01` | 回测起始日期 |
| `end` | string | 今天 | 回测结束日期 |

**响应（ma_cross 策略）**:
```json
{
  "strategy": "ma_cross",
  "code": "SH.601138",
  "total_trades": 15,
  "win_trades": 9,
  "win_rate": 0.6,
  "total_return": 0.25,
  "max_drawdown": 0.08,
  "sharpe_ratio": 1.5,
  "trades": []
}
```

**响应（multi_ma 策略）**:
```json
{
  "strategy": "multi_ma",
  "code": "SH.601138",
  "results": []
}
```

**错误响应**:
```json
{"error": "No data. Please fetch kline data first."}
{"error": "Unknown strategy: xxx"}
```

---

#### `GET /api/optimize/<code>`

策略参数优化（网格搜索最优参数组合）。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy` | string | `ma_cross` | 策略: `ma_cross`, `volume` |
| `type` | string | `day` | K 线类型 |
| `metric` | string | `custom` | 优化目标指标 |
| `start` | string | `2020-01-01` | 起始日期 |
| `end` | string | 今天 | 结束日期 |

**响应**:
```json
{
  "best_params": { "fast": 5, "slow": 20 },
  "best_result": {
    "total_trades": 20,
    "win_rate": 0.65,
    "total_return": 0.30,
    "max_drawdown": 0.06,
    "sharpe_ratio": 1.8
  },
  "all_results": []
}
```

---

### 4.3 异常检测

来源: `app.py` 直接路由

---

#### `GET /api/anomaly/<code>`

对指定股票执行异常检测（量能异常、价格异动等）。检测到的异常会通过 WebSocket 逐条推送。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | `day` | K 线类型 |
| `vol_mult` | float | `3.0` | 量能倍数阈值 |
| `price_thresh` | float | `0.05` | 价格变动阈值（5%） |

**响应**:
```json
{
  "code": "SH.601138",
  "type": "day",
  "anomalies": [
    {
      "time": "2024-06-10 00:00:00",
      "type": "volume_spike",
      "description": "成交量异常放大 3.5 倍",
      "volume_ratio": 3.5
    }
  ],
  "count": 5
}
```

---

#### `GET /api/anomaly_detail/<code>`

获取异常事件详情（含前后上下文数据）。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `time` | string | 空 | 异常事件时间（用于匹配） |
| `type` | string | `day` | K 线类型 |

**响应**: 返回异常事件及其上下文 K 线和资金流数据:
```json
{
  "anomaly": {},
  "context_kline": [],
  "context_capital": []
}
```

**错误响应**: `{"error": "No data"}` 或 `{"error": "Anomaly not found"}`

---

### 4.4 行业联动

来源: `app.py` 直接路由

---

#### `GET /api/industry/<code>`

获取股票的行业板块信息及同板块成分股列表（最多 20 只）。

**路径参数**: `code` - 股票代码

**响应**:
```json
{
  "code": "SH.601138",
  "plates": [
    { "plate_code": "BK0001", "plate_name": "银行" }
  ],
  "plate_code": "BK0001",
  "plate_name": "银行",
  "stock_count": 42,
  "stocks": [
    { "stock_code": "SH.601398", "stock_name": "工商银行" }
  ]
}
```

---

#### `GET /api/industry/<code>/analysis`

运行龙头/跟随分析和板块放量对比。需要目标股票及成分股均有 K 线缓存数据。

**路径参数**: `code` - 股票代码

**响应**:
```json
{
  "code": "SH.601138",
  "plate_code": "BK0001",
  "plate_name": "银行",
  "leader_analysis": {
    "leader": "SH.601398",
    "correlation": 0.85,
    "lag_days": 1
  },
  "volume_comparison": {},
  "analyzed_members": ["SH.601398", "SH.601288"]
}
```

**错误响应**: `{"error": "未找到板块信息，请先获取板块数据"}` 或 `{"error": "成分股无K线数据，请先批量获取数据"}`

---

#### `GET /api/industry/<code>/volume`

板块放量对比（快速接口，取前 10 只成分股）。

**路径参数**: `code` - 股票代码

**响应**: 返回目标股票与板块内其他股票的成交量对比数据。

**错误响应**: `{"error": "无板块数据"}` 或 `{"error": "无K线数据"}`

---

### 4.5 多周期分析

来源: `app.py` 直接路由

---

#### `GET /api/multi_period/<code>`

多周期联合分析（综合日线、周线、月线等多周期趋势判断）。

**路径参数**: `code` - 股票代码

**响应**: 由 `MultiPeriodAnalyzer` 返回的多周期分析结果。

**错误响应**: `{"error": "multi_period module not available yet"}`

---

### 4.6 资金流

来源: `app.py` 直接路由

---

#### `GET /api/capital_flow/<code>`

获取资金流数据（优先查缓存）。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `period` | string | `DAY` | 周期: `DAY`, `WEEK`, `MONTH` |
| `start` | string | 90天前 | 起始日期 |
| `end` | string | 今天 | 结束日期 |

**响应**:
```json
{
  "code": "SH.601138",
  "data": [
    {
      "time_key": "2024-06-01",
      "super_in": 1234567.0,
      "super_out": 987654.0,
      "big_in": 567890.0,
      "big_out": 456789.0,
      "medium_in": 234567.0,
      "medium_out": 198765.0,
      "small_in": 123456.0,
      "small_out": 145678.0
    }
  ],
  "source": "cache"
}
```

---

### 4.7 数据统计 (stats_bp)

来源: `web/api/stats.py`  
响应格式: `{code: 0, data: ..., message: "success"}` 成功 / `{code: xxx, message: "..."}` 失败

---

#### `GET /api/stats/<code>`

获取股票量价统计。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `granularity` / `kline_type` | string | `K_DAY` | K 线粒度 |
| `start` | string | 无 | 起始日期 |
| `end` | string | 无 | 结束日期 |

**响应**:
```json
{"code": 0, "data": { "price_stats": {}, "volume_stats": {} }}
```

---

#### `GET /api/stats/<code>/intraday`

获取分时统计。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `granularity` | string | `K_1M` | 分时粒度 |
| `date` | string | 无 | 指定日期 |

**响应**: `{"code": 0, "data": {}}`

---

#### `POST /api/stats/<code>/custom`

自定义时段统计。

**请求体 (JSON)**:
```json
{
  "kline_type": "K_DAY",
  "start": "2024-01-01",
  "end": "2024-06-01",
  "dimension": "both"
}
```

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `kline_type` | string | `K_DAY` | K 线粒度 |
| `start` | string | 无 | 起始日期 |
| `end` | string | 无 | 结束日期 |
| `dimension` | string | `both` | 统计维度: `price`, `volume`, `both` |

**响应**: `{"code": 0, "data": {}}`

---

#### `GET /api/stats/<code>/granularity`

按粒度获取统计数据（支持多粒度切换）。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `granularity` | string | `K_DAY` | 有效值: `K_1M`, `K_5M`, `K_30M`, `K_60M`, `K_DAY`, `K_WEEK`, `K_MON` |
| `start` | string | 无 | 起始日期 |
| `end` | string | 无 | 结束日期 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "granularity": "K_DAY",
    "records": [
      {
        "time_key": "2024-06-01 00:00:00",
        "open": 5.20, "high": 5.35, "low": 5.18, "close": 5.30,
        "volume": 12345678, "turnover": 65432100.0,
        "change_rate": 1.25, "turnover_rate": 0.35
      }
    ],
    "count": 120
  }
}
```

---

#### `GET /api/annotations/<code>`

获取股票的统计标注。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | 无 | 标注类型过滤 |

**响应**:
```json
{"code": 0, "annotations": [{ "id": 1, "type": "marker", "time_key": "2024-06-15", "label": "放量突破", "description": "...", "color": "#f59e0b" }]}
```

---

#### `POST /api/annotations/<code>`

添加统计标注。

**请求体 (JSON)**:
```json
{
  "type": "marker",
  "date": "2024-06-01",
  "label": "突破信号",
  "note": "价格突破20日均线",
  "color": "#f59e0b",
  "data": {}
}
```

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | `marker` | 标注类型 |
| `date` / `time_key` | string | `""` | 标注时间 |
| `label` | string | `""` | 标注标签 |
| `note` / `description` | string | `""` | 标注描述 |
| `color` | string | `#f59e0b` | 标注颜色 |
| `data` | object | `{}` | 附加数据对象 |

**响应**: `{"code": 0, "data": { "id": 1 }}`

---

#### `DELETE /api/annotations/<code>/<ann_id>`

删除标注。

**路径参数**: `code` - 股票代码, `ann_id` - 标注 ID (int)

**响应**: `{"code": 0}`

---

#### `GET /api/data_summary`

获取数据概览（各股票数据覆盖情况）。

**响应**: `{"code": 0, "data": {}}`

---

#### `GET /api/fetch_log`

获取数据获取记录日志。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 无 | 股票代码过滤 |
| `limit` | int | `50` | 返回条数 |

**响应**:
```json
{"code": 0, "data": [{ "code": "SH.601138", "kline_type": "K_DAY", "count": 500, "status": "success", "fetch_time": "2024-06-15 10:00:00" }]}
```

---

### 4.8 数据操作 (data_ops_bp)

来源: `web/api/data_ops.py`  
响应格式: `{code: 0, data: ..., message: "success"}` 成功 / `{code: xxx, message: "..."}` 失败

---

#### `POST /api/fetch_stock`

获取单只股票的多周期 K 线数据。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "kline_types": ["K_DAY", "K_WEEK"],
  "start": "2023-06-01",
  "end": "2024-06-01"
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | string | 是 | - | 股票代码 |
| `kline_types` | string[] | 否 | `KLINE_TYPE_PRIORITY` | K 线类型列表 |
| `start` | string | 否 | 一年前 | 起始日期 |
| `end` | string | 否 | 今天 | 结束日期 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "K_DAY": { "count": 245, "status": "success" },
    "K_WEEK": { "count": 52, "status": "success" }
  }
}
```

---

#### `POST /api/fetch_all`

一键获取所有预设股票数据。异步执行，按优先级获取（日线 -> 周线 -> 月线 -> 分钟线从大到小）。进度通过 WebSocket 推送。

**请求体 (JSON)**:
```json
{
  "kline_types": ["K_DAY", "K_WEEK", "K_MON"],
  "start": "2023-06-01",
  "end": "2024-06-01"
}
```

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `kline_types` | string[] | `KLINE_TYPE_PRIORITY` | K 线类型列表（按优先级排序） |
| `start` | string | 一年前 | 起始日期 |
| `end` | string | 今天 | 结束日期 |

**响应**（立即返回，任务异步执行）:
```json
{
  "code": 0,
  "message": "Fetch started",
  "total": 10,
  "kline_types": ["K_DAY", "K_WEEK", "K_MON"]
}
```

**错误响应**: `{"code": 4002, "message": "Fetch task already running"}`

---

#### `GET /api/fetch_status`

获取批量数据获取任务的实时状态。

**响应**:
```json
{
  "code": 0,
  "data": {
    "running": true,
    "progress": 15,
    "total": 80,
    "current": "SH.601138 (日线)",
    "errors": []
  }
}
```

---

#### `POST /api/backtest_all`

一键回测所有预设股票。异步执行，进度通过 WebSocket 推送。

**请求体 (JSON)**:
```json
{
  "strategy": "ma_cross",
  "kline_type": "K_DAY",
  "params": { "short_window": 5, "long_window": 20 }
}
```

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `strategy` | string | `ma_cross` | 策略名称 |
| `kline_type` | string | `K_DAY` | K 线类型 |
| `params` | object | `{short_window: 5, long_window: 20}` | 策略参数 |

**响应**（立即返回）:
```json
{
  "code": 0,
  "message": "Backtest started",
  "total": 10,
  "strategy": "ma_cross"
}
```

**错误响应**: `{"code": 4002, "message": "Backtest task already running"}`

---

#### `GET /api/backtest_status`

获取批量回测任务的实时状态。

**响应**:
```json
{
  "code": 0,
  "data": {
    "running": true,
    "progress": 5,
    "total": 10,
    "current": "SH.601138",
    "errors": []
  }
}
```

---

#### `GET /api/backtest_results`

获取回测结果列表。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 无 | 股票代码过滤 |
| `strategy` | string | 无 | 策略名称过滤 |

**响应**:
```json
{
  "code": 0,
  "data": [
    {
      "strategy": "ma_cross",
      "code": "SH.601138",
      "kline_type": "day",
      "total_trades": 25,
      "win_rate": 0.6,
      "total_return": 0.15,
      "max_drawdown": 0.08,
      "sharpe_ratio": 1.2,
      "params": "..."
    }
  ]
}
```

---

#### `GET /api/kline_types`

获取系统支持的 K 线类型列表。

**响应**:
```json
{
  "code": 0,
  "data": {
    "all_types": ["K_1M", "K_5M", "K_15M", "K_30M", "K_60M", "K_DAY", "K_WEEK", "K_MON"],
    "common_types": ["K_DAY", "K_WEEK"],
    "priority_types": ["K_DAY", "K_WEEK"],
    "type_map": { "1m": "K_1M", "5m": "K_5M", "day": "K_DAY" }
  }
}
```

---

#### `GET /api/search_stocks`

通过富途 API 搜索股票（按市场优先级排序: SH > SZ > HK > US）。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `q` | string | 空 | 搜索关键词（代码或名称） |

**响应**:
```json
{
  "code": 0,
  "data": [
    { "code": "SH.601138", "name": "工商银行", "market": "SH", "last_price": 5.30, "source": "futu" }
  ]
}
```

> 最多返回 20 条结果。

---

#### `GET /api/data_stats/<code>`

获取指定股票各 K 线类型的数据统计（数据条数、最新/最早日期等）。

**响应**:
```json
{
  "code": 0,
  "data": {
    "K_DAY": { "count": 500, "latest": "2024-06-01", "earliest": "2022-01-01" },
    "K_1M": { "count": 12000, "latest": "2024-06-15", "earliest": "2024-01-01" }
  }
}
```

---

#### `DELETE /api/stocks/<code>`

删除股票及其所有相关数据（K 线、回测结果、财务数据等），同时从 `stocks.json` 配置中移除。

**响应**:
```json
{
  "code": 0,
  "message": "股票 SH.601138 及其所有数据已删除",
  "deleted": { "kline": 500, "backtest": 10, "finance": 30 }
}
```

---

### 4.9 风险管理 (risk_bp)

来源: `web/api/risk.py`  
响应格式: `{code: 0, data: ...}` 成功 / `{code: <错误码>, error: ...}` 失败

---

#### `GET /api/risk/config`

获取当前风控配置。

**响应**:
```json
{
  "code": 0,
  "data": {
    "stop_loss_enabled": true,
    "stop_loss_type": "fixed",
    "stop_loss_pct": 0.05,
    "trailing_pct": 0.03,
    "atr_multiplier": 2.0,
    "time_stop_days": 10,

    "take_profit_enabled": true,
    "take_profit_type": "fixed",
    "take_profit_pct": 0.10,
    "trailing_profit_pct": 0.05,
    "partial_levels": [],
    "partial_pcts": [],

    "position_sizer_type": "fixed",
    "fixed_position_pct": 0.10,
    "kelly_fraction": 0.25,
    "volatility_target": 0.02,

    "max_drawdown_pct": 0.15,
    "consecutive_loss_limit": 5,
    "cooldown_days": 3,

    "max_single_position": 0.30,
    "max_sector_exposure": 0.50,
    "max_correlation": 0.70,

    "include_slippage": true,
    "slippage_pct": 0.001
  }
}
```

**配置字段说明**:

| 字段 | 类型 | 说明 |
|------|------|------|
| `stop_loss_enabled` | bool | 是否启用止损 |
| `stop_loss_type` | string | 止损类型: `fixed`（固定）, `trailing`（移动）, `atr`（ATR） |
| `stop_loss_pct` | float | 固定止损百分比 |
| `trailing_pct` | float | 移动止损回撤百分比 |
| `atr_multiplier` | float | ATR 止损倍数 |
| `time_stop_days` | int | 时间止损天数（0=不启用） |
| `take_profit_enabled` | bool | 是否启用止盈 |
| `take_profit_type` | string | 止盈类型: `fixed`, `trailing`, `partial` |
| `take_profit_pct` | float | 固定止盈百分比 |
| `trailing_profit_pct` | float | 移动止盈回撤百分比 |
| `partial_levels` | array | 分批止盈价位列表 |
| `partial_pcts` | array | 分批止盈比例列表 |
| `position_sizer_type` | string | 仓位管理: `fixed`, `kelly`, `volatility` |
| `fixed_position_pct` | float | 固定仓位百分比 |
| `kelly_fraction` | float | 凯利公式系数 |
| `volatility_target` | float | 波动率目标 |
| `max_drawdown_pct` | float | 最大回撤限制 |
| `consecutive_loss_limit` | int | 连续亏损次数限制（0=不限制） |
| `cooldown_days` | int | 冷却期天数（0=不启用） |
| `max_single_position` | float | 单只股票最大仓位 |
| `max_sector_exposure` | float | 单行业最大敞口 |
| `max_correlation` | float | 最大相关性阈值 |
| `include_slippage` | bool | 是否计入滑点 |
| `slippage_pct` | float | 滑点百分比 |

---

#### `POST /api/risk/config`

更新风控配置（仅更新传入的字段，未传入的保持不变）。

**请求体 (JSON)**: 传入需要更新的配置字段即可:
```json
{
  "stop_loss_pct": 0.03,
  "max_drawdown_pct": 0.10
}
```

**响应**: `{"code": 0, "message": "风控配置已更新"}`

**错误响应**: `{"code": 4001, "error": "无效的请求信息"}` (HTTP 400)

---

#### `POST /api/risk/reset`

重置风控配置为默认值。

**请求体**: 无

**响应**: `{"code": 0, "message": "风控配置已重置为默认值"}`

---

#### `GET /api/risk/presets`

获取预设风控方案列表。

**响应**:
```json
{
  "code": 0,
  "data": {
    "conservative": { "name": "保守型", "description": "严格风控，低风险低收益", "config": {} },
    "balanced":     { "name": "均衡型", "description": "平衡风险与收益", "config": {} },
    "aggressive":   { "name": "激进型", "description": "高风险高收益", "config": {} },
    "atr_based":    { "name": "ATR自适应", "description": "基于波动率的动态风控", "config": {} }
  }
}
```

**四种预设方案**:

| 方案 | 止损 | 止盈 | 单仓上限 | 最大回撤 |
|------|------|------|----------|----------|
| conservative（保守型） | 固定 3% | 固定 6% | 20% | 10% |
| balanced（均衡型） | 固定 5% | 固定 10% | 30% | 15% |
| aggressive（激进型） | 移动 8% | 移动 15% | 50% | 25% |
| atr_based（ATR自适应） | ATR 2x | 固定 15% | 波动率仓位 | 20% |

---

#### `POST /api/risk/apply_preset`

应用预设风控方案。

**请求体 (JSON)**:
```json
{
  "preset": "balanced"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `preset` | string | 是 | `conservative`, `balanced`, `aggressive`, `atr_based` |

**响应**: `{"code": 0, "message": "已应用预设方案: 均衡型"}`

**错误响应**: `{"code": 4001, "error": "未知的预设方案: xxx"}` (HTTP 400)

---

### 4.10 预警 (alert_bp)

来源: `web/api/alerts.py`  
响应格式: `{code: 0, data: ...}` 成功 / `{code: <错误码>, error: ...}` 失败

---

#### `GET /api/alert/rules`

获取预警规则列表。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 无 | 股票代码过滤 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "rules": [
      {
        "id": "rule_001",
        "code": "SH.601138",
        "name": "价格突破",
        "type": "price_above",
        "params": { "threshold": 25.0 },
        "enabled": true
      }
    ]
  },
  "message": "success"
}
```

---

#### `POST /api/alert/rule`

创建预警规则。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "name": "价格突破",
  "type": "price_above",
  "params": { "threshold": 25.0 }
}
```

**响应**: 成功时返回创建的规则对象；失败时返回 `{"code": 4001, "error": "..."}`（HTTP 400）。

---

#### `DELETE /api/alert/rule/<rule_id>`

删除预警规则。

**路径参数**: `rule_id` - 规则 ID

**响应**: 成功时返回确认信息；失败时返回 `{"code": 4001, "error": "..."}`（HTTP 400）。

---

#### `PUT /api/alert/rule/<rule_id>/toggle`

切换规则启用/禁用状态。

**路径参数**: `rule_id` - 规则 ID

**响应**: 返回更新后的规则状态；失败时返回 `{"code": 4001, "error": "..."}`（HTTP 400）。

---

#### `GET /api/alert/history`

获取预警触发历史记录。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 无 | 股票代码过滤 |
| `limit` | int | `100` | 返回条数 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "history": [
      {
        "rule_id": "rule_001",
        "rule_name": "价格突破",
        "code": "SH.601138",
        "trigger_time": "2024-06-15 14:30:00",
        "trigger_data": { "price": 25.5 }
      }
    ]
  },
  "message": "success"
}
```

---

### 4.11 因子分析 (factors_bp)

来源: `web/api/factors.py`  
响应格式: `{code: 0, data: ...}` 成功 / `{code: <错误码>, error: ...}` 失败

---

#### `GET /api/factors/list`

获取所有可用因子列表。

**参数**: 无

**响应**:
```json
{
  "code": 0,
  "data": [
    { "name": "momentum_5", "display_name": "5日动量", "category": "technical", "description": "..." },
    { "name": "volatility_20", "display_name": "20日波动率", "category": "technical", "description": "..." }
  ]
}
```

---

#### `POST /api/factors/calculate`

计算指定股票的因子值。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "factor": "momentum_5",
  "start_date": "2024-01-01",
  "end_date": "2024-12-31"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `code` | string | 是 | 股票代码 |
| `factor` | string | 是 | 因子名称 |
| `start_date` | string | 否 | 起始日期 |
| `end_date` | string | 否 | 结束日期 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "factor": "momentum_5",
    "values": [
      { "time_key": "2024-01-05", "value": 0.05 },
      { "time_key": "2024-01-06", "value": 0.06 }
    ],
    "stats": {
      "count": 240,
      "mean": 0.03,
      "std": 0.05,
      "min": -0.10,
      "max": 0.15
    }
  }
}
```

**错误响应**:
- `{"code": 4001, "error": "缺少必要参数: code, factor"}` (HTTP 400)
- `{"code": 4001, "error": "无数据: SH.601138"}` (HTTP 404)

---

#### `POST /api/factors/ic_analysis`

IC（信息系数）分析，衡量因子预测能力。支持结果缓存。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "factor": "momentum_5",
  "forward_days": 5,
  "force_refresh": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | string | 是 | - | 股票代码 |
| `factor` | string | 是 | - | 因子名称 |
| `forward_days` | int | 否 | `5` | 前瞻天数 |
| `force_refresh` | bool | 否 | `false` | 强制刷新缓存 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "factor": "momentum_5",
    "forward_days": 5,
    "ic_series": [
      { "time_key": "2024-01-10", "ic": 0.05 }
    ],
    "ic_mean": 0.03,
    "ic_std": 0.05,
    "ic_ir": 0.6,
    "ic_positive_pct": 0.65
  },
  "source": "cache"
}
```

**IC 指标说明**:
- `ic_mean`: IC 均值，>0.03 为有效因子
- `ic_ir`: IC 信息比率（IC均值/IC标准差），>0.5 为优秀
- `ic_positive_pct`: IC 正向占比，>0.5 表示因子稳定
- `source`: 数据来源 `"cache"` 或 `"calculated"`

---

#### `POST /api/factors/layer_backtest`

分层回测，将因子值分组后统计各组收益表现。支持结果缓存。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "factor": "momentum_5",
  "n_groups": 5,
  "forward_days": 5,
  "force_refresh": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | string | 是 | - | 股票代码 |
| `factor` | string | 是 | - | 因子名称 |
| `n_groups` | int | 否 | `5` | 分层组数 |
| `forward_days` | int | 否 | `5` | 前瞻天数 |
| `force_refresh` | bool | 否 | `false` | 强制刷新缓存 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "factor": "momentum_5",
    "n_groups": 5,
    "forward_days": 5,
    "layers": [
      { "group": 1, "count": 100, "mean_return": 0.01 },
      { "group": 2, "count": 100, "mean_return": 0.005 }
    ]
  },
  "source": "calculated"
}
```

---

#### `POST /api/factors/factor_decay`

因子衰减分析，观察因子在不同前瞻天数下的预测能力衰减情况。支持结果缓存。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "factor": "momentum_5",
  "max_days": 20,
  "force_refresh": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `code` | string | 是 | - | 股票代码 |
| `factor` | string | 是 | - | 因子名称 |
| `max_days` | int | 否 | `20` | 最大前瞻天数 |
| `force_refresh` | bool | 否 | `false` | 强制刷新缓存 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "factor": "momentum_5",
    "decay_data": [
      { "day": 1, "ic": 0.05 },
      { "day": 2, "ic": 0.04 },
      { "day": 5, "ic": 0.02 }
    ]
  },
  "source": "calculated"
}
```

---

#### `POST /api/factors/pick_stocks`

多因子选股，根据多个因子的加权综合评分选出 Top N 股票。

**请求体 (JSON)**:
```json
{
  "factors": [
    { "name": "momentum_5", "weight": 1.0 },
    { "name": "volatility_20", "weight": -0.5 }
  ],
  "n_stocks": 10,
  "weight_mode": "equal",
  "codes": ["SH.601138", "SZ.002594"]
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `factors` | array | 是 | - | 因子配置列表 `[{name, weight}]` |
| `n_stocks` | int | 否 | `10` | 选出股票数量 |
| `weight_mode` | string | 否 | `equal` | 权重模式 |
| `codes` | string[] | 否 | 系统预设列表 | 股票池 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "picks": [
      { "code": "SH.601138", "score": 1.5, "latest_close": 25.0 },
      { "code": "SZ.002594", "score": 1.3, "latest_close": 250.0 }
    ],
    "total_stocks": 10,
    "requested_n": 10,
    "weight_mode": "equal",
    "factor_exposures": {
      "momentum_5": 0.05,
      "volatility_20": 0.02
    }
  }
}
```

**错误响应**:
- `{"code": 4001, "error": "缺少因子配置"}` (HTTP 400)
- `{"code": 4001, "error": "没有可用的股票数据，请先获取K线数据"}` (HTTP 404)

---

#### `POST /api/factors/clear_cache`

清除因子分析缓存。

**请求体 (JSON)**:
```json
{
  "code": "SH.601138",
  "factor": "momentum_5"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `code` | string | 否 | 股票代码，不传则清除所有 |
| `factor` | string | 否 | 因子名称，不传则清除所有 |

**响应**: `{"code": 0, "message": "已清除因子缓存 (code=SH.601138, factor=momentum_5)"}`

---

### 4.12 交易记录 (trade_records_bp)

来源: `web/api/trade_records.py`  
响应格式: `{code: 0, data: ...}` 成功 / `{code: <错误码>, error: ...}` 失败

---

#### `GET /api/trades`

获取交易记录列表。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `code` | string | 无 | 股票代码过滤 |
| `start_date` | string | 无 | 开始日期 `YYYYMMDD` |
| `end_date` | string | 无 | 结束日期 `YYYYMMDD` |
| `limit` | int | `1000` | 返回记录数限制 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "trades": [
      {
        "settle_date": "20240615",
        "business_type": "买入",
        "code": "SH.601138",
        "name": "工商银行",
        "price": 5.30,
        "quantity": 1000,
        "amount": 5300.0
      }
    ],
    "total": 100,
    "filters": { "code": null, "start_date": null, "end_date": null }
  }
}
```

---

#### `GET /api/trades/summary`

获取交易记录摘要统计（按类型、按股票分组，日期范围等）。

**参数**: 无

**响应**:
```json
{
  "code": 0,
  "data": {
    "total_count": 500,
    "by_type": [],
    "by_stock": [],
    "date_range": { "earliest": "20230101", "latest": "20240615" }
  }
}
```

---

#### `GET /api/trades/stock/<code>`

获取指定股票的交易记录及买卖统计。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `limit` | int | `100` | 返回记录数限制 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "trades": [],
    "stats": {
      "buy_count": 10,
      "sell_count": 8,
      "total_buy_amount": 100000,
      "total_sell_amount": 90000,
      "total_buy_quantity": 20000,
      "total_sell_quantity": 18000,
      "avg_buy_price": 5.0,
      "avg_sell_price": 5.0,
      "net_amount": -10000
    }
  }
}
```

---

#### `GET /api/trades/holdings`

获取持仓记录。

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `snapshot_date` | string | 无 | 快照日期 `YYYYMMDD`，默认最新 |

**响应**:
```json
{
  "code": 0,
  "data": {
    "holdings": [
      {
        "code": "SH.601138",
        "name": "工商银行",
        "quantity": 1000,
        "cost_price": 5.00,
        "market_value": 5300.0,
        "market_price": 5.30
      }
    ],
    "total_value": 1000000,
    "count": 5
  }
}
```

---

#### `GET /api/trades/kline_markers/<code>`

获取 K 线图上的交易标记数据（将交易记录转换为图表标记格式）。

**路径参数**: `code` - 股票代码

**响应**:
```json
{
  "code": 0,
  "data": {
    "code": "SH.601138",
    "markers": [
      {
        "time": "2024-06-15",
        "position": "belowBar",
        "color": "#ef4444",
        "shape": "arrowUp",
        "text": "买 1000股 @5.30",
        "type": "buy",
        "price": 5.30,
        "quantity": 1000
      },
      {
        "time": "2024-07-10",
        "position": "aboveBar",
        "color": "#22c55e",
        "shape": "arrowDown",
        "text": "卖 500股 @5.50",
        "type": "sell",
        "price": 5.50,
        "quantity": 500
      }
    ],
    "total": 18
  }
}
```

---

#### `POST /api/trades/sync`

从 JSON 文件同步交易记录和持仓记录到 SQLite 数据库。

数据来源: `data/BalanceStatement/` 目录下的 SecuritiesBalanceStatement 和 ProofOfStake JSON 文件。

**请求体**: 无

**响应**:
```json
{
  "code": 0,
  "data": {
    "transactions_synced": 500,
    "holdings_synced": 10
  },
  "message": "同步完成: 交易记录 500 条, 持仓记录 10 条"
}
```

---

### 4.13 财务数据 (finance_bp)

来源: `web/api/finance.py`  
响应格式: `{code: 0, data: ..., message: "success"}` 成功 / `{code: xxx, message: "..."}` 失败

---

#### `GET /api/finance/<code>/income`

获取利润表数据。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `limit` | int | `10` | 返回报告期数 |

**响应**:
```json
{
  "code": 0,
  "data": [
    {
      "report_date": "2024-03-31",
      "revenue": 100000000.0,
      "cost_of_revenue": 70000000.0,
      "gross_profit": 30000000.0,
      "operating_profit": 15000000.0,
      "net_profit": 12000000.0,
      "net_profit_attr": 11500000.0,
      "eps_basic": 0.35,
      "eps_diluted": 0.34
    }
  ]
}
```

---

#### `GET /api/finance/<code>/balance`

获取资产负债表数据。

**查询参数**: `limit` - 报告期数，默认 10

**响应**:
```json
{
  "code": 0,
  "data": [
    {
      "report_date": "2024-03-31",
      "total_assets": 500000000.0,
      "total_liabilities": 300000000.0,
      "total_equity": 200000000.0,
      "current_assets": 150000000.0,
      "current_liabilities": 100000000.0,
      "cash_and_equivalents": 50000000.0,
      "inventory": 30000000.0,
      "accounts_receivable": 20000000.0
    }
  ]
}
```

---

#### `GET /api/finance/<code>/cashflow`

获取现金流量表数据。

**查询参数**: `limit` - 报告期数，默认 10

**响应**:
```json
{
  "code": 0,
  "data": [
    {
      "report_date": "2024-03-31",
      "operating_cashflow": 20000000.0,
      "investing_cashflow": -10000000.0,
      "financing_cashflow": -5000000.0,
      "capex": 8000000.0
    }
  ]
}
```

---

#### `GET /api/finance/<code>/profile`

获取公司概况信息。

**响应**: `{"code": 0, "data": { "company_name": "...", "industry": "...", "description": "..." }}`

---

#### `POST /api/finance/<code>/sync`

从富途 API 同步指定股票的完整财务数据（利润表、资产负债表、现金流量表、公司概况）。

**请求体**: 无

**响应**:
```json
{
  "code": 0,
  "data": {
    "income": 8,
    "balance": 8,
    "cashflow": 8,
    "profile": true
  }
}
```

**错误响应**: `{"code": 6003, "message": "Futu client not available"}`

---

#### `GET /api/finance/<code>/overview`

综合财务概览（汇总利润表、资产负债表、现金流量表、公司概况，各取最近 5 期）。

**参数**: 无

**响应**:
```json
{
  "code": 0,
  "data": {
    "income": [],
    "balance": [],
    "cashflow": [],
    "profile": {}
  }
}
```

---

### 4.14 技术指标 (indicator_bp)

来源: `web/api/indicators.py`  
响应格式: `{code: 0, data: ...}` 成功 / `{code: <错误码>, error: ...}` 失败

---

#### `GET /api/indicator/<code>`

获取技术指标数据（支持一次请求多个指标）。

**路径参数**: `code` - 股票代码

**查询参数**:

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | string | `day` | K 线类型: `1m`, `5m`, `15m`, `30m`, `60m`, `day`, `week`, `month` |
| `indicators` | string | 无 | 逗号分隔的指标名 |
| `params` | string | 无 | 指标参数，格式: `指标名:参数1,参数2;...` |

**请求示例**:
```
GET /api/indicator/SH.601138?type=day&indicators=MA,MACD,RSI&params=MA:5,10,20;MACD:12,26,9;RSI:14
```

**支持的指标及默认参数**:

| 指标 | 说明 | 默认参数 | 参数格式 |
|------|------|----------|----------|
| `MA` | 简单移动平均 | 5,10,20,60 | `MA:5,10,20` |
| `EMA` | 指数移动平均 | 10,20,30 | `EMA:10,20,30` |
| `BOLL` | 布林带 | 周期=20, 标准差=2.0 | `BOLL:20` + `BOLL_STD:2.0` |
| `MACD` | 指数平滑异同移动平均 | 12,26,9 | `MACD:12,26,9` |
| `RSI` | 相对强弱指数 | 14 | `RSI:14` |
| `KDJ` | 随机指标 | 默认 | 无参数 |
| `ATR` | 真实波幅 | 14 | `ATR:14` |
| `OBV` | 能量潮 | 默认 | 无参数 |
| `WR` | 威廉指标 | 14 | `WR:14` |
| `CCI` | 商品通道指数 | 14 | `CCI:14` |
| `DMI` | 趋向指标 | 14,14 | `DMI:14` + `DMI_ADX:14` |
| `SAR` | 抛物线转向 | 0.02 | `SAR:0.02` |
| `VWAP` | 成交量加权平均价 | 默认 | 无参数 |
| `BIAS` | 乖离率 | 20 | `BIAS:20` |
| `TRIX` | 三重指数平滑 | 12,9 | `TRIX:12` + `TRIX_SIGNAL:9` |
| `DMA` | 平行线差 | 10,50,10 | `DMA:10,50,10` |
| `ROC` | 变动率 | 12,6 | `ROC:12` + `ROC_SIGNAL:6` |

**响应**:
```json
{
  "code": 0,
  "data": {
    "stock_code": "SH.601138",
    "indicators": {
      "MA": {
        "5":  [{ "time_key": "2024-06-01", "value": 5.25 }],
        "10": [{ "time_key": "2024-06-01", "value": 5.22 }],
        "20": [{ "time_key": "2024-06-01", "value": 5.18 }]
      },
      "MACD": {
        "dif":       [{ "time_key": "2024-06-01", "value": 0.05 }],
        "dea":       [{ "time_key": "2024-06-01", "value": 0.03 }],
        "histogram": [{ "time_key": "2024-06-01", "value": 0.02 }]
      },
      "RSI": {
        "14": [{ "time_key": "2024-06-01", "value": 55.3 }]
      }
    }
  },
  "message": "success"
}
```

**各指标响应子结构**:

| 指标 | 返回键 |
|------|--------|
| MA / EMA | `{"<period>": [{time_key, value}]}` |
| BOLL | `{upper, middle, lower}` |
| MACD | `{dif, dea, histogram}` |
| RSI / ATR / WR / CCI / BIAS | `{"<period>": [{time_key, value}]}` |
| KDJ | `{k, d, j}` |
| OBV | `{obv}` |
| DMI | `{plus_di, minus_di, adx}` |
| SAR | `{sar}` |
| VWAP | `{vwap}` |
| TRIX | `{trix, matrix}` |
| DMA | `{dma, ama}` |
| ROC | `{roc, maroc}` |

**错误响应**:
- `{"code": 2006, "error": "No indicators specified", "data": null}`
- `{"code": 3003, "error": "No kline data", "data": {"indicators": {}}}`

---

### 4.15 WebSocket 状态

来源: `app.py` 直接路由

---

#### `GET /api/ws/status`

获取当前 WebSocket 连接数。

**参数**: 无

**响应**:
```json
{"code": 0, "data": {"connected_clients": 3}, "message": "success"}
```

---

### 4.16 调度器

来源: `app.py` 直接路由

---

#### `GET /api/scheduler/tasks`

列出所有调度任务。

**响应**: `{"tasks": [...]}`

---

#### `POST /api/scheduler/start`

启动调度器。

**响应**: `{"status": "started"}`

---

#### `POST /api/scheduler/stop`

停止调度器。

**响应**: `{"status": "stopped"}`

---

#### `POST /api/scheduler/task`

添加定时任务。

**请求体 (JSON)**:
```json
{
  "task_id": "my_sync_task",
  "task_type": "interval",
  "func": "data_sync",
  "interval_seconds": 3600,
  "hour": 9,
  "minute": 30
}
```

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `task_id` | string | 是 | - | 任务唯一标识 |
| `task_type` | string | 否 | `interval` | `interval`（间隔执行）或 `daily`（每日执行） |
| `func` | string | 否 | 同 `task_id` | 执行函数: `data_sync`, `anomaly_detect`, `backtest` |
| `interval_seconds` | int | 否 | `3600` | 间隔秒数（interval 类型有效） |
| `hour` | int | 否 | `9` | 执行小时（daily 类型有效） |
| `minute` | int | 否 | `30` | 执行分钟（daily 类型有效） |

**内置任务函数**:

| 函数名 | 说明 |
|--------|------|
| `data_sync` | 同步所有股票近 90 天日线数据 |
| `anomaly_detect` | 对所有股票执行近 30 天异常检测 |
| `backtest` | 对所有股票运行 MA(10,30,EMA) 回测 |

**响应**: `{"status": "added", "task_id": "my_sync_task"}`

**错误响应**:
- `{"error": "task_id is required"}` (HTTP 400)
- `{"error": "Unknown task function: xxx"}` (HTTP 400)
- `{"error": "Unknown task_type: xxx"}` (HTTP 400)

---

#### `DELETE /api/scheduler/task/<task_id>`

删除调度任务。

**路径参数**: `task_id` - 任务 ID

**响应**:
- 成功: `{"status": "removed", "task_id": "my_task"}`
- 未找到: `{"error": "task not found"}` (HTTP 404)

---

## 5. 响应格式说明

### 5.1 统一响应格式（已统一）

所有 API 蓝图现已统一为标准响应格式:

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | number | 状态码: `0`=成功, 其他=失败（见错误码表） |
| `data` | any | 业务数据（成功时返回） |
| `message` | string | 信息描述（成功/错误都用此字段） |

**成功响应示例**:
```json
{"code": 0, "data": {"stocks": [...]}, "message": "success"}
```

**错误响应示例**:
```json
{"code": 3002, "message": "股票不存在"}
```

### 5.2 错误码一览

| 范围 | 分类 | 示例 |
|------|------|------|
| 0 | 成功 | `SUCCESS = 0` |
| 1xxx / 1001-2007 | 系统级/参数错误 | `INTERNAL_ERROR=1001`, `INVALID_PARAMS=2001` |
| 3xxx | 数据不存在 | `NOT_FOUND=3001`, `DATA_NOT_FOUND=3003` |
| 4xxx | 业务逻辑错误 | `BUSINESS_ERROR=4001`, `TASK_ALREADY_RUNNING=4002` |
| 6xxx | 外部服务错误 | `FUTU_API_ERROR=6001`, `EXTERNAL_SERVICE_ERROR=6003` |

完整错误码定义见 `backend/web/api/api_utils.py` → `ApiErrorCode` 类。

### 5.3 各模块 API 清单

| 模块 | 来源 | 路由前缀 | 说明 |
|------|------|----------|------|
| 核心路由 | `app.py` | `/api/stocks`, `/api/kline/*`, `/api/backtest/*` 等 | 股票、K线、回测、异常检测、行业分析等 |
| 数据统计 | `stats_bp` | `/api/stats/*` | 量价统计、分时统计、标注、数据概览 |
| 数据操作 | `data_ops_bp` | `/api/fetch_*`, `/api/backtest_all` 等 | 批量获取、回测、搜索、市场快照 |
| 风险管理 | `risk_bp` | `/api/risk/*` | 风控配置 CRUD、预设方案 |
| 因子分析 | `factors_bp` | `/api/factors/*` | 因子计算、IC分析、分层回测、多因子选股 |
| 交易记录 | `trade_records_bp` | `/api/trades/*` | 交易查询、持仓、K线标记 |
| 预警 | `alert_bp` | `/api/alert/*` | 预警规则 CRUD |
| 技术指标 | `indicator_bp` | `/api/indicator/*` | MA/EMA/MACD/RSI/KDJ 等 15+ 指标 |
| 财务数据 | `finance_bp` | `/api/finance/*` | 利润表、资产负债表、现金流量表 |

> **注意**: 所有模块现在都遵循统一的 `{code, data, message}` 格式。前端 `apiClient` 会自动解包 `data` 字段。

### 5.4 K 线类型映射表

| 前端参数 | 内部标识 | 说明 |
|----------|----------|------|
| `1m` | `K_1M` | 1 分钟线 |
| `5m` | `K_5M` | 5 分钟线 |
| `15m` | `K_15M` | 15 分钟线 |
| `30m` | `K_30M` | 30 分钟线 |
| `60m` | `K_60M` | 60 分钟线 |
| `day` | `K_DAY` | 日线 |
| `week` | `K_WEEK` | 周线 |
| `month` | `K_MON` | 月线 |
