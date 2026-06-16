# lianghua 前端 DDD 架构与各领域设计 v1.0

> **文档版本**: v1.0（2026-06-16 修订：与后端 v2 DDD 文档对齐）
> **基于**: [V3_ARCHITECTURE_AMENDMENT.md](./V3_ARCHITECTURE_AMENDMENT.md)（项目目标裁决）+ [后端DDD重构迁移计划-v2.md](./后端DDD重构迁移计划-v2.md)（后端架构 7 上下文）
> **创建日期**: 2026-06-16
> **性质**: 前端架构与各领域实现规范
> **配套**:
> - [V3_ARCHITECTURE_REDESIGN.md](./V3_ARCHITECTURE_REDESIGN.md) — V3 架构底稿
> - [V3_ARCHITECTURE_AMENDMENT.md](./V3_ARCHITECTURE_AMENDMENT.md) — 目标裁决（本地化 / 单租户 / 不做集群/多租户）
> - [后端DDD重构迁移计划-v2.md](./后端DDD重构迁移计划-v2.md) — 后端 7 上下文（market_data/factor/strategy/backtest/portfolio/alert + risk 独立）⏵ v2
> - [商业化量化平台现状与路线图-v1.md](./商业化量化平台现状与路线图-v1.md) — 功能盘点
> - `frontend/README.md` — 已落地的基础设施
> - `frontend/src/` — 已建好的目录与基础代码

---

## 0. 项目目标再确认（来自 AMENDMENT §1）

```
✅ 本地化部署（不走 SaaS、不上云）
✅ 单租户（无账号/无权限/无 RBAC）
✅ 不做微服务、不做集群、不做套利、不做移动端
✅ 数据源以 futu-api 为主
✅ 未来可能做本地 LLM（Ollama / llama.cpp）
✅ 一切围绕"本地化部署的量化软件开发"展开
```

**没有账号概念**：本项目**无登录页、无注册页、无 user_id 字段**。所有"用户配置"通过 `.env` 或本地配置文件管理。这是与商业化产品的根本区别。

---

## 1. 前端 DDD 架构总览

### 1.1 与后端的对称映射

后端 v2 按 DDD 边界上下文拆 **7 个领域**（market_data / factor / strategy / backtest / portfolio / alert / **risk 独立**），前端**镜像对齐**：

| 前端领域 | 对应后端 | 业务职责 | 1:1 关系 |
|---|---|---|---|
| `domains/market-data/` | `domains/market_data/` | K线展示、实时行情、复权、虚拟K线、多周期 | ✅ 1:1 |
| `domains/factor/` | `domains/factor/` | 因子库浏览、计算、评价、组合 | ✅ 1:1 |
| `domains/strategy/` | `domains/strategy/` | 策略编辑器、信号展示、回测关联 | ✅ 1:1 |
| `domains/backtest/` | `domains/backtest/` | 回测任务、参数优化、结果分析、报告数据 | ✅ 1:1 |
| `domains/portfolio/` | `domains/portfolio/` 🆕 | 模拟交易、订单、持仓、资金 | ✅ 1:1（v1 后端无，v2 新增） |
| `domains/monitor/` | `domains/alert/` | 实时预警、通知订阅 | ✅ 1:1（前端 UX 命名） |
| `domains/report/` | `domains/backtest/report.py` | PnL 报告、HTML 导出 | ✅ 1:1（前端 UX 拆分） |
| `domains/risk/` 🆕 | `domains/risk/` 🆕 | 止损止盈、仓位控制、回撤、夏普（独立领域） | ✅ 1:1（v2 后端独立，前端同步） |
| `shared/` | `shared/` | 跨领域共享（HTTP/WS/Theme/State/Types/Utils） | ✅ 镜像 |
| `infrastructure/` | `infrastructure/` | API 客户端、缓存、监控、BFF、LLM 客户端 | ✅ 镜像 |

**为什么 risk 要独立成前端领域？**

- v1 后端把 risk 塞进 strategy 是错的——风险算法（止损/止盈/集中度/夏普）是独立数学库，前端需独立页面展示风控参数
- v2 后端已修正（risk 独立），前端**镜像对齐**——`domains/risk/` 包含独立组件（RiskDashboard / StopLossConfig / DrawdownChart / SharpeMetrics）
- 单一职责：risk 不再混入 strategy / portfolio 组件

**为什么 monitor / report 前端叫法与后端不同？**

- `monitor` = 后端 `alert`（预警+通知）——前端按"实时监控"用户视角命名
- `report` = 后端 `backtest/report.py`（HTML 报告）——前端按"报告中心"用户视角命名
- 这是 DDD 灵活性的体现：**后端按业务内聚，前端按 UX 拆**，两者不必严格命名一致

### 1.2 与 V3 §9.2 文档的对应

V3 §9.2 给出 4 个领域（backtest/factor/strategy/portfolio），本文件**扩展为 8 个领域**，并明确"前端为 UX 内聚，后端为业务内聚，两者不必严格 1:1"。

| V3 §9.2 领域 | 本文件领域 | 差异原因 |
|---|---|---|
| backtest | backtest | 完全对应 |
| factor | factor | 完全对应 |
| strategy | strategy | 完全对应 |
| portfolio | **portfolio** + **monitor** + **report** | 拆分：交易/监控/报告各自独立 |
| — | market-data | V3 §9.2 没说，但 README §架构画了 K线模块，**补上** |
| — | **risk** 🆕 | V3 §9.2 没明确，v2 后端独立后前端镜像 |

### 1.3 8 个领域 → 4 个核心 + 4 个支撑

```
核心领域（用户主要工作流 4 个）:
  1. market-data  ─ 看数据
  2. factor       ─ 找信号
  3. strategy     ─ 写规则
  4. backtest     ─ 验证想法

支撑领域（4 个，与后端 v2 完全 1:1）:
  5. portfolio    ─ 模拟下单、持仓、资金        (↔ backend/domains/portfolio)
  6. monitor      ─ 实时预警、通知              (↔ backend/domains/alert)
  7. report       ─ 报告生成、HTML 导出         (↔ backend/domains/backtest/report.py)
  8. risk         ─ 风控参数、止损止盈、夏普     (↔ backend/domains/risk  🆕 v2 独立)
```

> **risk 独立建领域（v1 → v1.0 修订）**：
> - 旧版（v1 初稿）risk 嵌入 strategy + portfolio 组件，理由是"避免跨领域引用"
> - **新版（v1.0）** 改为独立领域，与后端 v2 镜像
> - **理由变更**：v2 后端 risk 独立后，前端要展示风控页面（RiskDashboard / DrawdownChart），独立领域更内聚
> - **代价**：strategy + portfolio 组件通过 `useRiskConfig()` 共享风控配置（轻度跨领域，但通过 application 层而非直接 import）

---

## 2. 前端四层架构（与后端镜像）

```
┌─────────────────────────────────────────────────────────────┐
│  app/                                  表现层 (Application)  │
│  - AppLayout / main.tsx / pages/                            │
│  - 路由（react-router-dom）                                 │
│  - 主题 / 全局错误边界                                      │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  domains/                               业务领域 (8 个)      │
│  market-data / factor / strategy / backtest /               │
│  portfolio / monitor / report / risk                       │
│  每个领域: components / hooks / services / types / utils    │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  shared/                                共享内核              │
│  - services/ (apiClient / wsService)                        │
│  - store/   (ui / app / notification)                        │
│  - hooks/   (useApi / useWebSocket / useDebounce / ...)     │
│  - types/   (api / errorCodes / common)                      │
│  - utils/   (format / formatters)                            │
│  - theme/   (palette / typography / theme)                  │
│  - config/  (constants / LAYOUT / COLORS)                    │
│  - components/ (通用组件: DataTable / Chart / Loading)      │
└─────────────────────────────────────────────────────────────┘
                          ↓ uses
┌─────────────────────────────────────────────────────────────┐
│  infrastructure/                        基础设施             │
│  - api/         (orval generated + customInstance)          │
│  - cache/       (queryClient)                                │
│  - monitoring/  (OpenTelemetry)                              │
│  - llm/         (Ollama HTTP client, Phase 7)                │
│  - bff/         (BFF 路由，未来)                              │
└─────────────────────────────────────────────────────────────┘
```

**依赖规则**（与后端一致）：
- app/ → domains/, shared/, infrastructure/
- domains/ → shared/, infrastructure/
- shared/ → infrastructure/
- infrastructure/ → 不依赖其他层（最底层）
- **禁止反向依赖**（如 domains/ 不能 import app/）

---

## 3. 目录结构（完整）

```
frontend/
├── README.md                                # 已有
├── package.json                             # 已有（24 deps）
├── tsconfig.json / tsconfig.node.json       # 已有
├── vite.config.ts / vitest.config.ts        # 已有
├── orval.config.ts / biome.json             # 已有
├── index.html                               # 已有
├── public/
└── src/
    ├── main.tsx                             # 入口（已有）
    │
    ├── app/                                 # 表现层
    │   ├── AppLayout.tsx                    # 主布局（已有占位）
    │   ├── ErrorBoundary.tsx                # 错误边界（待补）
    │   ├── pages/                           # 页面（react-router-dom）
    │   │   ├── home/HomePage.tsx
    │   │   ├── market/                      # 路由到 domains/market-data/components
    │   │   ├── factor/                      # 路由到 domains/factor/components
    │   │   ├── strategy/                    # 路由到 domains/strategy/components
    │   │   ├── backtest/                    # 路由到 domains/backtest/components
    │   │   ├── portfolio/                   # 路由到 domains/portfolio/components
    │   │   ├── monitor/                     # 路由到 domains/monitor/components
    │   │   └── report/                      # 路由到 domains/report/components
    │   └── api/                             # BFF（未来，Phase 6+）
    │
    ├── domains/                             # 8 个领域
    │   ├── market-data/
    │   │   ├── components/                  # KLineChart / RealtimeQuote / MultiPeriodSelector
    │   │   ├── hooks/                       # useKLine / useRealtimeQuote / useAdjustment
    │   │   ├── services/                    # marketDataService (orval hooks 二次包装)
    │   │   ├── types/                       # KLine, Stock, AdjustmentType
    │   │   └── utils/                       # resample / mergePeriods
    │   │
    │   ├── factor/
    │   │   ├── components/                  # FactorList / FactorCalculator / FactorEvaluation
    │   │   ├── hooks/                       # useFactors / useCalculateFactor / useEvaluateFactor
    │   │   ├── services/
    │   │   ├── types/                       # Factor, FactorValue, FactorEvaluation
    │   │   └── utils/                       # 因子分类 / 排序
    │   │
    │   ├── strategy/
    │   │   ├── components/                  # StrategyEditor / SignalList / StrategyList
    │   │   ├── hooks/                       # useStrategies / useSignals / useStrategyCode
    │   │   ├── services/
    │   │   ├── types/                       # Strategy, Signal, ParameterSet
    │   │   └── utils/                       # 代码高亮 / 参数校验
    │   │
    │   ├── backtest/
    │   │   ├── components/                  # BacktestForm / BacktestResult / EquityCurveChart / OptimizationPanel
    │   │   ├── hooks/                       # useBacktest / useOptimization / useBenchmark
    │   │   ├── services/
    │   │   ├── types/                       # Backtest, EquityCurve, OptimizationResult
    │   │   └── utils/                       # 绩效指标计算 / Monte Carlo 模拟
    │   │
    │   ├── portfolio/                       # 模拟交易（V3 提到）
    │   │   ├── components/                  # OrderForm / PositionsTable / CashFlowChart
    │   │   ├── hooks/                       # useOrders / usePositions / useCash
    │   │   ├── services/
    │   │   ├── types/                       # Order, Position, Cash, Trade
    │   │   └── utils/                       # 持仓盈亏计算 / 资金曲线
    │   │
    │   ├── monitor/                         # 实时监控
    │   │   ├── components/                  # RealtimeAlertList / AlertRuleEditor / NotificationPanel
    │   │   ├── hooks/                       # useAlerts / useAlertRules / useRealtimeMonitor
    │   │   ├── services/
    │   │   ├── types/                       # AlertRule, AlertEvent, Notification
    │   │   └── utils/                       # 通知去重 / 冷却
    │   │
    │   ├── report/                          # 报告生成
    │   │   ├── components/                  # PnLReport / HoldingsReport / TradesReport / ReportExportPanel
    │   │   ├── hooks/                       # usePnLReport / useHoldingsReport / useTradesReport / useExport
    │   │   ├── services/
    │   │   ├── types/                       # PnLReport, HoldingsReport, TradesReport
    │   │   └── utils/                       # HTML 模板 / 图表数据准备
    │   │
    │   └── risk/                            # 🆕 v1.0 独立领域（↔ backend/domains/risk）
    │       └── (空目录，标记废弃)
    │
    ├── shared/                              # 共享内核（已有，27 个文件）
    │   ├── services/   apiClient.ts / wsService.ts
    │   ├── store/      uiStore / useAppStore / useNotificationStore
    │   ├── hooks/      useApi / useWebSocket / useDebounce / useLocalStorage
    │   ├── types/      api.ts / errorCodes.ts / common.ts
    │   ├── utils/      format.ts / formatters.ts / index.ts
    │   ├── theme/      palette.ts / typography.ts / theme.ts
    │   ├── config/     constants.ts
    │   └── components/ DataTable / Chart / LoadingSpinner / ErrorBoundary / Modal / ...
    │
    ├── infrastructure/                      # 基础设施（已有 + 待补）
    │   ├── api/         customInstance.ts / generated/  (orval 产物)
    │   ├── cache/       queryClient.ts
    │   ├── monitoring/  (待补: OpenTelemetry)
    │   ├── llm/         (待补: Ollama client, Phase 7)
    │   └── bff/         (待补: BFF 路由，Phase 6+)
    │
    └── test/                                # 测试基建
        └── setup.ts                        # jsdom + jest-dom + IO mock
```

---

## 4. 8 个领域详细设计

> 每个领域章节包含：**职责** / **技术栈** / **文件清单** / **核心组件** / **与后端契约** / **验收标准**。

---

### 4.1 market-data 领域（数据展示）

#### 职责
- 展示历史 K 线（多周期：1分/5分/15分/30分/60分/日/周/月）
- 展示实时行情快照（quote / order book 简化版）
- 复权处理（前复权/后复权/不复权）
- 虚拟 K 线合成（多周期共振）
- 股票基础信息（代码、名称、所属市场）

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| K 线图表 | **lightweight-charts 5.0** | requirements.txt 已锁 |
| 副图指标 | chart.js 4.4 + react-chartjs-2 5.2 | README + 旧项目 |
| HTTP 数据 | orval 生成的 React Query hooks + customInstance | 已落地 |
| WebSocket 推送 | `useWebSocket` + `wsService` | shared/hooks/useWebSocket.ts |
| 状态管理 | React Query（服务器状态，staleTime 5min） | shared/hooks/useApi.ts |
| 表格 | MUI DataGrid（v5.16.7+ 内置） | @mui/material |

#### 文件清单
```
domains/market-data/
├── components/
│   ├── KLineChart.tsx                  # 主 K 线（lightweight-charts 包装）
│   ├── KLineChartWithIndicators.tsx    # K 线 + 副图（MA/MACD/RSI/Volume）
│   ├── RealtimeQuotePanel.tsx          # 实时行情快照
│   ├── StockSearchBox.tsx              # 股票搜索（orval getStocksList）
│   ├── MarketSelector.tsx              # SH/SZ/HK/US 切换
│   ├── PeriodSelector.tsx              # K线周期切换
│   ├── AdjustmentToggle.tsx            # 前/后/不复权切换
│   ├── MultiPeriodGrid.tsx             # 多周期共振展示
│   └── DataTable.tsx                   # 通用表格（MUI DataGrid 包装）
├── hooks/
│   ├── useKLine.ts                     # 拉取 K 线（orval useGetKLine）
│   ├── useRealtimeQuote.ts             # WS 推送 + React Query 缓存
│   ├── useAdjustment.ts                # 复权类型切换
│   ├── useMultiPeriod.ts               # 多周期数据合并
│   ├── useStocks.ts                    # 股票列表
│   └── useMarketSnapshot.ts            # 市场快照
├── services/
│   └── marketDataService.ts            # 业务编排（合并多周期 + 复权计算）
├── types/
│   ├── index.ts                        # re-export
│   ├── KLine.ts                        # K 线数据结构
│   ├── Stock.ts                        # 股票信息
│   ├── Adjustment.ts                   # 复权枚举
│   └── Quote.ts                        # 实时行情
└── utils/
    ├── resample.ts                     # 周期重采样（前端 1min → 5min 等）
    ├── mergePeriods.ts                 # 多周期合并
    ├── formatTick.ts                   # 价格/成交量格式化
    └── applyAdjustment.ts              # 复权因子应用（仅显示）
```

#### 核心组件契约

**KLineChart.tsx**
```tsx
interface KLineChartProps {
  code: string;                    // 股票代码 SH.601138
  klineType: KLineType;            // 'K_1M' | 'K_5M' | ... | 'K_DAY'
  adjustment: AdjustmentType;      // 'NONE' | 'FORWARD' | 'BACKWARD'
  height?: number;                 // 默认 480
  indicators?: IndicatorConfig[];  // 副图指标 ['MA', 'VOL', 'MACD']
  onCrosshairMove?: (data: CrosshairData) => void;
}
```

**RealtimeQuotePanel.tsx**
- 通过 `wsService.subscribe('price_update', ...)` 接收推送
- 价格闪烁动画（涨红跌绿）
- 显示：当前价 / 涨跌 / 涨跌% / 成交量 / 成交额 / 高低开

#### 与后端契约
- GET `/api/v1/market_data/kline/{code}?kline_type=K_DAY&adjustment=FORWARD`
- GET `/api/v1/market_data/stocks` (股票列表)
- WS `/ws` 推送 `{type: 'price_update', data: {...}}`

#### 验收标准
- [ ] K线图能正确显示日/分钟级数据
- [ ] 副图指标（MA/MACD/RSI/Volume）能正确计算并显示
- [ ] 复权切换后图表数据正确变化
- [ ] 多周期网格能同时展示 4 个周期的 K 线
- [ ] 实时报价延迟 < 1s
- [ ] 股票搜索响应 < 500ms（10k 股票本地缓存）
- [ ] 切换股票不闪屏（KLineChart 内部缓存）
- [ ] TypeScript 严格模式无 error
- [ ] 组件单元测试覆盖率 > 70%
- [ ] `pnpm run check` 0 error
- [ ] `pnpm run typecheck` 0 error

---

### 4.2 factor 领域（因子系统）

#### 职责
- 因子库浏览（29 个预置因子 + 自定义因子）
- 因子计算（单股 / 批量）
- 因子评价（IC/IR/胜率/收益）
- 因子组合（多因子合成）
- 因子命名（**LLM 集成点**，Phase 7）

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 因子计算 | **后端 API**（前端不重算） | 后端 factor_lib.py |
| 评价计算 | **后端 API** + 前端展示 | 后端 evaluation.py |
| 图表 | chart.js + lightweight-charts | 已锁 |
| LLM 命名 | Ollama HTTP API (Phase 7) | ADR-007 |
| 表格 | MUI DataGrid | @mui/material |

#### 文件清单
```
domains/factor/
├── components/
│   ├── FactorList.tsx                 # 因子库列表（29 个因子）
│   ├── FactorCalculator.tsx           # 因子计算表单 + 进度
│   ├── FactorEvaluationPanel.tsx      # IC/IR 评价结果
│   ├── FactorCombinationEditor.tsx    # 因子组合编辑器
│   ├── FactorCorrelationHeatmap.tsx   # 因子相关性热力图
│   └── FactorLLMNamer.tsx             # LLM 因子命名（Phase 7）
├── hooks/
│   ├── useFactors.ts                  # 因子列表
│   ├── useCalculateFactor.ts          # 触发计算
│   ├── useFactorResults.ts            # 拉取结果
│   ├── useFactorEvaluation.ts         # 评价数据
│   ├── useFactorCombination.ts        # 组合数据
│   └── useFactorLLMName.ts            # LLM 命名（Phase 7）
├── services/
│   └── factorService.ts               # 业务编排（批量调用 + 进度跟踪）
├── types/
│   ├── Factor.ts                      # 因子定义
│   ├── FactorValue.ts                 # 因子值
│   ├── FactorEvaluation.ts            # 评价结果
│   └── FactorCombination.ts           # 因子组合
└── utils/
    ├── factorCategory.ts              # 因子分类（技术/量价/基本面）
    ├── icalculate.ts                  # 前端 IC 校验（与后端结果比对）
    └── sortFactors.ts                 # 按 IC/IR 排序
```

#### 核心组件契约

**FactorCalculator.tsx**
```tsx
interface FactorCalculatorProps {
  factorId: string;                   // 'rsi' | 'macd' | ...
  codes: string[];                    // ['SH.601138', ...]
  params: Record<string, number>;     // { period: 14 }
  onProgress?: (progress: number) => void;
  onComplete?: (results: FactorValue[]) => void;
}
```

**FactorEvaluationPanel.tsx**
- 展示：IC 均值 / IC 标准差 / IR / 胜率 / 多空收益
- 图表：IC 序列 / 因子值分布 / 多空累计收益

#### 与后端契约
- GET `/api/v1/factors/list` — 因子列表
- POST `/api/v1/factors/calculate` — 触发计算（async，返回 task_id）
- GET `/api/v1/factors/result/{task_id}` — 拉取结果
- GET `/api/v1/factors/evaluate?factor_id=rsi&period=12m` — 评价

#### 验收标准
- [ ] 因子列表正确显示 29 个预置因子
- [ ] 因子计算任务可触发 + 进度可见（WebSocket 推送）
- [ ] 评价结果与后端 evaluation.py 一致（前端抽样校验）
- [ ] 因子相关性热力图正确渲染
- [ ] 因子组合计算结果可保存（本地 SQLite，不依赖账号）
- [ ] LLM 因子命名（Phase 7）：提交因子定义，返回 3 个候选名称 + 描述
- [ ] 因子计算任务支持取消
- [ ] 批量计算 100 只股票 < 60s
- [ ] 组件单元测试覆盖率 > 70%

---

### 4.3 strategy 领域（策略层）

#### 职责
- 策略列表浏览
- 策略代码编辑（Python DSL）
- 策略信号查看
- 策略回测关联
- 自定义策略注册
- 策略代码生成（**LLM 集成点**，Phase 7）

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 代码编辑器 | **Monaco Editor**（VSCode 同款） | 与 V2/旧项目一致 |
| 代码高亮 | Monaco 内置 Python 语法 | 内置 |
| 图表 | chart.js | 已锁 |
| 状态管理 | React Query + Zustand | shared/store/ |
| LLM 生成 | Ollama (Phase 7) | ADR-007 |

#### 文件清单
```
domains/strategy/
├── components/
│   ├── StrategyList.tsx               # 策略列表
│   ├── StrategyCard.tsx               # 单个策略卡片
│   ├── StrategyCodeEditor.tsx         # Monaco Python DSL 编辑器
│   ├── StrategySignalPanel.tsx        # 信号展示
│   ├── StrategyParamForm.tsx          # 参数表单
│   ├── StrategyLLMGenerator.tsx       # LLM 策略生成（Phase 7）
│   └── StrategyBacktestButton.tsx     # 跳转回测
├── hooks/
│   ├── useStrategies.ts               # 策略列表
│   ├── useStrategyCode.ts             # 拉取/保存代码
│   ├── useSignals.ts                  # 拉取信号
│   ├── useStrategyParams.ts           # 参数 CRUD
│   └── useStrategyLLMGenerate.ts      # LLM 生成（Phase 7）
├── services/
│   └── strategyService.ts             # 业务编排
├── types/
│   ├── Strategy.ts                    # 策略定义
│   ├── Signal.ts                      # 交易信号
│   ├── ParameterSet.ts                # 参数集
│   └── StrategyPlugin.ts              # 策略插件
└── utils/
    ├── validateParams.ts              # 参数校验
    ├── highlightCode.ts               # 代码高亮辅助
    └── signalToChartData.ts           # 信号转图表数据
```

#### 核心组件契约

**StrategyCodeEditor.tsx**
```tsx
interface StrategyCodeEditorProps {
  strategyId: string;                 // 'ma_strategy' | 'macd_strategy' | ...
  value: string;                      // Python DSL 源码
  onChange: (code: string) => void;
  readOnly?: boolean;
  height?: number;                    // 默认 400
}
```

**StrategyLLMGenerator.tsx**（Phase 7）
```tsx
interface StrategyLLMGeneratorProps {
  naturalLanguage: string;            // "我想做一个 5 日均线上穿 20 日均线买入的策略"
  onGenerated: (code: string) => void;
}
// 通过 Ollama HTTP API 调用 DeepSeek Coder 6.7B
// 提示词模板：自然语言 + 现有 BaseStrategy 接口 + 输出格式
```

#### 与后端契约
- GET `/api/v1/strategies/list` — 策略列表
- GET `/api/v1/strategies/{id}/code` — 拉取代码
- POST `/api/v1/strategies/{id}/signals` — 触发信号计算
- POST `/api/v1/strategies/llm_generate` — LLM 生成（Phase 7）

#### 验收标准
- [ ] 策略列表正确显示 5+ 个内置策略
- [ ] Monaco 编辑器能加载 + 高亮 + 编辑 Python DSL
- [ ] 代码保存后刷新页面仍能加载
- [ ] 信号面板正确显示买入/卖出信号
- [ ] 参数表单与策略代码的参数 schema 联动
- [ ] LLM 策略生成（Phase 7）：自然语言 → Python 代码（成功率 > 60%）
- [ ] 策略代码语法错误能在编辑器中标注
- [ ] 单元测试覆盖率 > 70%

---

### 4.4 backtest 领域（回测）

#### 职责
- 回测任务创建
- 回测进度实时跟踪
- 回测结果展示（权益曲线、回撤、交易记录）
- 参数优化（网格/贝叶斯）
- 基准对比（沪深300 / 行业指数）
- 蒙特卡洛模拟
- 滑点/手续费模拟

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 图表 | lightweight-charts 5 + chart.js 4 | 已锁 |
| 优化 | 网格搜索（前端发起） + 后端 vectorbt | 后端 research/ |
| 蒙特卡洛 | 前端纯函数模拟（numpy 替代：simple-statistics） | 不引入新依赖 |
| WebSocket 进度 | useWebSocket('backtest_progress') | shared/hooks/ |
| 报告导出 | 后端 quantstats + 前端触发 | ADR + README |

#### 文件清单
```
domains/backtest/
├── components/
│   ├── BacktestForm.tsx               # 回测任务创建表单
│   ├── BacktestProgressBar.tsx        # 实时进度
│   ├── BacktestResultPanel.tsx        # 结果总览
│   ├── EquityCurveChart.tsx           # 权益曲线（lightweight-charts）
│   ├── DrawdownChart.tsx              # 回撤图
│   ├── TradeRecordTable.tsx           # 交易记录表
│   ├── BenchmarkComparePanel.tsx      # 基准对比
│   ├── OptimizationPanel.tsx          # 参数优化（网格/贝叶斯）
│   ├── OptimizationHeatmap.tsx        # 优化结果热力图
│   ├── MonteCarloSimulator.tsx        # 蒙特卡洛模拟
│   ├── SlippageConfig.tsx             # 滑点/手续费设置
│   └── BacktestExportButton.tsx       # 跳转到 report 领域导出
├── hooks/
│   ├── useBacktest.ts                 # 触发回测 + 拉取结果
│   ├── useBacktestProgress.ts         # WS 实时进度
│   ├── useOptimization.ts             # 参数优化
│   ├── useBenchmark.ts                # 基准对比
│   ├── useMonteCarlo.ts               # 蒙特卡洛模拟
│   └── useSlippageConfig.ts           # 滑点配置
├── services/
│   └── backtestService.ts             # 业务编排
├── types/
│   ├── Backtest.ts                    # 回测任务
│   ├── BacktestResult.ts              # 回测结果
│   ├── EquityCurve.ts                 # 权益曲线
│   ├── Trade.ts                       # 交易记录
│   ├── OptimizationResult.ts          # 优化结果
│   ├── Benchmark.ts                   # 基准数据
│   └── MonteCarloResult.ts            # 蒙特卡洛结果
└── utils/
    ├── calculateMetrics.ts            # 前端绩效指标（Sharpe/MaxDD/Calmar）
    ├── monteCarloSim.ts               # 蒙特卡洛模拟（重采样权益曲线）
    ├── compareWithBenchmark.ts        # 基准对比
    └── formatPnl.ts                   # 盈亏格式化
```

#### 核心组件契约

**BacktestForm.tsx**
```tsx
interface BacktestFormProps {
  defaultCode?: string;                // 'SH.601138'
  defaultStrategy?: string;           // 'ma_strategy'
  onSubmit: (request: BacktestRequest) => void;
}

interface BacktestRequest {
  code: string;
  strategy: string;
  startDate: string;                   // '2023-01-01'
  endDate: string;                     // '2024-12-31'
  initialCapital: number;              // 100000
  params: Record<string, number>;
  slippageBps: number;                 // 5 = 0.05%
  commissionBps: number;               // 3 = 0.03%
  benchmark?: string;                  // 'HS300' | 'CSI500' | null
}
```

**EquityCurveChart.tsx**
- X 轴：日期
- Y 轴：累计净值
- 多线：策略 vs 基准
- 鼠标 hover 显示当日 PnL / 持仓 / 信号

**OptimizationHeatmap.tsx**
- X/Y 轴：两个参数
- 颜色：目标指标值（夏普/收益）
- 鼠标 hover 显示具体组合

**MonteCarloSimulator.tsx**
- 输入：历史回测的权益曲线
- 输出：1000 次重采样的未来净值分布
- 图表：扇形图（5%/25%/50%/75%/95% 分位）

#### 与后端契约
- POST `/api/v1/backtests` — 创建回测
- GET `/api/v1/backtests/{id}` — 拉取状态
- GET `/api/v1/backtests/{id}/result` — 拉取结果
- WS `/ws` `{type: 'backtest_progress', data: {task_id, progress, status}}`
- POST `/api/v1/backtests/{id}/optimize` — 参数优化
- POST `/api/v1/backtests/{id}/monte_carlo` — 蒙特卡洛

#### 验收标准
- [ ] 回测表单能创建任务（带滑点/手续费/基准配置）
- [ ] 回测进度实时更新（WS）
- [ ] 权益曲线 + 回撤图 + 交易表 三件套正确渲染
- [ ] 基准对比能同时显示策略 vs 沪深300 vs 中证500
- [ ] 参数优化能跑网格搜索（最多 1000 组合）
- [ ] 优化热力图正确显示参数-指标关系
- [ ] 蒙特卡洛模拟能生成 1000 次未来路径
- [ ] 滑点/手续费对结果的影响可观察
- [ ] 回测结果可跳转到 report 领域导出
- [ ] 单元测试覆盖率 > 70%

---

### 4.5 portfolio 领域（模拟交易）

#### 职责
- 模拟下单（买入/卖出）
- 持仓管理（成本、市值、盈亏）
- 资金管理（可用/冻结）
- 交易记录
- 资金曲线

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 表格 | MUI DataGrid | 已锁 |
| 图表 | chart.js | 已锁 |
| WebSocket | wsService 推送成交回报 | shared/hooks/useWebSocket |
| 状态管理 | React Query（持仓/资金） + Zustand（本地草稿） | shared/ |

#### 文件清单
```
domains/portfolio/
├── components/
│   ├── OrderForm.tsx                  # 下单表单（限价/市价）
│   ├── OrderConfirmDialog.tsx         # 下单确认（防误操作）
│   ├── PositionsTable.tsx             # 持仓表
│   ├── CashPanel.tsx                  # 资金面板
│   ├── TradeHistoryTable.tsx          # 交易历史
│   ├── CashFlowChart.tsx              # 资金曲线
│   ├── PositionPnlChart.tsx           # 持仓盈亏
│   └── PortfolioSummaryCard.tsx       # 组合总览（总市值/总盈亏）
├── hooks/
│   ├── useOrders.ts                   # 订单 CRUD
│   ├── usePositions.ts                # 持仓
│   ├── useCash.ts                     # 资金
│   ├── useTrades.ts                   # 成交历史
│   └── useOrderConfirm.ts             # 下单确认
├── services/
│   └── portfolioService.ts            # 业务编排（下单 → 更新持仓 → 推 WS）
├── types/
│   ├── Order.ts                       # 订单
│   ├── Position.ts                    # 持仓
│   ├── Cash.ts                        # 资金
│   ├── Trade.ts                       # 成交
│   └── PortfolioSummary.ts            # 组合总览
└── utils/
    ├── calculatePnl.ts                # 浮动盈亏 / 实现盈亏
    ├── calculatePositionSize.ts       # 建议仓位（基于 risk 配置）
    └── matchOrder.ts                  # 模拟撮合（T+1 规则）
```

**风险相关已迁出到 `domains/risk/`**（§4.8）。

#### 核心组件契约

**OrderForm.tsx**
```tsx
interface OrderFormProps {
  defaultCode?: string;
  defaultSide?: 'BUY' | 'SELL';
  onSubmit: (order: OrderRequest) => void;
}

interface OrderRequest {
  code: string;
  side: 'BUY' | 'SELL';
  type: 'LIMIT' | 'MARKET';
  price?: number;                      // LIMIT 时必填
  quantity: number;
  reason?: string;                    // 'strategy_signal' | 'manual'
}
```

**PositionsTable.tsx**
| 列 | 字段 | 来源 |
|---|---|---|
| 代码 | code | Position |
| 名称 | name | Stock |
| 数量 | quantity | Position |
| 成本 | avg_cost | Position |
| 现价 | current_price | WS 推送 |
| 市值 | market_value | 计算 |
| 浮动盈亏 | unrealized_pnl | 计算 |
| 盈亏% | pnl_pct | 计算 |
| 持仓天数 | holding_days | 计算 |

#### 与后端契约
- POST `/api/v1/portfolio/orders` — 下单
- GET `/api/v1/portfolio/positions` — 持仓
- GET `/api/v1/portfolio/cash` — 资金
- GET `/api/v1/portfolio/trades` — 成交
- WS `/ws` `{type: 'order_filled' | 'position_changed', data: {...}}`

#### 验收标准
- [ ] 限价单 / 市价单能正确提交
- [ ] 下单前弹确认对话框（显示成本估算）
- [ ] 持仓表实时更新（WS 推送）
- [ ] 浮动盈亏计算正确（含税/费）
- [ ] T+1 规则正确执行（当日买入次日可卖）
- [ ] 资金曲线正确反映组合变化
- [ ] 单元测试覆盖率 > 70%
- [ ] 组件级 Storybook 故事（可选）

---

### 4.6 monitor 领域（实时监控，**前端新增**）

#### 职责
- 实时预警列表（价格/技术指标/异常）
- 预警规则编辑器
- 通知订阅（站内 / 邮件 / 系统通知）
- 预警历史查询
- 实时报价面板

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| WebSocket | wsService 多订阅 | shared/services/wsService |
| 通知 | Web Notification API（浏览器原生）+ Email | 浏览器 API |
| 表格 | MUI DataGrid | 已锁 |
| 图表 | lightweight-charts | 已锁 |

#### 文件清单
```
domains/monitor/
├── components/
│   ├── RealtimeAlertList.tsx          # 实时预警列表（WS 驱动）
│   ├── AlertRuleEditor.tsx            # 预警规则编辑器
│   ├── AlertRuleList.tsx              # 规则列表
│   ├── AlertHistoryTable.tsx          # 预警历史
│   ├── NotificationPanel.tsx          # 通知中心
│   ├── NotificationSettings.tsx       # 通知偏好（邮件/浏览器）
│   ├── RealtimeMonitorDashboard.tsx   # 实时监控大屏
│   └── AnomalyDetectorPanel.tsx       # 异常检测（嵌入 factor）
├── hooks/
│   ├── useAlerts.ts                   # 预警列表
│   ├── useAlertRules.ts               # 规则 CRUD
│   ├── useRealtimeMonitor.ts          # WS 多类型订阅
│   ├── useNotification.ts             # 通知偏好
│   ├── useBrowserNotification.ts      # 浏览器通知 API 包装
│   └── useEmailNotification.ts        # 邮件通知（后端 API）
├── services/
│   └── monitorService.ts              # 业务编排（订阅 + 去重 + 通知）
├── types/
│   ├── AlertRule.ts                   # 预警规则
│   ├── AlertEvent.ts                  # 预警事件
│   ├── Notification.ts                # 通知
│   ├── Anomaly.ts                     # 异常（来自 factor 领域）
│   └── RealtimeSnapshot.ts            # 实时快照
└── utils/
    ├── deduplicate.ts                 # 通知去重（冷却）
    ├── matchRule.ts                   # 规则匹配
    ├── formatAlert.ts                 # 预警消息格式化
    └── severityColor.ts               # 严重程度颜色
```

#### 核心组件契约

**AlertRuleEditor.tsx**
```tsx
interface AlertRuleEditorProps {
  ruleId?: string;                     // 编辑时传入
  onSave: (rule: AlertRuleInput) => void;
}

interface AlertRuleInput {
  name: string;
  code: string;                        // 单股 / '*' = 全部
  conditions: AlertCondition[];       // [{indicator, operator, value, ...}]
  logic: 'AND' | 'OR';
  cooldownSec: number;                 // 冷却时间
  channels: ('inapp' | 'email' | 'browser')[];
  enabled: boolean;
}

interface AlertCondition {
  indicator: 'price' | 'volume' | 'rsi' | 'macd' | 'ma' | ...;
  operator: '>' | '<' | '>=' | '<=' | 'cross_up' | 'cross_down';
  value: number;
  params?: Record<string, number>;
}
```

**RealtimeAlertList.tsx**
- WS 订阅 `'alert_triggered'` 事件
- 新预警从顶部插入 + 闪烁高亮
- 点击展开看详情（条件 / 触发值 / 建议动作）
- 标记已读 / 屏蔽 / 订阅

**NotificationPanel.tsx**
- 三类通知：
  - 站内通知（应用内 toast + 通知中心）
  - 浏览器通知（Notification API，需用户授权）
  - 邮件通知（后端 SMTP，本地配置）
- 通知偏好：每类可独立开关 + 静默时段设置

#### 与后端契约
- GET/POST/PUT/DELETE `/api/v1/alert/rules` — 规则 CRUD
- GET `/api/v1/alert/events?status=unread` — 事件
- POST `/api/v1/alert/events/{id}/ack` — 确认
- WS `/ws` 订阅 `alert_triggered` 事件
- POST `/api/v1/notification/settings` — 通知偏好
- POST `/api/v1/notification/email` — 发送邮件

#### 验收标准
- [ ] 预警规则能创建（含复合条件 + 冷却 + 渠道）
- [ ] 实时预警延迟 < 2s（WS 推送 + 浏览器显示）
- [ ] 浏览器通知需用户授权，未授权时降级为站内通知
- [ ] 通知去重正确（同一规则 5 分钟内不重复推送）
- [ ] 邮件通知能成功发送（需 .env 配置 SMTP）
- [ ] 预警历史可按时间/类型/股票筛选
- [ ] 通知偏好持久化到本地
- [ ] 单元测试覆盖率 > 70%

---

### 4.7 report 领域（报告生成，**前端新增**）

#### 职责
- PnL 报告（quantstats 生成 + 前端展示）
- 持仓分析报告
- 交易分析报告
- 报告导出（HTML / PDF）
- 报告对比（多回测结果对比）

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 报告生成 | **后端 quantstats 0.0.81**（后端跑）+ 前端展示 | requirements.txt 已锁 |
| HTML 模板 | 后端 jinja2 + 前端 iframe 嵌入 | 后端渲染 |
| PDF 导出 | 后端 weasyprint（可选） | 商业化路线图 P1 |
| 图表 | lightweight-charts（嵌入 HTML） | 已锁 |

#### 文件清单
```
domains/report/
├── components/
│   ├── ReportCenter.tsx               # 报告中心入口
│   ├── PnLReportViewer.tsx            # PnL 报告查看器（iframe）
│   ├── HoldingsReportViewer.tsx       # 持仓分析查看器
│   ├── TradesReportViewer.tsx         # 交易分析查看器
│   ├── ReportGeneratorPanel.tsx       # 报告生成表单
│   ├── ReportExportPanel.tsx          # 导出选项（HTML/PDF/截图）
│   ├── ReportCompareSelector.tsx      # 报告对比选择器
│   └── ReportCompareView.tsx          # 报告对比视图
├── hooks/
│   ├── usePnLReport.ts                # PnL 报告
│   ├── useHoldingsReport.ts           # 持仓分析
│   ├── useTradesReport.ts             # 交易分析
│   ├── useReportExport.ts             # 导出（触发后端 + 浏览器下载）
│   └── useReportCompare.ts            # 报告对比
├── services/
│   └── reportService.ts               # 业务编排（生成 + 展示 + 下载）
├── types/
│   ├── PnLReport.ts                   # PnL 报告
│   ├── HoldingsReport.ts              # 持仓分析
│   ├── TradesReport.ts                # 交易分析
│   ├── ReportMeta.ts                  # 报告元数据
│   └── ExportFormat.ts                # 导出格式枚举
└── utils/
    ├── prepareReportData.ts           # 数据准备
    ├── downloadFile.ts                # 浏览器下载辅助
    ├── iframeHeight.ts                # iframe 自适应高度
    └── formatReportSummary.ts         # 报告摘要格式化
```

#### 核心组件契约

**ReportGeneratorPanel.tsx**
```tsx
interface ReportGeneratorPanelProps {
  backtestId?: string;                 // 基于回测生成
  portfolioId?: string;                // 基于组合生成
  onGenerated: (reportId: string) => void;
}
```

**PnLReportViewer.tsx**
- 后端 quantstats 生成 HTML 报告（含 30+ 张图）
- 前端用 iframe 嵌入（`srcDoc` 或 URL）
- iframe 高度自适应
- 提供"在新窗口打开" + "下载 HTML" 按钮

**ReportExportPanel.tsx**
- 导出选项：
  - HTML（直接下载 iframe 内容）
  - PDF（触发后端 weasyprint，可选）
  - 截图（前端 html2canvas，可选）
- 文件名：`lianghua-report-{backtestId}-{date}.html`

#### 与后端契约
- POST `/api/v1/reports/pnl` — 生成 PnL 报告（async）
- GET `/api/v1/reports/{id}` — 报告元数据
- GET `/api/v1/reports/{id}/html` — HTML 内容
- GET `/api/v1/reports/{id}/pdf` — PDF 下载（可选）
- POST `/api/v1/reports/compare` — 多报告对比

#### 验收标准
- [ ] PnL 报告能正确生成（quantstats 30+ 图全部渲染）
- [ ] 持仓分析报告能正确展示
- [ ] 交易分析报告能正确展示
- [ ] 报告 HTML 可下载 + 在新窗口打开
- [ ] 多回测结果能并排对比
- [ ] 报告生成进度可观察（长任务）
- [ ] iframe 高度自适应（避免滚动条问题）
- [ ] 单元测试覆盖率 > 70%

---

### 4.8 risk 领域（风控，**独立** ↔ backend/domains/risk）

> **v1 → v1.0 修订**：旧版 risk 嵌入 strategy + portfolio，v1.0 改为独立领域，与后端 v2 镜像。

#### 职责
- 仓位控制（单股/行业/总仓位 三层）
- 集中度（Herfindahl 指数 / 最大占比）
- 止损止盈（固定百分比 / 移动止损 / 波动率止损）
- 回撤（最大回撤 / 回撤区间）
- 夏普 / 索提诺 / Calmar 比率
- 实时风险监控（VaR / β / σ）
- 风控参数配置（全局 + 单策略）

#### 技术栈
| 用途 | 选型 | 来源 |
|---|---|---|
| 图表 | chart.js（回撤曲线 / 风险热力图） | 已锁 |
| 表格 | MUI DataGrid（风险指标矩阵） | 已锁 |
| 实时数据 | wsService 推送实时 VaR | shared/hooks/useWebSocket |
| 状态管理 | React Query（风控指标） + Zustand（风控配置） | shared/ |

#### 文件清单
```
domains/risk/
├── components/
│   ├── RiskDashboard.tsx              # 风控仪表板（核心入口）
│   ├── RiskMetricsMatrix.tsx          # 风险指标矩阵（夏普/索提诺/Calmar）
│   ├── DrawdownChart.tsx              # 回撤曲线
│   ├── DrawdownPeriodsTable.tsx       # 回撤区间表
│   ├── PositionConcentrationHeatmap.tsx # 仓位集中度热力图
│   ├── StopLossConfig.tsx             # 止损配置
│   ├── TakeProfitConfig.tsx           # 止盈配置
│   ├── PositionSizerConfig.tsx        # 仓位大小规则（Kelly / 固定比例）
│   ├── VaRMonitor.tsx                 # 实时 VaR 监控
│   └── RiskAlertPanel.tsx             # 风控预警列表
├── hooks/
│   ├── useRiskProfile.ts              # 风控配置
│   ├── useDrawdown.ts                 # 回撤计算
│   ├── useSharpe.ts                   # 夏普比率
│   ├── useVaR.ts                      # VaR
│   ├── useConcentration.ts            # 集中度
│   ├── useStopLoss.ts                 # 止损校验
│   └── useTakeProfit.ts               # 止盈校验
├── services/
│   └── riskService.ts                 # 业务编排（计算 → 校验 → 通知）
├── types/
│   ├── RiskProfile.ts                 # 风控配置（止损阈值/止盈阈值/仓位上限）
│   ├── StopLoss.ts                    # 止损规则
│   ├── TakeProfit.ts                  # 止盈规则
│   ├── PositionSizer.ts               # 仓位规则
│   ├── Drawdown.ts                    # 回撤区间
│   └── RiskMetrics.ts                 # 风险指标（夏普/索提诺/Calmar/VaR）
└── utils/
    ├── calculateSharpe.ts             # 夏普比率（年化）
    ├── calculateSortino.ts            # 索提诺比率
    ├── calculateCalmar.ts             # Calmar 比率
    ├── calculateMaxDrawdown.ts        # 最大回撤
    ├── calculateDrawdownPeriods.ts    # 回撤区间列表
    ├── calculateVaR.ts                # VaR（参数法/历史法）
    ├── calculateCVaR.ts               # CVaR（条件 VaR）
    ├── calculateConcentration.ts      # Herfindahl 指数
    ├── checkStopLoss.ts               # 止损触发校验
    ├── checkTakeProfit.ts             # 止盈触发校验
    └── calculatePositionSize.ts       # Kelly 公式 / 固定比例
```

#### 核心组件契约

**RiskDashboard.tsx**
```tsx
interface RiskDashboardProps {
  portfolioId?: string;          // 留空 = 当前组合
  period: '1M' | '3M' | '6M' | '1Y' | 'ALL';
  showAlert?: boolean;           // 显示风控预警
}
```

**StopLossConfig.tsx**
```tsx
interface StopLossConfigProps {
  strategyId?: string;          // 留空 = 全局
  defaultType: 'FIXED' | 'TRAILING' | 'VOLATILITY';
  onSave: (config: StopLossRule) => void;
}

interface StopLossRule {
  type: 'FIXED' | 'TRAILING' | 'VOLATILITY';
  threshold: number;             // 固定 % / 移动 % / 波动率倍数
  enabled: boolean;
}
```

**RiskMetrics.tsx**
```typescript
interface RiskMetrics {
  sharpe_ratio: number;          // 年化夏普
  sortino_ratio: number;
  calmar_ratio: number;
  max_drawdown: number;          // 负数，如 -0.25
  max_drawdown_period_days: number;
  var_95: number;                // 95% VaR（1 日）
  cvar_95: number;               // 95% CVaR
  beta: number;                  // 相对基准
  volatility: number;            // 年化波动率
}
```

#### 与后端契约
- GET `/api/v1/risks/profile` — 风控配置
- PUT `/api/v1/risks/profile` — 更新配置
- GET `/api/v1/risks/metrics?portfolio_id=...&period=...` — 风险指标
- GET `/api/v1/risks/drawdown?portfolio_id=...&period=...` — 回撤数据
- GET `/api/v1/risks/concentration?portfolio_id=...` — 集中度
- POST `/api/v1/risks/check_order` — 下单前风控校验（portfolio 调）
- WS `/ws` `{type: 'risk_alert' | 'var_breach', data: {...}}`

#### 跨领域使用模式

**strategy 调 risk**（信号 → 风控校验 → 下单）
```tsx
// domains/strategy/hooks/useStrategySignal.ts
import { useRiskCheck } from '@domains/risk/hooks/useRiskCheck';

export function useStrategySignal(strategyId: string) {
  const riskCheck = useRiskCheck();
  return useMutation({
    mutationFn: async (signal: StrategySignal) => {
      const riskResult = await riskCheck.checkSignal(signal);
      if (!riskResult.passed) {
        throw new RiskRejectError(riskResult.reason);
      }
      return submitOrder(signal);
    },
  });
}
```

**portfolio 调 risk**（下单前 → 风控 → 撮合）
```tsx
// domains/portfolio/hooks/useOrders.ts
import { useRiskCheck } from '@domains/risk/hooks/useRiskCheck';

export function useOrders() {
  const riskCheck = useRiskCheck();
  return useMutation({
    mutationFn: async (order: OrderRequest) => {
      const riskResult = await riskCheck.checkOrder(order);
      if (!riskResult.passed) {
        throw new RiskRejectError(riskResult.reason);
      }
      return submitOrder(order);
    },
  });
}
```

**backtest 调 risk**（回测 → 风险评估 → 报告）
```tsx
// domains/backtest/hooks/useBacktestResult.ts
import { useRiskMetrics } from '@domains/risk/hooks/useRiskMetrics';

export function useBacktestResult(backtestId: string) {
  const equityCurve = useBacktestEquityCurve(backtestId);
  const riskMetrics = useRiskMetrics(equityCurve.data);
  return { equityCurve, riskMetrics };
}
```

**反模式**（禁止）:
- ❌ `domains/strategy/.../utils/` 内写 `calculateSharpe.ts`（应在 risk 领域）
- ❌ `domains/portfolio/components/RiskMetricsPanel.tsx`（应在 risk 领域，portfolio 调 `useRiskMetrics()` 拿数据）
- ❌ risk 领域 import 任何其他领域（risk 是被调用方，不是调用方）

#### 验收标准
- [ ] 风控仪表板能展示 8+ 风险指标
- [ ] 回撤曲线准确（与 backtest 计算结果一致）
- [ ] 止损止盈可配置（固定/移动/波动率三种）
- [ ] 集中度热力图正确（Herfindahl 指数）
- [ ] 下单前风控校验拦截率 100%（所有超阈值订单被拦）
- [ ] 风控预警实时推送（WS 延迟 < 2s）
- [ ] 单元测试覆盖率 > 80%（数学计算库必测）
- [ ] 集成测试：strategy → risk → portfolio 链路

---

## 5. shared/ 共享内核完整清单

> 已有 27 个文件（`frontend/README.md` 详列），本节补充"未来扩展"。

### 5.1 已有（27 个）
- services: apiClient, wsService
- store: uiStore, useAppStore, useNotificationStore
- hooks: useApi, useWebSocket, useDebounce, useLocalStorage
- types: api, errorCodes, common
- utils: format, formatters, index
- theme: palette, typography, theme
- config: constants
- infrastructure/api: customInstance
- infrastructure/cache: queryClient
- test: setup

### 5.2 必补（与本文件 8 领域配合）
- `shared/components/` 通用组件库
  - `DataTable.tsx`（MUI DataGrid 包装，分页/排序/筛选/导出）
  - `Chart.tsx`（chart.js 通用包装）
  - `LoadingSpinner.tsx` / `ErrorBoundary.tsx` / `EmptyState.tsx`
  - `Modal.tsx` / `ConfirmDialog.tsx` / `Toast.tsx`
  - `DateRangePicker.tsx`（回测/查询用）
  - `StockSearchInput.tsx`（全局股票搜索）
  - `Tag.tsx` / `StatusBadge.tsx`
- `shared/hooks/` 补充
  - `usePagination.ts`（分页状态管理）
  - `useTableSort.ts`（表格排序）
  - `useFilter.ts`（筛选条件）
  - `useExport.ts`（CSV / Excel 导出）

### 5.3 未来扩展（Phase 7+）
- `shared/llm/` — LLM 客户端抽象
  - `OllamaClient.ts` — Ollama HTTP API
  - `LLMMessage.ts` — 消息格式
  - `LLMError.ts` — 错误处理
- `infrastructure/monitoring/` — OpenTelemetry
  - `telemetry.ts` — 性能埋点
  - `tracer.ts` — 链路追踪

---

## 6. 验收标准（项目级总览）

### 6.1 每个领域必须满足

| 领域 | 验收维度 | 标准 |
|---|---|---|
| 全部 8 个 | TypeScript 严格模式 | `pnpm run typecheck` 0 error |
| 全部 8 个 | Biome Lint + Format | `pnpm run check` 0 error |
| 全部 8 个 | 单元测试覆盖率 | > 70% |
| 全部 8 个 | 组件级 Storybook（可选） | 主要组件有 story |
| 全部 8 个 | 与后端契约验证 | OpenAPI 端到端调用 OK |
| 全部 8 个 | WS 实时性 | 延迟 < 2s |
| 全部 8 个 | 加载状态 | Loading / Empty / Error 三态完整 |
| 全部 8 个 | 响应式 | 桌面 1440+ / 平板 1024 适配 |

### 6.2 跨领域验收

| 项 | 标准 |
|---|---|
| 路由 | 8 个领域全部有对应路由（react-router-dom） |
| 主题 | 深色 / 浅色 切换正常（MUI Theme） |
| 通知 | 站内 / 浏览器 / 邮件 三类通知正常 |
| 错误边界 | 全局 + 路由 + 组件级 ErrorBoundary 三层 |
| 性能 | 首屏 < 3s（Vite manualChunks 拆分） |
| 无障碍 | 键盘导航 + ARIA 标签 |
| i18n | 中文为主，关键术语英文标注 |

### 6.3 与后端集成验收

| 项 | 标准 |
|---|---|
| orval 生成 | `pnpm run orval` 0 error，生成的 hook 类型正确 |
| HTTP 响应 | 统一格式 `{code, data, message}` 自动解包 |
| WS 订阅 | 多类型订阅正常，断线重连正常 |
| 错误码 | 前端 errorCodes 与后端 ApiErrorCode 完全一致 |
| 性能 | API 响应 < 500ms（P95） |
| 兼容 | 后端 `/api/v1/*` 与旧 `/api/*` 同时可用（重定向） |

### 6.4 CI 验收（已有 + 待加）

| 已有 | 待加（Phase 1 启动时） |
|---|---|
| ✅ Python 3.13 硬门禁 | ⏳ pnpm typecheck |
| ✅ requirements.txt 完整性 | ⏳ pnpm check (biome) |
| ✅ frontend_probe 栈版本校验 | ⏳ pnpm test (vitest) |
| ✅ frontend_probe 优雅降级 | ⏳ scope_check.py（防回退） |
| | ⏳ orval_diff_check（生成的 hook 与后端 OpenAPI 一致） |

---

## 7. 与后端 DDD 文档的镜像对齐

> **v1.0 修订**：对齐目标改为后端 **v2** 文档，后端 7 上下文（market_data/factor/strategy/backtest/portfolio/alert + risk 独立），前端 8 领域全部 1:1 对齐。

| 前端领域 | 后端 v2 领域 | 对齐状态 |
|---|---|---|
| `domains/market-data/` | `domains/market_data/` | ✅ 1:1 对齐 |
| `domains/factor/` | `domains/factor/` | ✅ 1:1 对齐 |
| `domains/strategy/` | `domains/strategy/` | ✅ 1:1 对齐 |
| `domains/backtest/` | `domains/backtest/` | ✅ 1:1 对齐 |
| `domains/portfolio/` 🆕 | `domains/portfolio/` 🆕 | ✅ 1:1 对齐（v2 后端新增） |
| `domains/monitor/` | `domains/alert/` | ✅ 1:1 对齐（UX 命名差异） |
| `domains/report/` | `domains/backtest/report.py` | ✅ 1:1 对齐（前端 UX 拆分） |
| `domains/risk/` 🆕 | `domains/risk/` 🆕 | ✅ 1:1 对齐（v2 后端独立） |
| `shared/` | `shared/` | ✅ 完全对齐 |
| `infrastructure/` | `infrastructure/` | ✅ 完全对齐 |
| `app/` | `presentation/` | ✅ 完全对齐 |

**8 个前端领域 ↔ 7 个后端 contexts + 1 个后端 application service（report）**：
- 4 个业务领域完全对应（market-data / factor / strategy / backtest）
- 1 个新增业务领域（portfolio）—— 后端 v2 同步新增
- 1 个独立 risk 领域 —— 后端 v2 同步独立
- 2 个 UX 拆分领域（monitor / report）—— 后端按业务内聚存在，前端按用户视角命名

**v1.0 修订后，前后端领域边界 1:1 镜像**（除命名差异外），消除 v1 初稿"5 个不对齐"的偏差。

---

## 8. 实施原则

### 8.1 单一方向依赖

```
app/        →  domains/, shared/, infrastructure/
domains/    →  shared/, infrastructure/  (不能 import app/)
shared/     →  infrastructure/         (不能 import domains/)
infrastructure/ → (最底层，不依赖其他)
```

### 8.2 没有"跨领域服务"

- **禁止** `domains/foo/services/fooApi.ts` 直接 import `domains/bar/services/barApi.ts`
- 跨领域调用通过 `applications/` 层（**前端可不实现**，因为前端本来就松耦合）
- 如需组合：后端 BFF 路由聚合，前端调用 BFF

### 8.3 类型优先

- 业务类型（KLine, Factor, Strategy 等）放 `domains/{x}/types/`
- 通用类型（ApiResponse, Toast, Market）放 `shared/types/`
- **不**在 `infrastructure/api/generated/` 手改（orval 产物）

### 8.4 状态分层

| 状态类型 | 位置 | 工具 |
|---|---|---|
| 服务端状态（API 数据） | `domains/{x}/hooks/` | React Query |
| 客户端状态（UI 偏好） | `shared/store/uiStore` | Zustand |
| 全局应用状态（WS/loading/progress） | `shared/store/useAppStore` | Zustand |
| 通知（toast） | `shared/store/useNotificationStore` | Zustand |
| 业务状态（多领域共享） | `domains/{x}/store/`（按需） | Zustand |

### 8.5 测试策略

- **单元测试**（vitest）：utils / hooks / store / 简单组件
- **集成测试**（vitest + Testing Library）：复杂组件 + 多组件交互
- **E2E 测试**（Playwright，可选 Phase 6+）：关键用户流程
- **覆盖率门槛**：每个领域 > 70%

---

## 9. 总结

### 9.1 与 V3 §9.2 的差异

| 项 | V3 §9.2 | 本文件 v1.0 |
|---|---|---|
| 领域数 | 4 个 | **8 个**（+market-data / +portfolio / +monitor / +report / +risk） |
| 风险 | 未明确 | **独立领域**（与后端 v2 镜像） |
| 路由 | Next.js `(main)` 路由组 | **react-router-dom** 显式路由 |
| BFF | 强 Next.js `app/api/` | **可选**，按需 Phase 6+ |
| 业务 | 仅 backtest/factor/strategy/portfolio | **覆盖路线图全部必做功能**（数据/因子/策略/回测/风险/模拟交易/监控/报告） |

### 9.2 与后端 DDD v2 文档的关系

- **后端 v2 按业务内聚**（7 个 contexts：market_data / factor / strategy / backtest / portfolio / alert + risk 独立）
- **前端按 UX 内聚**（8 个领域，与后端 1:1 镜像）
- **4 个业务领域完全 1:1**（market-data / factor / strategy / backtest）
- **1 个新增业务领域 1:1**（portfolio ↔ portfolio，v2 后端同步新增）
- **1 个独立风控领域 1:1**（risk ↔ risk，v2 后端同步独立）
- **2 个 UX 命名差异**（monitor ↔ alert / report ↔ backtest/report.py，命名按用户视角）

**v1.0 关键修订**：与后端 v2 文档同步，**消除 v1 初稿"前端嵌入 risk"的旧决策**——后端 risk 独立后，前端 risk 必须独立，否则会出现"前端调不到后端 risk API"的不一致问题。

### 9.3 项目真实工作流（用户视角）

```
1. 打开应用 → 看到市场首页（market-data 实时报价 + 自选股）
2. 研究一只股票 → 看 K 线（market-data） + 算因子（factor）
3. 写策略 → 在 Monaco 编辑器写 Python DSL（strategy）
4. 跑回测 → 看权益曲线 / 基准对比 / 优化参数（backtest）
5. 模拟交易 → 用策略信号下单，看持仓（portfolio）
6. 设预警 → 配置技术指标触发条件（monitor）
7. 生成报告 → 导出 HTML 给团队 review（report）
```

每一步都对应 1 个领域，**领域之间通过 shared 共享机制流转数据**，不互相调用。

---

**文档版本**: v1.0
**生成日期**: 2026-06-16
**v1.0 修订日期**: 2026-06-16
**作者**: Software Architect Agent
**配套**:
- [V3_ARCHITECTURE_REDESIGN.md](./V3_ARCHITECTURE_REDESIGN.md)（保留）
- [V3_ARCHITECTURE_AMENDMENT.md](./V3_ARCHITECTURE_AMENDMENT.md)（目标裁决）
- [后端DDD重构迁移计划-v2.md](./后端DDD重构迁移计划-v2.md) ⏵ **v2 一次定稿**
- [商业化量化平台现状与路线图-v1.md](./商业化量化平台现状与路线图-v1.md)
- `frontend/README.md` + `frontend/src/`（已落地的基础设施）

---

## 附录 A: v1.0 修订记录

| 章节 | v1 初稿 | v1.0 修订 | 原因 |
|---|---|---|---|
| 头部"基于" | 后端 v1（5 上下文） | **后端 v2（7 上下文）** | 后端 v2 一次定稿，前端镜像 |
| §1.1 表格 | risk = "前端嵌入" | **risk = 独立领域 1:1** | 后端 v2 risk 独立后，前端必须独立 |
| §1.1 表格 | portfolio = "前端新增" | **portfolio = 1:1**（v2 新增） | 后端 v2 portfolio 独立，前端 1:1 |
| §1.3 4+4 分类 | risk 嵌入 strategy+portfolio | **risk 独立为 8 个领域之一** | 与后端 v2 镜像 |
| §1.3 注 | "前端不复制后端领域边界" | **"前端 risk 必须独立，否则调不到后端 risk API"** | 反向影响：后端决策驱动前端结构 |
| §4.5 portfolio | 包含 `RiskMetricsPanel.tsx` / `usePortfolioRisk.ts` / `aggregateRisk.ts` | **删除（移到 §4.8 risk）** | 单一职责 |
| §4.5 portfolio 验收 | "风险指标在阈值变化时高亮提示" | **删除**（risk 领域负责） | 跨领域验证标准不能放 portfolio |
| §4.8 risk | "嵌入 strategy + portfolio，不独立"（6 行） | **重写为独立领域章节**（11 项文件清单 + 核心组件契约 + 跨领域使用模式 + 验收标准） | 整章重写 |
| §4.8 risk 工具 | 放 `shared/utils/risk/` | **放 `domains/risk/utils/`** | 风险算法属于 risk 领域，非共享 |
| §7 镜像表 | 4 个"⚠️ 前端拆分" | **8 个全"✅ 1:1 对齐"** | 消除偏差 |
| §9.2 总结 | "1 个领域前端嵌入 risk" | **"1 个独立风控领域 1:1"** | 决策变更 |
