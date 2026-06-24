# Mock 数据接入财联社调研报告

> 调研日期：2026-06-24
> 调研范围：前端 3 处 Mock 数据残留 → 真实数据源接入可行性
> 关联文档：[项目代码与架构文档核对报告](./项目代码与架构文档核对报告.md) §6.2

---

## 一、当前 Mock 数据残留清单

经全量扫描 `frontend/src/`，共发现 **3 处 Mock 数据残留**，均标注"待后端接入后替换"：

### 1.1 MarketInsight.tsx — 市场摘要 + 快讯

**文件**：`frontend/src/shared/components/kline/MarketInsight.tsx`

| Mock 项 | 内容 | 期望后端 API |
|---------|------|-------------|
| `MARKET_SUMMARY` | 上证/深证/创业板指数 + 北向资金（4 条硬编码） | `quote.marketSummary` |
| `NEWS_TICKER` | 3 条硬编码快讯（央行/半导体/宁德时代） | `news.feed` |

**影响**：用户在 CenterPanel 顶部看到的是假市场数据，非实时行情。

### 1.2 StrategyMonitorPanel.tsx — 策略监控面板

**文件**：`frontend/src/domains/strategy/components/StrategyMonitorPanel.tsx`

| Mock 项 | 内容 | 期望后端 API |
|---------|------|-------------|
| `mockData(symbol)` | 胜率矩阵（多头/空头/震荡） | `strategy.performance` |
| `mockData(symbol)` | 关键指标（Sharpe/MaxDD/胜率/年化/盈亏比） | `strategy.performance` |
| `mockData(symbol)` | 预警提示（3 条硬编码） | `alert.list` |
| `mockData(symbol)` | 最近信号（4 条硬编码） | `signal.recent` |

**影响**：用户在策略监控面板看到的是基于 symbol 哈希的伪随机假数据。

### 1.3 FeatureContent.tsx — 详细行情面板

**文件**：`frontend/src/domains/market-data/components/FeatureContent.tsx`

| Mock 项 | 内容 | 期望后端 API |
|---------|------|-------------|
| `mockQuoteDetail(symbol)` | 开盘/最高/最低/昨收/成交量/成交额/换手率/市盈率/市值 | `quote.detail` |
| `mockOrderBook(symbol)` | 买卖五档盘口 | `quote.orderBook` |
| `TECH_SIGNALS` | 5 条硬编码技术面信号 | `indicator.signals` |
| `CAPITAL_FLOW` | 3 条硬编码资金面数据 | `capital.flow` |
| `SECTOR_INFO` | 硬编码板块/同行信息 | `sector.info` |

**影响**：用户在详细行情面板看到的是假行情数据。

---

## 二、当前项目数据源架构

### 2.1 唯一数据源：富途 OpenD

当前项目**仅有一个外部数据源**——富途 OpenD：

```
富途 OpenD (本地网关)
  └─ FutuMarketDataRepository (infrastructure/market_data/)
       ├─ K线数据 (get_kline)
       ├─ 实时行情 (subscribe_quote / get_realtime_quote)
       ├─ 股票基础信息 (get_stock_basic)
       └─ 持仓/订单 (get_positions / get_orders)
```

**架构约束**（来源：`00-project-overview.md` + `07-security.md`）：
- ❌ 业务代码 `import futu`（必须通过 `FutuMarketDataRepository`）
- ❌ domain/application 层 `import futu`
- ✅ 通过 Protocol Repository 抽象数据源

### 2.2 富途 OpenD 能提供的数据

| 数据类型 | 富途能否提供 | 当前是否接入 |
|---------|-------------|-------------|
| K线（多周期） | ✅ | ✅ 已接入 |
| 实时行情（报价） | ✅ | ✅ 已接入 |
| 股票基础信息 | ✅ | ✅ 已接入 |
| 盘口五档 | ✅ `get_order_book` | ❌ 未接入 |
| 持仓/订单 | ✅ | ✅ 已接入 |
| **市场指数摘要** | ✅ 可通过订阅指数代码 | ❌ 未接入 |
| **新闻快讯** | ❌ 不提供 | — |
| **资金面（主力/北向）** | ⚠️ 部分支持 | ❌ 未接入 |
| **板块/同行** | ⚠️ 部分支持 | ❌ 未接入 |
| **策略胜率/回测指标** | ❌ 属于本项目计算 | ❌ 需自研 |

---

## 三、财联社（cls.cn）接入可行性分析

### 3.1 财联社简介

财联社是国内领先的财经资讯平台，提供：
- 7×24 实时电报（快讯）
- 市场摘要
- 个股资讯
- 板块动态

### 3.2 接入方式对比

| 方式 | 可行性 | 成本 | 合规风险 | 推荐度 |
|------|--------|------|---------|--------|
| **官方 API（付费）** | ✅ 高 | 付费订阅 | 低（官方授权） | ⭐⭐⭐⭐⭐ |
| **网页爬虫** | ⚠️ 中 | 低 | **高**（违反 robots.txt / 反爬） | ⭐ 不推荐 |
| **RSS 订阅** | ⚠️ 低 | 免费 | 中 | ⭐⭐ |
| **第三方聚合 API** | ✅ 中 | 低-中 | 中 | ⭐⭐⭐ |

### 3.3 官方 API 调研

财联社官方提供付费 API 服务（财联社数据 API），主要接口：

| 接口 | 说明 | 对应 Mock 项 |
|------|------|-------------|
| `/telegraph/list` | 7×24 电报列表 | `NEWS_TICKER` |
| `/telegraph/stock/{code}` | 个股相关电报 | 个股资讯 |
| `/market/summary` | 市场摘要 | `MARKET_SUMMARY` |

**约束**：
- 需要付费订阅（个人版约 ¥XXX/月）
- 需要申请 API Key
- 有调用频率限制

### 3.4 替代方案：新浪财经 / 东方财富

| 平台 | 快讯 | 市场摘要 | 资金面 | 免费 |
|------|------|---------|--------|------|
| 财联社 | ✅ 专业 | ✅ | ❌ | ❌ 付费 |
| 新浪财经 | ✅ | ✅ | ✅ | ⚠️ 非官方 API |
| 东方财富 | ✅ | ✅ | ✅ | ⚠️ 非官方 API |
| Tushare | ❌ | ✅ | ✅ | ✅ 积分制 |

---

## 四、推荐接入方案

### 4.1 分层接入策略（按优先级）

#### P1：富途 OpenD 已有能力（零成本，优先做）

**立即可做**，无需引入新数据源：

| Mock 项 | 富途能力 | 实现方式 |
|---------|---------|---------|
| `MARKET_SUMMARY` 指数 | ✅ 订阅 `SH.000001` 等指数代码 | 新增 `get_market_summary()` |
| `mockQuoteDetail` 行情 | ✅ `get_stock_snapshot` | 新增 `get_quote_detail()` |
| `mockOrderBook` 盘口 | ✅ `get_order_book` | 新增 `get_order_book()` |

**实现路径**：
1. `infrastructure/market_data/futu_repository.py` 新增 3 个方法
2. `domains/market_data/services.py` 新增对应服务方法
3. `presentation/api/v1/market_data.py` 新增 3 个端点
4. orval 重新生成 hooks
5. 前端组件替换 Mock 为 orval hooks

#### P2：策略监控面板（项目自研，零外部依赖）

| Mock 项 | 数据来源 | 实现方式 |
|---------|---------|---------|
| 胜率矩阵 | 回测引擎计算 | 复用 `BacktestEngine` |
| 关键指标 | 回测结果 | 复用 `PerformanceMetrics` |
| 预警提示 | 告警引擎 | 复用 `AlertEngine` |
| 最近信号 | 信号生成器 | 复用 `SignalGenerator` |

**实现路径**：
1. `applications/strategy/services.py` 新增 `get_strategy_performance()`
2. 该服务编排 BacktestEngine + AlertEngine + SignalGenerator
3. 新增 `/api/v1/strategy/performance/{symbol}` 端点
4. 前端 StrategyMonitorPanel 用 orval hooks 替换 mockData

#### P3：新闻快讯（需引入新数据源）

| Mock 项 | 推荐数据源 | 备注 |
|---------|-----------|------|
| `NEWS_TICKER` 快讯 | 财联社官方 API（付费）或 Tushare（免费积分） | 需评估成本 |
| `CAPITAL_FLOW` 资金面 | Tushare / 东方财富 | Tushare 积分制 |
| `SECTOR_INFO` 板块 | 富途 `get_plate_list` + `get_plate_stock` | 零成本 |

### 4.2 数据源扩展架构设计

当前项目通过 Protocol Repository 抽象数据源，扩展新数据源**不需要改动领域层**：

```python
# domains/market_data/repositories.py — 领域层定义 Protocol（不变）
class NewsRepository(Protocol):
    def get_news_feed(self, limit: int = 10) -> list[NewsItem]: ...

# infrastructure/news/cls_repository.py — 新增财联社实现
class ClsNewsRepository:
    """财联社新闻数据源"""
    def __init__(self, api_key: str, base_url: str): ...
    def get_news_feed(self, limit: int = 10) -> list[NewsItem]: ...

# infrastructure/news/tushare_repository.py — 或 Tushare 实现
class TushareNewsRepository:
    """Tushare 新闻数据源（免费积分制）"""
    def get_news_feed(self, limit: int = 10) -> list[NewsItem]: ...

# presentation/api/v1/deps.py — Depends 工厂切换
def get_news_repo() -> NewsRepository:
    if settings.NEWS_DATA_SOURCE == "cls":
        return ClsNewsRepository(api_key=settings.CLS_API_KEY)
    return TushareNewsRepository(token=settings.TUSHARE_TOKEN)
```

### 4.3 配置项设计

```python
# config/settings.py 新增
NEWS_DATA_SOURCE: str = "tushare"  # cls / tushare / none
CLS_API_KEY: Optional[str] = None
CLS_BASE_URL: str = "https://api.cls.cn/v1"
TUSHARE_TOKEN: Optional[str] = None
```

---

## 五、实施路线图

### Phase 1（零成本，立即可做）

| 任务 | 工作量 | 依赖 |
|------|--------|------|
| 富途 `get_order_book` 接入 | 小 | 无 |
| 富途指数摘要接入 | 小 | 无 |
| 富途 `get_stock_snapshot` 接入 | 小 | 无 |
| 板块数据接入（富途 `get_plate_list`） | 中 | 无 |
| 策略监控面板接入回测引擎 | 中 | BacktestEngine ✅ |

**预期**：消除 3 处 Mock 中的 2.5 处（行情/盘口/指数/板块/策略监控）。

### Phase 2（需评估成本）

| 任务 | 工作量 | 依赖 |
|------|--------|------|
| 新闻快讯数据源选型 | 调研 | 成本评估 |
| 财联社 API 接入（付费） | 中 | API Key |
| 或 Tushare 新闻接入（免费） | 中 | Tushare Token |
| 资金面数据接入 | 中 | 数据源确定 |

**预期**：消除剩余 0.5 处 Mock（新闻快讯 + 资金面）。

---

## 六、结论与建议

### 6.1 核心结论

1. **3 处 Mock 中，2.5 处可通过富途 OpenD 已有能力消除**（零成本、零新依赖）
2. **新闻快讯（0.5 处）需引入新数据源**，财联社是专业首选但需付费
3. **当前架构支持数据源扩展**，通过 Protocol Repository 抽象，新增数据源不破坏 DDD 边界

### 6.2 推荐方案

| 优先级 | 方案 | 理由 |
|--------|------|------|
| **P1 立即做** | 富途 OpenD 补齐盘口/指数/快照 API | 零成本、零依赖、架构已支持 |
| **P1 立即做** | 策略监控面板接入回测引擎 | 项目自研、复用已有能力 |
| **P2 评估后做** | 新闻快讯接入 Tushare（免费） | 个人项目优先免费方案 |
| **P3 远期** | 财联社付费 API | 需求强烈且预算允许时 |

### 6.3 架构合规性

- ✅ 新增数据源通过 Protocol Repository 抽象（不违反 DDD）
- ✅ 新闻数据源放 `infrastructure/news/`（基础设施层）
- ✅ 领域层只定义 `NewsRepository` Protocol（不 import 具体实现）
- ✅ 通过 `Depends()` 工厂切换数据源（配置驱动）
- ❌ 不做网页爬虫（合规风险 + 反爬不稳定）

---

*调研完成时间：2026-06-24*
*调研基线：富途 OpenD 唯一数据源 + Protocol Repository 架构*
