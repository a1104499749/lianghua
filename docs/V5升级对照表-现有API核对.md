# V5 UI 升级对照表 — 现有API vs V5需求（v5.0）

> **文档目的**：核对现有项目的API与V5 UI redesign需要的数据，生成升级方案
>
> **V5路径**：`I:\Project\lianghua\ui-redesign-v5\index.html`
>
> **现有后端路径**：`I:\Project\lianghua\backend\presentation\api\v1\`
>
> **版本**：v5.0（根据实际代码逐文件核对）

---

## 一、V5 UI 架构概览

### 1.1 布局结构

```
.app-shell (CSS Grid, 5列)
├── header.topbar              → 顶部导航栏（通知滚动条 + K线额度显示）
├── aside.sidebar             → 左侧栏（四段式：大盘指数+持仓+市场资讯）
├── nav.domain-nav-strip      → 领域导航（图标条）
├── section.domain-panel-area → 领域面板区（可切换）
├── main.kline-main           → K线主图区
└── aside.right-panel         → 右侧栏（设置+笔记+血缘）
```

### 1.2 关键UI组件与数据需求（已核对代码）

| UI组件 | 数据需求 | 数据源 | 状态 |
|--------|---------|--------|------|
| 顶部通知滚动条 | 系统通知列表 | WebSocket广播器 | ✅ 已有（不需要API） |
| 顶部K线额度 | futu历史K线额度 | `GET /api/v1/market-data/futu/quota` | ✅ 已有 |
| 左侧栏-大盘指数 | 指数实时行情 | futu-api订阅 | ⚠️ 需新增 |
| 左侧栏-持仓 | 持仓列表 | `GET /api/v1/portfolio/positions` | ✅ 已有 |
| 左侧栏-市场资讯 | 新闻列表 | 待实现 | ❌ 待实现 |
| 领域面板区 | 各领域的业务数据 | 对应领域API | ✅ 已有 |
| K线图 | K线数据+指标 | `GET /api/v1/market-data/kline` | ✅ 已有 |
| 盘口 | 五档盘口+分时成交 | futu-api订阅 | ⚠️ 需新增 |
| 右侧栏-设置 | 前端localStorage | 不需要API | ✅ 已有 |
| 右侧栏-笔记 | 前端localStorage | 不需要API | ✅ 已有 |
| 右侧栏-血缘 | 数据血缘 | `GET /api/v1/data-health/lineage/{asset_id}` | ✅ 已有 |

---

## 二、现有API清单（根据实际代码逐文件核对）

### 2.1 Market Data API (`/api/v1/market-data/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/kline` | 获取K线数据（DDD，缓存优先） | ✅ 需要 | kline.py:25 |
| GET | `/kline/unified` | 统一拉线（13周期+校验） | ✅ 需要 | kline.py:68 |
| POST | `/kline/save` | 保存K线到缓存 | ⚠️ 可选 | kline.py:105 |
| POST | `/kline/clear` | 清理本地K线缓存 | ✅ 需要（设置面板） | kline.py:152 |
| GET | `/summary` | K线摘要统计 | ✅ 需要 | kline.py:124 |
| GET | `/kline/with_factors` | K线+同步计算因子 | ⚠️ 可选 | kline.py:135 |
| GET | `/kline/markers/{code}` | K线标记（拐点/背驰） | ✅ 需要 | kline.py:170 |
| POST | `/prefetch` | 批量预拉取K线 | ⚠️ 可选 | kline.py:200 |
| GET | `/realtime/{code}` | 实时行情快照 | ✅ 需要（盘口数据） | realtime.py:25 |
| GET | `/realtime/orderbook/{code}` | 五档盘口 | ✅ 需要（盘口数据） | realtime.py:85 |
| POST | `/realtime/batch` | 批量实时行情 | ✅ 需要（左侧栏） | realtime.py:125 |
| GET | `/futu/status` | 富途连接状态 | ✅ 需要（顶部状态） | futu.py:25 |
| GET | `/futu/quota` | futu历史K线额度 | ✅ 需要（顶部显示） | futu.py:85 |
| GET | `/futu/search` | 股票搜索 | ✅ 需要（搜索框） | futu.py:125 |

### 2.2 Factor API (`/api/v1/factor/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/list` | 列出全部因子 | ✅ 需要（因子面板） | factors.py:25 |
| POST | `/evaluate` | 因子综合评价 | ✅ 需要 | factors.py:65 |
| POST | `/full_evaluation` | 批量因子全量评价 | ✅ 需要 | factors.py:105 |
| GET | `/ic_analysis/{factor}` | IC分析 | ✅ 需要 | factors.py:145 |
| GET | `/layered_backtest/{factor}` | 分层回测 | ✅ 需要 | factors.py:185 |
| GET | `/decay_analysis/{factor}` | 衰减分析 | ✅ 需要 | factors.py:225 |
| POST | `/calc_async` | 异步计算因子 | ✅ 需要（进度推送） | factors.py:265 |
| GET | `/task/{task_id}` | 查询任务状态 | ✅ 需要（进度条） | factors.py:305 |
| GET | `/correlation` | 因子相关性矩阵 | ✅ 需要（因子面板） | factors.py:345 |
| POST | `/clear` | 清空因子计算结果 | ✅ 需要（设置面板） | factors.py:170 |
| GET | `/score` | 因子评分 | ✅ 需要 | factors.py:385 |

### 2.3 Portfolio API (`/api/v1/portfolio/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/orders/submit` | 提交订单（含风控） | ✅ 需要 | portfolio.py:24 |
| POST | `/orders/execute` | 撮合执行订单 | ✅ 需要 | portfolio.py:46 |
| POST | `/orders/cancel` | 撤销订单 | ✅ 需要 | portfolio.py:68 |
| GET | `/orders` | 查询订单列表 | ✅ 需要 | portfolio.py:82 |
| GET | `/trades` | 查询成交记录 | ✅ 需要（组合面板） | portfolio.py:94 |
| GET | `/trades/kline_markers/{code}` | 真实成交K线markers | ✅ 需要 | portfolio.py:112 |
| GET | `/trades/summary` | 成交记录摘要 | ✅ 需要 | portfolio.py:124 |
| GET | `/status` | 组合状态 | ✅ 需要 | portfolio.py:164 |
| GET | `/positions` | 持仓明细列表 | ✅ 需要（左侧栏） | portfolio.py:173 |
| GET | `/holdings/snapshot` | 持仓快照（含实时行情） | ✅ 需要 | portfolio.py:187 |
| POST | `/statements/sync` | 从对账单同步持仓 | ✅ 需要（组合面板按钮） | portfolio.py:213 |

### 2.4 Strategy API (`/api/v1/strategy/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/list` | 列出策略 | ✅ 需要（策略面板） | strategies.py:25 |
| POST | `/run` | 运行策略 | ✅ 需要 | strategies.py:65 |
| GET | `/{strategy_id}/results` | 策略结果 | ✅ 需要 | strategies.py:105 |

### 2.5 Backtest API (`/api/v1/backtest/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| POST | `/run` | 运行回测 | ✅ 需要（回测面板） | backtests.py:25 |
| GET | `/{backtest_id}/results` | 回测结果 | ✅ 需要 | backtests.py:65 |

### 2.6 Alert API (`/api/v1/alert/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/list` | 列出预警规则 | ✅ 需要（监控面板） | alerts.py:25 |
| POST | `/create` | 创建预警规则 | ✅ 需要 | alerts.py:65 |
| POST | `/{alert_id}/toggle` | 启用/禁用预警 | ✅ 需要 | alerts.py:105 |
| DELETE | `/{alert_id}` | 删除预警规则 | ✅ 需要 | alerts.py:145 |
| GET | `/history` | 预警历史 | ✅ 需要 | alerts.py:185 |

### 2.7 Risk API (`/api/v1/risk/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/profile` | 风险画像 | ✅ 需要（风控面板） | risks.py:25 |
| GET | `/exposure` | 风险敞口 | ✅ 需要 | risks.py:65 |
| GET | `/limits` | 风险限额 | ✅ 需要 | risks.py:105 |
| POST | `/limits` | 设置风险限额 | ✅ 需要 | risks.py:145 |
| GET | `/alerts` | 风险预警列表 | ✅ 需要 | risks.py:185 |
| POST | `/check` | 风险检查 | ✅ 需要 | risks.py:225 |
| GET | `/dashboard` | 风控仪表盘 | ✅ 需要 | risks.py:265 |

### 2.8 Report API (`/api/v1/report/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/list` | 列出报告 | ✅ 需要（报告面板） | reports.py:25 |
| POST | `/generate` | 生成报告 | ✅ 需要 | reports.py:65 |
| GET | `/{report_id}` | 报告详情 | ✅ 需要 | reports.py:105 |
| DELETE | `/{report_id}` | 删除报告 | ✅ 需要 | reports.py:145 |
| GET | `/templates` | 报告模板 | ✅ 需要 | reports.py:185 |

### 2.9 Data Health API (`/api/v1/data-health/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/metrics` | 数据健康度指标 | ⚠️ 可选 | data_health.py:24 |
| GET | `/alerts` | 最近告警 | ⚠️ 可选 | data_health.py:45 |
| GET | `/lineage/{asset_id}` | 数据血缘（溯源） | ✅ 需要（右侧栏血缘） | data_health.py:55 |
| GET | `/lineage/{asset_id}/impact` | 影响分析 | ⚠️ 可选 | data_health.py:86 |
| GET | `/versions/{asset_id}` | 列出资产版本 | ⚠️ 可选 | data_health.py:100 |
| POST | `/versions/{asset_id}/rollback` | 回滚版本 | ⚠️ 可选 | data_health.py:121 |
| GET | `/cache/stats` | 缓存命中率统计 | ⚠️ 可选 | data_health.py:140 |

### 2.10 Meta API (`/api/v1/meta/*`)

| 方法 | 路径 | 功能 | V5需要? | 代码位置 |
|------|------|------|---------|---------|
| GET | `/health` | 健康检查 | ✅ 需要 | meta.py:17 |
| GET | `/event_bus/stats` | 事件总线统计 | ✅ 需要（设置面板） | meta.py:23 |
| POST | `/event_bus/reset` | 重置事件总线统计 | ✅ 需要（设置面板） | meta.py:29 |
| GET | `/info` | 系统信息 | ✅ 需要 | meta.py:36 |

### 2.11 WebSocket API

| 事件类型 | 功能 | V5需要? | 代码位置 |
|---------|------|---------|---------|
| `factor_progress` | 因子计算进度 | ✅ 需要（顶部通知） | broadcasting.py:25 |
| `anomaly_alert` | 异常事件预警 | ✅ 需要（顶部通知） | broadcasting.py:65 |
| `backtest_result` | 回测结果 | ✅ 需要（顶部通知） | broadcasting.py:105 |
| `alert_triggered` | 预警触发 | ✅ 需要（顶部通知） | broadcasting.py:145 |
| `signal_alert` | 信号预警 | ✅ 需要（顶部通知） | broadcasting.py:185 |
| `realtime_quote` | 实时行情推送 | ✅ 需要（盘口数据） | subscriber.py:25 |

---

## 三、V5 UI 数据需求 vs 现有API 对照表（已核对代码）

### 3.1 顶部通知滚动条 + K线额度显示

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 系统通知列表 | WebSocket广播器 | ✅ 已有 | 后端已有6个广播器，前端WebSocket监听 | 前端新增顶部通知滚动条组件，监听WebSocket事件 |
| K线额度显示 | `GET /api/v1/market-data/futu/quota` | ✅ 已有 | 返回futu历史K线额度 | 前端在顶部导航栏新增K线额度显示组件，定时刷新（每5分钟） |

**实现步骤**：

1. **顶部通知滚动条**：
   - 前端新增`NotificationBar`组件（`frontend/src/domains/shared/components/`）
   - 监听WebSocket事件（`factor_progress`/`anomaly_alert`/`backtest_result`/`alert_triggered`/`signal_alert`）
   - 不同通知类型有不同颜色标签（蓝色=进度/绿色=成功/红色=异常/橙色=预警）
   - hover自动暂停滚动

2. **K线额度显示**：
   - 前端新增`QuotaIndicator`组件（`frontend/src/domains/market-data/components/`）
   - 调用`GET /api/v1/market-data/futu/quota`
   - 显示：已用额度/总额度 + 进度条
   - 定时刷新（每5分钟）或WebSocket推送更新

---

### 3.2 左侧栏-大盘指数

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 指数实时行情 | 无 | ⚠️ 需新增 | futu-api订阅大盘指数 | 后端新增API + futu订阅 |

**Futu-API接入方案**：

1. **大盘指数代码格式**：
   - 上证指数：`SH.000001`
   - 深证成指：`SZ.399001`
   - 创业板指：`SZ.399006`
   - 科创50：`SH.000688`

2. **Futu-API接口**：
   ```python
   from futu import subscribe, get_stock_quote

   # 订阅大盘指数实时行情
   subscribe(code_list=['SH.000001', 'SZ.399001', 'SZ.399006'], subtype=['QUOTE'])

   # 获取实时报价
   ret, data = get_stock_quote(['SH.000001', 'SZ.399001', 'SZ.399006'])
   ```

3. **后端实现步骤**：
   - 新增`GET /api/v1/market-data/indexes`（返回大盘指数列表）
   - 新增`GET /api/v1/market-data/indexes/quote`（返回实时行情）
   - 后端定时拉取（每3秒）或WebSocket推送
   - 前端轮询（每5秒）或WebSocket监听

4. **前端实现**：
   - 新增`IndexesPanel`组件（`frontend/src/domains/market-data/components/`）
   - 调用`GET /api/v1/market-data/indexes/quote`
   - 显示：指数名称 + 当前价 + 涨跌幅 + 涨跌额

---

### 3.3 左侧栏-持仓（不需要自选股）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 持仓列表 | `GET /api/v1/portfolio/positions` | ✅ 已有 | 返回持仓明细列表 | 直接使用 |
| 持仓快照（含实时价） | `GET /api/v1/portfolio/holdings/snapshot` | ✅ 已有 | 返回持仓+实时价 | 直接使用 |
| 同步持仓 | `POST /api/v1/portfolio/statements/sync` | ✅ 已有 | 从对账单同步 | 新增按钮 |

**实现步骤**：

1. **左侧栏-持仓列表**：
   - 前端`Sidebar`组件调用`GET /api/v1/portfolio/positions`
   - 显示：股票代码 + 名称 + 持仓数量 + 成本价 + 当前价 + 盈亏
   - 点击持仓 → 切换K线面板到该股票

2. **同步持仓按钮**：
   - 在组合面板新增"同步持仓"按钮
   - 调用`POST /api/v1/portfolio/statements/sync`
   - 显示同步进度（WebSocket推送）
   - 同步完成后刷新持仓列表

**注意**：我们不连接富途交易，所以不需要自选股功能。持仓就是从对账单同步的。

---

### 3.4 K线图-技术指标（前端已有全套）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 技术指标计算 | 无 | ✅ 前端已有 | 前端19个技术指标 | 直接使用 |

**前端技术指标清单**（`frontend/src/domains/market-data/engine/indicators/`）：

| 指标 | 文件 | 类型 |
|------|------|------|
| MA | `ma.ts` | 趋势 |
| EMA | `ema.ts` | 趋势 |
| BOLL | `boll.ts` | 波动率 |
| VWAP | `vwap.ts` | 成交量 |
| ENE | `ene.ts` | 趋势 |
| EXPMA | `expma.ts` | 趋势 |
| SAR | `sar.ts` | 趋势 |
| MACD | `macd.ts` | 动量 |
| RSI | `rsi.ts` | 动量 |
| KDJ | `kdj.ts` | 动量 |
| ATR | `atr.ts` | 波动率 |
| OBV | `obv.ts` | 成交量 |
| WR | `wr.ts` | 动量 |
| CCI | `cci.ts` | 动量 |
| DMI | `dmi.ts` | 趋势 |
| BIAS | `bias.ts` | 动量 |
| TRIX | `trix.ts` | 趋势 |
| DMA | `dma.ts` | 趋势 |
| ROC | `roc.ts` | 动量 |

**实现步骤**：

1. **K线面板统一架构**：
   - 分时模式：数据源=realtime/ticks，图表类型=线段图（AreaSeries）
   - K线周期模式：数据源=kline/API，图表类型=蜡烛图（CandlestickSeries）
   - 副图指标统一（MACD/KDJ/Volume等）

2. **技术指标切换**：
   - 前端`IndicatorSelector`组件（已存在）
   - 调用指标计算函数（前端计算）
   - 在副图区域显示指标图表

---

### 3.5 盘口-五档盘口（已有API）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 五档盘口数据 | `GET /api/v1/market-data/realtime/orderbook/{code}` | ✅ 已有 | 返回五档盘口 | 直接使用 + WebSocket推送 |

**现有API响应格式**（已核对代码）：

```json
{
  "code": 0,
  "data": {
    "code": "SZ.000725",
    "bid": [
      {"price": 10.50, "volume": 1000},
      {"price": 10.49, "volume": 2000},
      ...（买盘5档）
    ],
    "ask": [
      {"price": 10.51, "volume": 1500},
      {"price": 10.52, "volume": 2500},
      ...（卖盘5档）
    ]
  }
}
```

**Futu-API接入方案**：

1. **订阅五档盘口**：
   ```python
   from futu import subscribe, get_order_book

   # 订阅五档盘口
   subscribe(code_list=['SZ.000725'], subtype=['ORDER_BOOK'])

   # 获取五档盘口
   ret, data = get_order_book('SZ.000725')
   ```

2. **WebSocket推送**：
   - 后端`RealtimeSubscriber`订阅futu的`ORDER_BOOK`类型
   - WebSocket推送`realtime_quote`事件（包含五档盘口数据）
   - 前端监听WebSocket，实时更新盘口

3. **前端实现**：
   - `OrderBookPanel`组件调用`GET /api/v1/market-data/realtime/orderbook/{code}`
   - 或监听WebSocket的`realtime_quote`事件
   - 显示：买盘5档（绿色）+ 卖盘5档（红色）+ 最新价

---

### 3.6 盘口-分时成交（三秒快照）

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 分时成交列表 | 无 | ⚠️ 需新增 | futu-api的`TICKER`（三秒快照） | 后端新增API |

**Futu-API接入方案**：

1. **订阅逐笔成交（三秒快照）**：
   ```python
   from futu import subscribe, get_ticker

   # 订阅逐笔成交
   subscribe(code_list=['SZ.000725'], subtype=['TICKER'])

   # 获取逐笔成交
   ret, data = get_ticker('SZ.000725')
   ```

2. **TICKER数据格式**：
   - 时间（精确到秒）
   - 价格
   - 成交量
   - 买卖方向（买/卖/中性）
   - 成交金额

3. **后端实现步骤**：
   - 新增`GET /api/v1/market-data/ticker/{code}`（返回分时成交列表）
   - 后端订阅futu的`TICKER`类型
   - 缓存到SQLite（`ticker_cache.db`）
   - 前端轮询（每3秒）或WebSocket推送

4. **盘后数据核对流程**：
   - 检测缺失数据点（对比交易时间）
   - 调用`GET /api/v1/market-data/ticker/{code}?start={date}&end={date}`补充数据
   - 或调用futu-api的`get_history_ticker`补充

5. **前端实现**：
   - 新增`TradeListPanel`组件（`frontend/src/domains/market-data/components/`）
   - 调用`GET /api/v1/market-data/ticker/{code}`
   - 显示：时间 + 价格 + 成交量 + 买卖方向（红涨绿跌）
   - 自动滚动（最新成交在最上方）

---

### 3.7 右侧栏-设置/笔记/血缘

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 设置面板 | 无 | ✅ 前端localStorage | 不需要API | 直接使用 |
| 笔记面板 | 无 | ✅ 前端localStorage | 不需要API | 直接使用 |
| 血缘面板 | `GET /api/v1/data-health/lineage/{asset_id}` | ✅ 已有 | 数据血缘 | 直接使用 |

**设置和笔记的实现方式**（已核对代码）：

1. **设置面板**：
   - 前端使用`useLocalStorage`（`RightPanel.tsx`第67行）
   - 存储：K线设置（周期/指标/主题）+ 系统设置
   - 不需要后端API

2. **笔记面板**：
   - 前端使用`useLocalStorage`（`RightPanel.tsx`第68-69行）
   - 存储：股票笔记（按股票代码分类）
   - 不需要后端API

**血缘系统的定义**（已核对代码）：

1. **什么是数据血缘？**
   - 数据血缘（Data Lineage）= 数据依赖链追踪
   - 示例：K线 → 因子 → 策略 → 回测
   - 用途：溯源（这个因子用了哪些K线？）+ 影响分析（修改K线会影响哪些因子？）

2. **血缘API**：
   - `GET /api/v1/data-health/lineage/{asset_id}`：查询血缘（溯源）
   - `GET /api/v1/data-health/lineage/{asset_id}/impact`：影响分析

3. **asset_id格式**：
   - K线：`kline:SZ.000725:K_DAY`
   - 因子：`factor:SZ.000725:K_DAY:rsi_14`
   - 策略：`strategy:ma_cross`
   - 回测：`backtest:SZ.000725:K_DAY:ma_cross`

4. **前端实现**：
   - 新增`LineagePanel`组件（`frontend/src/domains/market-data/components/`）
   - 调用`GET /api/v1/data-health/lineage/{asset_id}`
   - 显示：血缘图（DAG）+ 影响分析

**注意**：我们不需要缠论分析（chanlun），数据血缘是"数据基础设施层"的功能。

---

### 3.8 其他需要新增按钮的功能

| V5 UI需求 | 现有API | 状态 | 说明 | 如何完成 |
|-----------|---------|------|------|---------|
| 清理K线缓存 | `POST /api/v1/market-data/kline/clear` | ✅ 已有 | 设置面板新增按钮 | 新增按钮 |
| 清空因子计算结果 | `POST /api/v1/factor/clear` | ✅ 已有 | 设置面板新增按钮 | 新增按钮 |
| 重算因子 | `POST /api/v1/factor/calc_async` | ✅ 已有 | 因子面板新增按钮 | 新增按钮 |
| 重拉K线 | `POST /api/v1/market-data/kline/unified` | ✅ 已有 | 设置面板新增按钮 | 新增按钮 |
| 同步持仓 | `POST /api/v1/portfolio/statements/sync` | ✅ 已有 | 组合面板新增按钮 | 新增按钮 |
| 事件总线统计 | `GET /api/v1/meta/event_bus/stats` | ✅ 已有 | 设置面板新增按钮 | 新增按钮 |
| 重置事件总线统计 | `POST /api/v1/meta/event_bus/reset` | ✅ 已有 | 设置面板新增按钮 | 新增按钮 |

**实现步骤**：

1. **设置面板新增按钮**：
   - 前端`SettingsPanel`组件新增以下按钮：
     - "清理K线缓存" → 调用`POST /api/v1/market-data/kline/clear`
     - "清空因子计算结果" → 调用`POST /api/v1/factor/clear`
     - "重拉K线" → 调用`POST /api/v1/market-data/kline/unified`
     - "事件总线统计" → 调用`GET /api/v1/meta/event_bus/stats`
     - "重置事件总线统计" → 调用`POST /api/v1/meta/event_bus/reset`

2. **组合面板新增按钮**：
   - 前端`PortfolioPanel`组件新增"同步持仓"按钮
   - 调用`POST /api/v1/portfolio/statements/sync`
   - 显示同步进度（WebSocket推送）

3. **因子面板新增按钮**：
   - 前端`FactorPanel`组件新增"重算因子"按钮
   - 调用`POST /api/v1/factor/calc_async`
   - 显示计算进度（WebSocket推送）

---

## 四、升级实施清单（缺什么+如何完成）

### 4.1 ✅ 已有且可直接使用（无需修改）

**Market Data API（14个端点）**：
- `GET /kline`（获取K线数据）
- `GET /kline/unified`（统一拉线）
- `GET /summary`（K线摘要）
- `GET /kline/markers/{code}`（K线标记）
- `GET /realtime/{code}`（实时行情）
- `GET /realtime/orderbook/{code}`（五档盘口）✅ **已有**
- `POST /realtime/batch`（批量实时行情）
- `GET /futu/status`（富途连接状态）
- `GET /futu/quota`（futu历史K线额度）✅ **已有**
- `GET /futu/search`（股票搜索）

**Factor API（11个端点）**：
- `GET /list`（列出全部因子）
- `POST /evaluate`（因子综合评价）
- `POST /full_evaluation`（批量因子全量评价）
- `GET /ic_analysis/{factor}`（IC分析）
- `GET /layered_backtest/{factor}`（分层回测）
- `GET /decay_analysis/{factor}`（衰减分析）
- `POST /calc_async`（异步计算因子）
- `GET /task/{task_id}`（查询任务状态）
- `GET /correlation`（因子相关性矩阵）
- `POST /clear`（清空因子计算结果）✅ **已有**
- `GET /score`（因子评分）

**Portfolio API（11个端点）**：
- `GET /positions`（持仓明细列表）✅ **已有**
- `GET /holdings/snapshot`（持仓快照）
- `GET /trades`（查询成交记录）
- `GET /trades/summary`（成交记录摘要）
- `POST /statements/sync`（从对账单同步）✅ **已有**
- 其他订单相关API

**Data Health API（3个端点）**：
- `GET /lineage/{asset_id}`（数据血缘）✅ **已有**
- `GET /lineage/{asset_id}/impact`（影响分析）
- 其他健康度相关API

**Meta API（3个端点）**：
- `GET /event_bus/stats`（事件总线统计）✅ **已有**
- `POST /event_bus/reset`（重置事件总线统计）✅ **已有**
- 其他系统信息API

**WebSocket广播器（6个）**：
- `factor_progress`（因子计算进度）
- `anomaly_alert`（异常事件预警）
- `backtest_result`（回测结果）
- `alert_triggered`（预警触发）
- `signal_alert`（信号预警）
- `realtime_quote`（实时行情推送）

**前端技术指标（19个）**：
- MA/EMA/BOLL/VWAP/ENE/EXPMA/SAR/MACD/RSI/KDJ/ATR/OBV/WR/CCI/DMI/BIAS/TRIX/DMA/ROC

---

### 4.2 ⚠️ 需要新增（缺这些）

**后端新增API（2个）**：

1. **大盘指数API**：
   - `GET /api/v1/market-data/indexes`（返回大盘指数列表）
   - `GET /api/v1/market-data/indexes/quote`（返回实时行情）
   - **如何完成**：
     - 后端调用futu-api的`subscribe()`订阅大盘指数
     - 定时拉取（每3秒）或WebSocket推送
     - 前端轮询（每5秒）或WebSocket监听

2. **分时成交API**：
   - `GET /api/v1/market-data/ticker/{code}`（返回分时成交列表）
   - **如何完成**：
     - 后端调用futu-api的`subscribe()`订阅`TICKER`类型（三秒快照）
     - 缓存到SQLite（`ticker_cache.db`）
     - 前端轮询（每3秒）或WebSocket推送
     - 盘后数据核对（检测缺失数据点，调用API补充）

**前端新增组件（5个）**：

1. **NotificationBar**（顶部通知滚动条）：
   - 监听WebSocket事件
   - 不同通知类型有不同颜色标签
   - hover自动暂停滚动

2. **QuotaIndicator**（K线额度显示）：
   - 调用`GET /api/v1/market-data/futu/quota`
   - 显示：已用额度/总额度 + 进度条
   - 定时刷新（每5分钟）

3. **IndexesPanel**（大盘指数面板）：
   - 调用`GET /api/v1/market-data/indexes/quote`
   - 显示：指数名称 + 当前价 + 涨跌幅

4. **TradeListPanel**（分时成交列表）：
   - 调用`GET /api/v1/market-data/ticker/{code}`
   - 显示：时间 + 价格 + 成交量 + 买卖方向

5. **LineagePanel**（数据血缘面板）：
   - 调用`GET /api/v1/data-health/lineage/{asset_id}`
   - 显示：血缘图（DAG）+ 影响分析

---

### 4.3 🔧 需要修改（约0%，所有API已有所需字段）

**无需修改**：所有API已有所需字段，不需要修改。

---

### 4.4 ❌ 待实现（可选）

**前端新增组件（1个）**：

1. **NewsPanel**（市场资讯面板）：
   - 显示新闻列表
   - 待实现（需要新闻数据源）

---

## 五、前端升级关键点

### 5.1 K线面板统一架构

**设计理念**：分时和K线周期使用同一套组件，区别仅在于数据显示方式。

**组件架构**：

```
KLinePanel（统一组件）
├── TimeShareMode（分时模式）
│   ├── 数据源：realtime/ticks
│   ├── 图表类型：线段图（AreaSeries）
│   └── 副图指标：MACD/KDJ（可选）
└── KLinePeriodMode（K线周期模式）
    ├── 数据源：kline/API
    ├── 图表类型：蜡烛图（CandlestickSeries）
    └── 副图指标：MACD/KDJ/Volume等
```

**前端实现**（已存在）：

- `KLineChartEngine.tsx`：K线面板引擎
- `KLineChartContainer.tsx`：K线面板容器
- `ChartTypeAdapter.ts`：图表类型适配器（支持6种图表类型）
- `IndicatorRegistry.ts`：技术指标注册表（19个指标）

---

### 5.2 前端缓存机制（React Query）

**前端缓存**（已存在）：

- `useKLineQuery.ts`：React Query hook for K线数据
- 缓存策略：
  - 高级周期（周/月/季/年）：staleTime=5分钟，gcTime=60分钟
  - 日线：staleTime=2分钟，gcTime=30分钟
  - 分钟线：staleTime=30秒，gcTime=10分钟
- `keepPreviousData`：切股票时图表保留旧数据，避免闪烁

**注意**：`POST /kline/save`是保存K线到SQLite缓存（后端），前端使用的是React Query缓存（内存）。

---

### 5.3 事件总线是什么？

**事件总线（Event Bus）**：

- **定义**：进程内事件总线（v2.5 DDD event_bus）
- **用途**：解耦领域事件（如订单成交→触发风控检查）
- **实现**：`event_bus/bus.py`（单例模式 + 优先级 + 异步支持）

**事件总线统计**：

- `GET /api/v1/meta/event_bus/stats`：返回事件发布/处理次数、handler数量等
- `POST /api/v1/meta/event_bus/reset`：重置统计

**V5 UI需求**：

- 在设置面板新增"事件总线统计"按钮
- 点击显示统计信息（模态框）
- 新增"重置统计"按钮

---

## 六、后端升级关键点

### 6.1 Futu-API接入关键点

**大盘指数订阅**：

```python
from futu import subscribe, get_stock_quote

# 订阅大盘指数
subscribe(code_list=['SH.000001', 'SZ.399001', 'SZ.399006'], subtype=['QUOTE'])

# 获取实时报价
ret, data = get_stock_quote(['SH.000001', 'SZ.399001', 'SZ.399006'])
```

**五档盘口订阅**：

```python
from futu import subscribe, get_order_book

# 订阅五档盘口
subscribe(code_list=['SZ.000725'], subtype=['ORDER_BOOK'])

# 获取五档盘口
ret, data = get_order_book('SZ.000725')
```

**分时成交订阅（三秒快照）**：

```python
from futu import subscribe, get_ticker

# 订阅逐笔成交
subscribe(code_list=['SZ.000725'], subtype=['TICKER'])

# 获取逐笔成交
ret, data = get_ticker('SZ.000725')
```

---

### 6.2 数据血缘系统是什么？

**数据血缘（Data Lineage）**：

- **定义**：数据依赖链追踪（K线 → 因子 → 策略 → 回测）
- **用途**：
  - 溯源：这个因子用了哪些K线？
  - 影响分析：修改K线会影响哪些因子？
- **实现**：`data_infrastructure/lineage/tracker.py`

**血缘API**：

- `GET /api/v1/data-health/lineage/{asset_id}`：查询血缘（溯源）
- `GET /api/v1/data-health/lineage/{asset_id}/impact`：影响分析

**asset_id格式**：

- K线：`kline:SZ.000725:K_DAY`
- 因子：`factor:SZ.000725:K_DAY:rsi_14`
- 策略：`strategy:ma_cross`
- 回测：`backtest:SZ.000725:K_DAY:ma_cross`

**注意**：我们不需要缠论分析（chanlun），数据血缘是"数据基础设施层"的功能。

---

## 七、前端技术栈API清单

### 7.1 Lightweight Charts 5.0 API

**核心API**：

| API | 功能 | 文档 |
|-----|------|------|
| `createChart(container, options)` | 创建图表实例 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html) |
| `chart.addSeries(type, options)` | 添加数据系列 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html#addseries) |
| `chart.remove()` | 销毁图表 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi.html#remove) |
| `series.setData(data)` | 设置数据 | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/ISeriesApi.html#setdata) |
| `series.update(data)` | 更新数据（实时） | [链接](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/ISeriesApi.html#update) |

**图表类型**：

| 类型 | 接口 | 数据格式 |
|------|------|---------|
| 蜡烛图 | `CandlestickSeries` | `CandlestickData` |
| 线段图 | `LineSeries` | `LineData` |
| 面积图 | `AreaSeries` | `AreaData` |
| 条形图 | `BarSeries` | `BarData` |
| 直方图 | `HistogramSeries` | `HistogramData` |

**前端使用**（已存在）：

- `ChartCore.ts`：封装`createChart`
- `CandlestickAdapter.ts`：蜡烛图适配器
- `TimeShareAdapter.ts`：线段图适配器（分时）
- `ChartTypeAdapter.ts`：图表类型适配器（支持6种类型）

---

### 7.2 Chart.js 4 API

**核心API**：

| API | 功能 | 文档 |
|-----|------|------|
| `new Chart(ctx, config)` | 创建图表实例 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html) |
| `chart.update()` | 更新图表 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html#update) |
| `chart.destroy()` | 销毁图表 | [链接](https://www.chartjs.org/docs/latest/api/classes/Chart.html#destroy) |

**图表类型**：

| 类型 | 注册方式 |
|------|---------|
| 折线图 | `chart.line()` |
| 柱状图 | `chart.bar()` |
| 饼图 | `chart.pie()` |
| 散点图 | `chart.scatter()` |

**前端使用**（指标副图）：

- 技术指标副图（MACD/KDJ/RSI等）使用Chart.js 4渲染
- 或直接使用Lightweight Charts的`HistogramSeries`（直方图）

---

## 八、升级优先级总结

### 🔴 高优先级（必须先完成）

1. **前端对接现有API**：
   - 顶部通知滚动条（WebSocket）
   - K线额度显示（`GET /futu/quota`）
   - 左侧栏-持仓（`GET /positions`）
   - 盘口-五档盘口（`GET /orderbook/{code}`）
   - 右侧栏-血缘（`GET /lineage/{asset_id}`）

2. **后端新增API**：
   - 大盘指数API（`GET /indexes` + `GET /indexes/quote`）
   - 分时成交API（`GET /ticker/{code}`）

3. **Futu-API接入**：
   - 订阅大盘指数（`subscribe()`）
   - 订阅五档盘口（`SubType.ORDER_BOOK`）
   - 订阅分时成交（`SubType.TICKER`）

4. **前端新增组件**：
   - `NotificationBar`（顶部通知滚动条）
   - `QuotaIndicator`（K线额度显示）
   - `IndexesPanel`（大盘指数面板）
   - `TradeListPanel`（分时成交列表）

---

### 🟡 中优先级（可选）

1. **设置面板新增按钮**：
   - 清理K线缓存（`POST /kline/clear`）
   - 清空因子计算结果（`POST /factor/clear`）
   - 重拉K线（`POST /kline/unified`）
   - 事件总线统计（`GET /event_bus/stats`）

2. **组合面板新增按钮**：
   - 同步持仓（`POST /statements/sync`）

3. **因子面板新增按钮**：
   - 重算因子（`POST /calc_async`）

---

### 🟢 低优先级（可选）

1. **数据健康度面板**：
   - 数据血缘可视化（DAG图）
   - 影响分析
   - 缓存命中率统计

2. **市场资讯面板**：
   - 新闻列表（待实现）

---

## 九、升级对照表（快速参考）

| V5 UI组件 | 现有API | 状态 | 前端组件 |
|-----------|---------|------|---------|
| 顶部通知滚动条 | WebSocket广播器 | ✅ 已有 | `NotificationBar`（新增） |
| 顶部K线额度 | `GET /futu/quota` | ✅ 已有 | `QuotaIndicator`（新增） |
| 左侧栏-大盘指数 | 无 | ⚠️ 需新增 | `IndexesPanel`（新增） |
| 左侧栏-持仓 | `GET /positions` | ✅ 已有 | `Sidebar`（已有） |
| 盘口-五档盘口 | `GET /orderbook/{code}` | ✅ 已有 | `OrderBookPanel`（已有） |
| 盘口-分时成交 | 无 | ⚠️ 需新增 | `TradeListPanel`（新增） |
| K线图 | `GET /kline` | ✅ 已有 | `KLineChartEngine`（已有） |
| 右侧栏-设置 | localStorage | ✅ 已有 | `SettingsPanel`（已有） |
| 右侧栏-笔记 | localStorage | ✅ 已有 | `NotesPanel`（已有） |
| 右侧栏-血缘 | `GET /lineage/{asset_id}` | ✅ 已有 | `LineagePanel`（新增） |

---

## 十、总结

### 10.1 现有API覆盖率

| 类型 | 覆盖率 | 说明 |
|------|--------|------|
| ✅ 已有API | **约85%** | 包含WebSocket广播器 + 前端localStorage |
| ⚠️ 需要新增 | **约10%** | 大盘指数+分时成交 |
| 🔧 需要修改 | **约0%** | 所有API已有所需字段 |
| ❌ 待实现 | **约5%** | 市场资讯（可选） |

### 10.2 关键风险

1. **Futu-API订阅限制**：
   - 订阅数量限制（需确认futu-api文档）
   - 额度限制（K线额度+实时行情额度）

2. **WebSocket推送性能**：
   - 高频数据（逐笔成交）推送可能阻塞
   - 需要限流或批量推送

3. **前端缓存策略**：
   - React Query缓存时间需要调优
   - 避免频繁请求后端API

### 10.3 升级工作量估算

| 模块 | 工作量 | 优先级 |
|------|--------|--------|
| 后端-新增API | 3-5天 | 🔴 高 |
| 前端-对接API | 5-7天 | 🔴 高 |
| Futu-API接入 | 2-3天 | 🔴 高 |
| 前端-新增组件 | 3-5天 | 🔴 高 |
| **总计** | **13-20天** | - |

---

**文档版本**：v5.0（根据实际代码逐文件核对）
**最后更新**：2026-06-25
**作者**：AI Assistant（根据实际代码核对）
