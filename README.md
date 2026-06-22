# lianghua 量化分析系统

> **本地化部署的个人量化研究平台** — DDD + FastAPI + 量子态 UI
>
> **架构版本**：v2.7 DDD（后端）+ v3.0 Quant Terminal Pro（前端视觉）
> **技术栈核心**：Python 3.13 / FastAPI 0.100+ / Pydantic v2 / SQLite + DuckDB
> **设计哲学**：单租户 / 无 RBAC / 模块化单体 / 无向后兼容代码

***

# 开发模式：FastAPI + Vite 热更新（需 frontend/node\_modules），重启（--reload）

```python
python start.py --dev
```

```python
python start.py --dev --reload
```

| 维度   | 决策                                      |
| ---- | --------------------------------------- |
| 部署形态 | **本地化单机部署**，单进程，单用户                     |
| 业务范围 | **8 大功能**（K线/因子/策略/回测/组合/告警/风险/报告）      |
| 不做   | 微服务 / 集群 / 套利 / 移动端 / RBAC / 多租户        |
| 数据源  | 富途 OpenAPI（futu-api） + 本地 SQLite/DuckDB |
| 报告   | quantstats PnL 归因 + 风险指标                |

***

## 2. 核心特性

- **8 领域端到端**：market\_data / factor / strategy / backtest / portfolio / alert / risk / report
- **策略可插拔**：继承 `BaseStrategy` → 自动发现注册（`domains/strategy/registry.py`）
- **多周期 K 线**：1分/3分/5分/15分/30分/1时/日K/周K 联合分析 + 多周期复权
- **因子系统**：29+ 技术因子 / 因子库 / 评价（IC/胜率/收益）/ 组合
- **撮合引擎**：限价/市价/A 股 T+1 模拟交易，订单/持仓/资金三账本
- **异常检测**：成交量/价格/资金流多维异常 + 行业联动
- **风险管理**：止损/止盈/集中度/回撤/Sharpe 独立 context（v2 独立于 strategy）
- **Web 实时**：WebSocket 推送 K 线、订单状态、预警事件
- **量化报告**：quantstats PnL/风险归因 + HTML 报告导出
- **量子态 UI**（V3）：Tailwind 3.4 + shadcn/ui + Web Worker 粒子背景 + 玻璃态 + 量子渐变

***

## 3. 快速启动

### 3.1 前置条件

| 组件       | 版本                     | 说明                     |
| -------- | ---------------------- | ---------------------- |
| Python   | **3.13+**（已测试 3.13.12） | 见 `requirements.txt` 锁 |
| Node.js  | 18+                    | 仅 `--dev` 模式需要         |
| pnpm     | 9+                     | `package.json` 锁版本     |
| 富途 OpenD | 任意                     | 行情数据源（需登录运行）           |
| TA-Lib   | 0.6.8+                 | C 库；Windows 用预编译 wheel |

### 3.2 一键启动

```bash
# 生产模式：FastAPI 服务静态 React 资源
python start.py

# 开发模式：FastAPI + Vite 热更新（自动检查环境+安装依赖）
python start.py --dev

# Windows PowerShell（推荐）：自动优先使用项目 .venv
.\start.ps1 -dev

# 自定义端口
python start.py --port 8080
.\start.ps1 -dev -port 8080

# 强制重装依赖（依赖变更后使用）
python start.py --setup
.\start.ps1 -setup

# Windows 双击启动
start.bat
```

**智能特性**:

- ✅ 自动检查 Python 版本（必须 >= 3.13，不满足时自动下载安装）
- ✅ 自动创建并优先使用虚拟环境（`.venv`），避免污染系统 Python
- ✅ 自动安装 Python 依赖（优先使用国内镜像源，requirements.txt 变更后自动重装）
- ✅ 自动检查并安装前端依赖（优先 `pnpm`，无 pnpm 时自动降级到 `npm --legacy-peer-deps --no-audit --no-fund`）
- ✅ 后续启动（1+n）优先使用已存在的 `.venv`，通过 checksum 跳过已完成的步骤，秒级就绪
- ✅ 生产模式自动检测静态构建产物，缺失时给出清晰提示
- ✅ 环境检查失败时给出清晰的排查步骤

`start.py` / `start.ps1` 自动完成：检测 Python → 创建/切换 `.venv` → 安装 `requirements.txt` → 安装前端依赖（`--dev`）→ 启动 FastAPI + Vite

### 3.3 访问入口

| URL                                        | 用途                                   |
| ------------------------------------------ | ------------------------------------ |
| <http://127.0.0.1:5023/>                   | 主入口（生产模式：React UI；开发模式：跳转 Vite 3000） |
| <http://127.0.0.1:5023/react/>             | 生产模式 React UI 路径                     |
| <http://127.0.0.1:5023/docs>               | Swagger UI（API 调试）                   |
| <http://127.0.0.1:5023/openapi.json>       | OpenAPI 3.0 规范（orval 输入）             |
| <http://127.0.0.1:5023/api/v1/meta/health> | 健康检查                                 |
| <http://127.0.0.1:5023/ws>                 | WebSocket 推送                         |

### 3.4 进程输出

```
============================================================
  FastAPI backend : http://127.0.0.1:5023
  Static React    : http://127.0.0.1:5023/react/
============================================================

  [READY] FastAPI 已绑定 http://127.0.0.1:5023，按 Ctrl+C 停止
  [HINT]  健康检查: curl http://127.0.0.1:5023/api/v1/meta/health
  [HINT]  Swagger UI: http://127.0.0.1:5023/docs
  [HINT]  OpenAPI 规范: http://127.0.0.1:5023/openapi.json
```

> 终端光标停住 = 服务正常运行（uvicorn 永久监听循环）。`Ctrl+C` 停止。

***

## 4. 架构总览（v2 DDD + V3 视觉栈）

### 4.1 后端 DDD 分层（4 层架构）

```
┌─────────────────────────────────────────────────────────┐
│                presentation 表现层                       │
│  FastAPI 路由 (/api/v1/*) + WebSocket + DI 工厂(deps)   │
├─────────────────────────────────────────────────────────┤
│                applications 应用层                       │
│  8 个应用服务编排跨领域业务（满足 ADR-005 三准则之一即用）│
├─────────────────────────────────────────────────────────┤
│                domains 领域层（7 contexts）              │
│  market_data / factor / strategy / backtest /            │
│  portfolio / alert / risk                                │
├─────────────────────────────────────────────────────────┤
│   infrastructure 基础设施层 + shared 共享层              │
│  SQLite/DuckDB 仓储实现 / futu-api / LLM / 事件总线        │
└─────────────────────────────────────────────────────────┘
```

### 4.2 7 个后端领域上下文（v2 ADR-004）

| 领域                     | 职责                       | 聚合根                        |
| ---------------------- | ------------------------ | -------------------------- |
| `domains/market_data/` | K线 / 实时行情 / 复权 / 多周期     | KLine, Stock               |
| `domains/factor/`      | 因子库 / 计算 / 评价 / 组合       | Factor, FactorEvaluation   |
| `domains/strategy/`    | 策略编辑 / 信号生成              | Strategy, Signal           |
| `domains/backtest/`    | 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点 | Backtest, EquityCurve      |
| `domains/portfolio/`   | 模拟下单 / 撮合 / 订单 / 持仓 / 资金 | Order, Position, Cash      |
| `domains/alert/`       | 规则匹配 / 通知 / 异常           | AlertRule, AlertEvent      |
| `domains/risk/`        | 止损 / 止盈 / 集中度 / 回撤 / 夏普  | RiskProfile, PositionSizer |

> **v2 vs v1 关键差异**：risk 从 strategy 拆出独立为第 7 领域；portfolio 从 strategy 拆出独立为第 5 领域。

### 4.3 8 个前端领域（与后端 1:1 镜像 + monitor）

`frontend/src/domains/{market-data,factor,strategy,backtest,portfolio,monitor,report,risk}/`

> `monitor` 是前端独有的"实时监控"领域，跨后端 portfolio + alert + market\_data 三个 contexts 编排数据。

### 4.4 关键架构决策（ADR）

| ADR     | 决策                                  | 理由                                     |
| ------- | ----------------------------------- | -------------------------------------- |
| ADR-001 | **模块化单体**（不微服务）                     | 本地化部署 = 单一进程；保留 DDD 边界，未来拆微服务成本低       |
| ADR-002 | **REST + WebSocket**（不 GraphQL）     | 量化场景 API 简单；orval 锁 REST → React Query |
| ADR-003 | **API 路径** **`/api/v1/*`**          | 新项目无历史包袱，URL 一次定稿                      |
| ADR-004 | **6 业务 + 1 risk = 7 contexts**      | risk/portfolio 独立，单一职责清晰               |
| ADR-005 | **跨领域必须用 application service 编排**   | 满足三准则之一（跨领域/事务/复杂流程）即用                 |
| ADR-006 | **DI 用 FastAPI Depends + Protocol** | 不用 `set_xxx_deps` setter，测试可 fake 注入   |
| ADR-007 | **进程内事件总线**（不 Redis/Kafka）          | 单进程下 dict-based 同步 dispatch 够用         |
| ADR-008 | **SQLite + DuckDB 双库**              | SQLite 事务 / DuckDB OLAP，本地零运维          |

***

## 5. 技术栈

### 5.1 后端（Python 3.13）

| 类别     | 组件                                            | 用途                                                                        |
| ------ | --------------------------------------------- | ------------------------------------------------------------------------- |
| Web 框架 | **FastAPI** 0.100+                            | HTTP + WebSocket（替代 Flask）                                                |
| 数据验证   | **Pydantic** v2                               | Schema + OpenAPI 自动生成（用 `@field_validator` / `model_dump` / `ConfigDict`） |
| 异步运行时  | **Uvicorn**                                   | ASGI 服务器                                                                  |
| 数据库    | **SQLite** + **DuckDB**                       | OLTP 事务库 + OLAP 分析库（`shared/infrastructure/database.py`）                  |
| 向量化回测  | **vectorbt** 1.0+                             | 研究阶段参数扫描                                                                  |
| 报告     | **quantstats** 0.0.62+                        | PnL / 风险归因                                                                |
| 技术指标   | **TA-Lib** + **pandas-ta**                    | 双引擎（TA-Lib 主力，pandas-ta 补齐）                                               |
| 行情     | **futu-api**                                  | 富途 OpenD（Windows-only）                                                    |
| 重试     | **tenacity**                                  | 券商 API / 网络重试                                                             |
| 缓存     | **diskcache**                                 | K线 / 因子计算本地加速                                                             |
| 日志     | **loguru**                                    | 结构化日志                                                                     |
| 配置     | **python-dotenv**                             | `.env` 加载                                                                 |
| 调度     | **APScheduler**                               | 定时任务                                                                      |
| 测试     | **pytest** + **pytest-asyncio** + **vulture** | 单元 / 集成 + 死代码检测                                                           |

### 5.2 前端（Node.js 18+ / pnpm 9+）

| 类别          | 组件                                                          | 用途                                  |
| ----------- | ----------------------------------------------------------- | ----------------------------------- |
| 框架          | **React** 18.3 + **TypeScript** 5.5                         | UI + 类型安全                           |
| 构建          | **Vite** 5.4                                                | 开发 / 构建 / HMR                       |
| 组件库（V2 兼容）  | **MUI** 5.16 + Emotion                                      | 旧页面（KLineView 等）                    |
| 组件库（V3 主推）  | **shadcn/ui** + **Radix UI** + **class-variance-authority** | 新页面统一 V3                            |
| 样式（V3）      | **Tailwind CSS** 3.4 + **PostCSS** + **Autoprefixer**       | 量子主题 token                          |
| 动效（V3）      | **framer-motion** 11 + **tailwindcss-animate**              | 量子态微交互                              |
| 图表          | **lightweight-charts** 5.0（K线）+ **chart.js** 4（指标）          | K线 + 数据可视化                          |
| 编辑器         | **Monaco Editor** + **@monaco-editor/react**                | 策略代码编辑                              |
| 状态（服务端）     | **TanStack Query** 5.59                                     | 自动缓存 + 失效策略                         |
| 状态（客户端）     | **Zustand** 5.0                                             | UI 状态 + 自选股持久化                      |
| 状态（URL）     | **nuqs** 2.2                                                | URL 状态（如当前选股代码）                     |
| 表单          | **react-hook-form** 7.53 + **Zod** 3.23                     | 表单 + 校验                             |
| HTTP        | **axios** 1.7                                               | 自动解包 `{code, data, message}`        |
| 工具          | **lodash-es** + **date-fns** + **cmdk**                     | 通用工具 + 命令面板                         |
| Web Worker  | **Comlink** 4.4                                             | QuantumBackground 粒子计算              |
| 图标          | **lucide-react** 0.460                                      | V3 量子态图标                            |
| 代码生成        | **orval** 8.17                                              | OpenAPI → React Query Hooks         |
| Lint/Format | **Biome** 2.5                                               | Lint + Format（替代 ESLint + Prettier） |
| 测试          | **Vitest** 2.1 + **@testing-library/react** 16              | 单元 + 集成测试                           |

### 5.3 V2 / V3 视觉栈兼容策略

| 阶段   | 视觉栈                              | 适用页面             |
| ---- | -------------------------------- | ---------------- |
| V2.0 | MUI 5 + Emotion                  | 旧页面（如 KLineView） |
| V3.0 | **Tailwind + shadcn/ui + Radix** | 新页面统一 V3         |

V2 与 V3 **可共存**；旧页面不强制迁移。详细规范见 `.trae/rules/02-frontend-react.md` §0/§7。

***

## 6. 项目结构

```
lianghua/
├── backend/                              # 后端（v2 DDD 4 层架构）
│   ├── config/                           # Pydantic Settings + 路径常量
│   ├── shared/                           # 跨领域共享
│   │   ├── domain/                       # values / exceptions / events
│   │   ├── application/                  # DTO / UoW
│   │   └── infrastructure/               # logging / retry / database / caching / event_bus
│   ├── domains/                          # 7 个边界上下文
│   │   ├── market_data/                  # K线 / 实时行情 / 复权
│   │   ├── factor/                       # 因子库 / 计算 / 评价
│   │   ├── strategy/                     # 策略编辑 / 信号生成
│   │   │   ├── strategies/               # BaseStrategy + MA / MACD / RSI
│   │   │   └── registry.py               # 策略自注册（auto_discover）
│   │   ├── backtest/                     # 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点
│   │   │   └── research.py               # vectorbt 向量化筛选
│   │   ├── portfolio/                    # 模拟下单 / 撮合 / 订单 / 持仓 / 资金
│   │   ├── alert/                        # 规则匹配 / 通知 / 异常
│   │   └── risk/                         # 止损 / 止盈 / 集中度 / 回撤 / 夏普
│   ├── applications/                     # 8 个 application services
│   │   ├── market_data/                  # 编排：拉数据 → 复权 → 缓存 → 因子
│   │   ├── factor/
│   │   ├── strategy/
│   │   ├── backtest/                     # 编排：回测 → 风险 → 报告
│   │   ├── portfolio/                    # 编排：下单 → 撮合 → 持仓 → 资金
│   │   ├── alert/                        # 编排：信号检测 → 通知
│   │   ├── report/                       # 编排：报告生成 + HTML 导出
│   │   └── risk/
│   ├── infrastructure/                   # 具体实现（DB / futu / 仓储）
│   │   ├── market_data/
│   │   │   ├── repositories.py           # SQLiteMarketDataRepository
│   │   │   └── futu_client.py            # futu-api 包装
│   │   ├── alert/repositories.py
│   │   └── event_bus/                    # 进程内事件总线
│   ├── presentation/                     # FastAPI 入口
│   │   ├── main.py                       # FastAPI app + lifespan
│   │   ├── deps.py                       # DI 工厂（lru_cache 单例 + Depends）
│   │   ├── ws.py                         # WebSocket 路由
│   │   ├── api/v1/                       # 10 个路由模块
│   │   │   ├── meta.py                   # /meta/health
│   │   │   ├── market_data.py            # /market-data/{kline,summary,with_factors}
│   │   │   ├── factors.py                # /factors/*
│   │   │   ├── strategies.py             # /strategies/*
│   │   │   ├── backtests.py              # /backtests/*
│   │   │   ├── portfolio.py              # /portfolio/{orders,trades,status}
│   │   │   ├── alerts.py                 # /alerts/*
│   │   │   ├── risks.py                  # /risks/*
│   │   │   └── reports.py                # /reports/*
│   │   └── static/react/                 # Vite 构建产物（gitignore）
│   └── tests/                            # DDD 架构门禁测试
│       └── test_ddd_v27.py
│
├── frontend/                             # 前端（V3 视觉栈 + 8 领域）
│   ├── src/
│   │   ├── main.tsx                      # 入口：Query / Tooltip / Router Provider + QuantumBackground
│   │   ├── app/                          # 应用层（布局 / 路由壳 / fallback）
│   │   │   ├── AppLayout.tsx             # 三栏布局（TopBar + Outlet + StatusBar）
│   │   │   ├── layout/{TopBar,StatusBar}.tsx
│   │   │   ├── DomainPageShell.tsx       # 7 领域占位壳
│   │   │   └── PageFallback.tsx          # 路由级 lazy fallback
│   │   ├── domains/                      # 8 个领域（与后端 1:1 + monitor）
│   │   │   ├── market-data/              # ✅ 端到端
│   │   │   │   ├── engine/               # KLineChartEngine.tsx（纯渲染内核）
│   │   │   │   ├── adapters/             # 7 个 ChartTypeAdapter + Registry
│   │   │   │   ├── markets/              # 3 个市场配置 + Registry
│   │   │   │   ├── components/           # ChartPanel / WatchlistPanel / OrderPanel / KLineView
│   │   │   │   ├── hooks/                # useKLineQuery / useKLineSummary / usePortfolioHooks
│   │   │   │   ├── services/             # klineApi / portfolioApi（后端 v2.7 适配）
│   │   │   │   ├── store/                # useWatchlistStore（Zustand + persist）
│   │   │   │   ├── pages/                # MarketDataPage.tsx
│   │   │   │   ├── types/                # KLineDataPoint / KLinePeriod / ChartTypeVariant / IndicatorType
│   │   │   │   └── utils/                # toLwcTime
│   │   │   ├── factor/                   # ⬜ stub
│   │   │   ├── strategy/                 # ⬜ stub
│   │   │   ├── backtest/                 # ⬜ stub
│   │   │   ├── portfolio/                # ⬜ stub
│   │   │   ├── monitor/                  # ⬜ stub（前端独有）
│   │   │   ├── report/                   # ⬜ stub
│   │   │   └── risk/                     # ⬜ stub
│   │   ├── shared/                       # 跨领域共享
│   │   │   ├── components/
│   │   │   │   ├── ui/                   # 🆕 V3 shadcn/ui（Button/Card/Input/Tabs/Badge/Tooltip/Dialog/Select/Skeleton/Label/Separator）
│   │   │   │   └── quantum/              # 🆕 V3 量子态（QuantumBackground / GlassPanel / QuantumText / particleWorker）
│   │   │   ├── services/                 # apiClient（axios 自动解包）+ wsService（WS 单例 + 重连 + 心跳）
│   │   │   ├── store/                    # uiStore / useAppStore / useNotificationStore
│   │   │   ├── hooks/                    # useApi / useDebounce / useLocalStorage / useWebSocket / useDomainReady
│   │   │   ├── types/                    # api.ts / errorCodes.ts / common.ts
│   │   │   ├── utils/                    # cn / format / formatters
│   │   │   ├── theme/                    # palette / typography / theme（MUI 5 深色主题）
│   │   │   ├── config/                   # constants / domainNav（8 领域导航）
│   │   │   └── styles/theme.css          # 🆕 V3 HSL CSS Variables
│   │   ├── infrastructure/
│   │   │   ├── api/
│   │   │   │   ├── customInstance.ts     # orval mutator（桥接 apiClient）
│   │   │   │   └── generated/            # orval 生成（不手改）
│   │   │   └── cache/queryClient.ts      # React Query client
│   │   └── test/setup.ts                 # jsdom + jest-dom matchers
│   ├── tailwind.config.ts                # 🆕 V3 Quantum 主题（颜色 / 渐变 / 光晕 / 动画）
│   ├── postcss.config.js                 # Tailwind + Autoprefixer
│   ├── orval.config.ts                   # OpenAPI → React Query hooks
│   ├── biome.json                        # Lint + Format（lineWidth 120）
│   ├── vitest.config.ts                  # jsdom + v8 coverage
│   ├── vite.config.ts                    # /api /ws 代理 5023；base: '/react/'
│   ├── tsconfig.json + tsconfig.node.json
│   ├── package.json                      # V2 + V3 共 42 个依赖 + 10 个 scripts
│   └── pnpm-lock.yaml
│
├── data/                                 # 运行时数据（gitignore）
│   ├── quant_cache.db                    # SQLite 主库
│   ├── quant_cache.db-wal                # WAL 模式
│   ├── quant_cache.db-shm
│   ├── BalanceStatement/                 # 历史账单
│   └── schema_factor_system.sql
│
├── docs/                                 # 文档
│   ├── API架构升级/
│   │   ├── 后端DDD重构迁移计划-v2.md     # 后端 DDD 总纲
│   │   ├── 前端DDD架构与各领域设计-v1.md  # 前端 DDD 总纲
│   │   └── ...
│   ├── ui/
│   │   ├── 06_UI设计方案_Quant_Terminal_Pro.md  # 量子态 UI 设计
│   │   ├── 07_渲染架构设计_Quant_Terminal_Pro.md # 4 层渲染架构 + Web Worker
│   │   └── ...
│   ├── ci/ARCHITECTURE.md                # CI 架构
│   ├── api-inventory.md                  # API 端点清单
│   ├── conversation-log.md
│   └── ...
│
├── scripts/
│   ├── export_openapi.py                 # OpenAPI 导出（→ frontend/openapi-spec.json）
│   ├── ci/                               # CI 探针
│   │   ├── check_python_version.py
│   │   ├── verify_requirements.py
│   │   ├── smoke_start.py
│   │   └── frontend_probe.py             # V3 视觉栈指纹校验
│   ├── smoke_*.py
│   └── clean_pycache_legacy.py
│
├── tests/                                # pytest（38 文件，~491 tests）
│   ├── conftest.py
│   ├── test_api_*.py                     # 17 个 API 模块测试
│   ├── test_*.py                         # 核心层单元 / 集成
│   └── test_ddd_architecture.py          # 架构门禁
│
├── .gitlab-ci.yml                        # GitLab CI（5 stage）
├── .gitea-ci/workflow.yaml               # Gitea Actions 备选
├── .github/workflows/ci.yml              # GitHub Actions（历史）
├── .trae/
│   ├── rules/                            # 7 条项目规则（DDD / API / Git / 测试等）
│   └── skills/                           # arch-audit / ci-trigger / openapi-sync 3 技能
├── .workbuddy/                           # 工作日志 + 团队上下文
├── .vulture.toml                         # 死代码检测
├── biome.json                            # 后端 Python Lint（项目根）
├── .env.example                          # 环境变量模板
├── .gitignore                            # 完整忽略规则
├── pytest.ini                            # 测试标记（smoke/contract/integration/slow/architecture/unit）
├── requirements.txt                      # 21 个 Python 依赖（v2 §2.6 锁）
├── start.py                              # 统一启动入口（v1→v2 路径已全量修复）
└── start.bat                             # Windows 双击启动
```

***

## 7. 业务开发

### 7.1 后端：添加新策略

```python
# backend/domains/strategy/strategies/my_strategy.py
from backend.domains.strategy.strategies.base import BaseStrategy

class MyStrategy(BaseStrategy):
    name = "my_strategy"
    description = "自定义策略"

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df["signal"] = 0
        # ... 实现信号逻辑
        return df

    def default_params(self) -> dict:
        return {"threshold": 0.05}
```

**自动注册**：`domains/strategy/registry.py` 的 `auto_discover()` 会在 `domains/strategy/strategies/` 包内扫描所有 `BaseStrategy` 子类，无需手动注册。

### 7.2 后端：添加 API 端点

```python
# backend/presentation/api/v1/my_module.py
from fastapi import APIRouter, Query
from pydantic import BaseModel
from backend.presentation.api.v1.api_utils import api_success

router = APIRouter(prefix="/mymodule", tags=["mymodule"])

class MyResponse(BaseModel):
    field: str

@router.get("/list", summary="我的列表")
async def list_items(code: str = Query(..., description="股票代码")) -> dict:
    # 调 domain service（单领域内）或 application service（跨领域）
    return api_success([MyResponse(field="...")])
```

注册到 `presentation/api/v1/__init__.py::register_v1_routes(app)`，路由自动挂载到 `/api/v1/mymodule/list`。

### 7.3 前端：添加新页面

```typescript
// frontend/src/domains/market-data/pages/MyPage.tsx
import { useKLineQuery } from "@domains/market-data/hooks/useKLineQuery";
import { GlassPanel } from "@shared/components/quantum/GlassPanel";
import { QuantumText } from "@shared/components/quantum/QuantumText";

export function MyPage() {
  const { data, isLoading } = useKLineQuery({ code: "SH.000001" });
  return (
    <GlassPanel>
      <QuantumText>市场数据</QuantumText>
      {isLoading ? <Skeleton /> : <ChartPanel data={data} />}
    </GlassPanel>
  );
}
```

在 `frontend/src/main.tsx` 的 `router.tsx` 中注册路由 → orval 自动从后端 OpenAPI 生成 hooks。

### 7.4 OpenAPI → orval 自动同步

```bash
# 1) 启动后端（自动导出 OpenAPI 到 frontend/openapi-spec.json）
python start.py --dev

# 2) 生成 React Query hooks
cd frontend
pnpm run orval

# 生成位置: src/infrastructure/api/generated/
# 使用示例：
# import { useListItemsApiMymoduleListGet } from "@infrastructure/api/generated";
```

***

## 8. 测试

### 8.1 后端 pytest

```bash
# 全部测试（38 文件，~491 tests）
python -m pytest tests/ -v -W ignore::pytest.PytestUnhandledThreadExceptionWarning

# 按 marker 分类
python -m pytest -m smoke           # 冒烟测试（路由可达 + 响应格式）
python -m pytest -m contract        # 契约测试（OpenAPI 规范 + 统一响应）
python -m pytest -m integration     # 集成测试（DI 注入深度测试）
python -m pytest -m architecture    # 架构门禁（DDD 分层约束）
python -m pytest -m unit            # 纯单元测试

# 死代码检测
python -m vulture backend/ --config .vulture.toml --min-confidence 60

# 收集（不运行）
python -m pytest tests/ --collect-only -q
```

### 8.2 前端 Vitest

```bash
cd frontend

# 类型检查
pnpm run typecheck

# Lint + Format
pnpm run check
pnpm run check:fix

# 单元测试
pnpm run test
pnpm run test:watch          # 监听模式
pnpm run test:coverage       # 覆盖率（v8）

# 生产构建
pnpm run build
```

***

## 9. CI/CD

| 文件                                   | 用途                                                                |
| ------------------------------------ | ----------------------------------------------------------------- |
| `.gitlab-ci.yml`                     | GitLab CI（5 stage: static / bootstrap / audit / smoke / frontend） |
| `.gitea-ci/workflow.yaml`            | Gitea Actions 备选（Windows Runner）                                  |
| `.github/workflows/ci.yml`           | GitHub Actions（历史）                                                |
| `scripts/ci/check_python_version.py` | Python 3.13 硬门禁                                                   |
| `scripts/ci/verify_requirements.py`  | requirements.txt 完整性                                              |
| `scripts/ci/frontend_probe.py`       | V3 视觉栈指纹 + 8 领域目录校验                                               |
| `scripts/ci/smoke_start.py`          | start.py 入口冒烟                                                     |

5 个 GitLab job：

- `lint:startup` — 静态检查（start.py AST + Python 版本 + requirements）
- `venv:setup` — `.venv` 自动注入（核心，验证 start.py `--setup` 流程）
- `deps:platform-audit` — 平台敏感包审计（futu / TA-Lib / pandas-ta / vectorbt / quantstats）
- `smoke:startup` — 启动验证（`presentation.api.v1` 导入链）
- `frontend:probe` + `frontend:build` — 前端探针 + 构建

***

## 10. 文档索引

### 10.1 架构总纲

| 文档                                                                                               | 用途                               |
| ------------------------------------------------------------------------------------------------ | -------------------------------- |
| [docs/API架构升级/后端DDD重构迁移计划-v2.md](docs/API架构升级/后端DDD重构迁移计划-v2.md)                                 | 后端 DDD 一次定稿版（ADR-001 \~ ADR-008） |
| [docs/API架构升级/前端DDD架构与各领域设计-v1.md](docs/API架构升级/前端DDD架构与各领域设计-v1.md)                             | 前端 DDD 8 领域设计                    |
| [docs/ui/06\_UI设计方案\_Quant\_Terminal\_Pro.md](docs/ui/06_UI设计方案_Quant_Terminal_Pro.md)           | 量子态 UI 设计方案                      |
| [docs/ui/07\_渲染架构设计\_Quant\_Terminal\_Pro.md](docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md)           | 4 层渲染架构 + Web Worker             |
| [docs/architecture/V3\_ARCHITECTURE\_REDESIGN.md](docs/architecture/V3_ARCHITECTURE_REDESIGN.md) | V3 架构重设计                         |
| [docs/PRD.md](docs/PRD.md)                                                                       | 产品需求                             |
| [docs/REQUIREMENTS\_SPEC\_V1.md](docs/REQUIREMENTS_SPEC_V1.md)                                   | 需求规格 V1                          |

### 10.2 API & 业务

| 文档                                                                                           | 用途             |
| -------------------------------------------------------------------------------------------- | -------------- |
| [docs/api-inventory.md](docs/api-inventory.md)                                               | API 端点清单       |
| [docs/后端API文档.md](docs/后端API文档.md)                                                           | 后端 API 详解      |
| [docs/前端API文档.md](docs/前端API文档.md)                                                           | 前端 API 调用层     |
| [docs/architecture-portfolio-trade-enhance.md](docs/architecture-portfolio-trade-enhance.md) | Portfolio 增强架构 |
| [docs/ARCHITECTURE-kline-sync.md](docs/ARCHITECTURE-kline-sync.md)                           | K线同步架构         |

### 10.3 开发规范

| 文档                                   | 用途                                       |
| ------------------------------------ | ---------------------------------------- |
| `.trae/rules/00-project-overview.md` | 项目总览（必读）                                 |
| `.trae/rules/01-backend-python.md`   | 后端 Python / FastAPI 规范（包含原 FastAPI 迁移规范） |
| `.trae/rules/02-frontend-react.md`   | 前端 React / TypeScript 规范                 |
| `.trae/rules/03-api-design.md`       | API 设计与契约规范                              |
| `.trae/rules/04-git-commit.md`       | Git 提交信息规范                               |
| `.trae/rules/06-testing.md`          | 测试规范                                     |
| `.trae/rules/07-rule-evolution.md`   | 规则演进                                     |

### 10.4 CI & 部署

| 文档                                                 | 用途    |
| -------------------------------------------------- | ----- |
| [docs/ci/ARCHITECTURE.md](docs/ci/ARCHITECTURE.md) | CI 架构 |
| [docs/沙盒环境配置指南.md](docs/沙盒环境配置指南.md)               | 沙盒环境  |
| [docs/依赖许可证审计报告.md](docs/依赖许可证审计报告.md)             | 依赖审计  |

### 10.5 项目演进

| 文档                                                   | 用途          |
| ---------------------------------------------------- | ----------- |
| [docs/技术栈升级-2026-06-16.md](docs/技术栈升级-2026-06-16.md) | V3 视觉栈技术栈升级 |
| [docs/conversation-log.md](docs/conversation-log.md) | AI 对话日志     |

***

## 11. 项目规则与严禁事项

依据 `.trae/rules/00-project-overview.md` 5 条硬约束：

1. **API 路径必须是** **`/api/v1/*`**（禁止 `/api/xxx`）
2. **DI 必须用 FastAPI Depends + Protocol**（禁止 `set_xxx_deps` setter）
3. **业务逻辑必须落** **`domains/{x}/`**（禁止 `core/` `strategies/` `factors/` `risk/` `alerts/` 等 v1 目录）
4. **跨领域必须用 application service 编排**（domain service 不可跨领域直接调用）
5. **前端业务必须放** **`domains/{x}/`**（禁止 `features/{x}/`）

**严禁事项**：

- ❌ 新增 Flask 兼容层 / `from backend.web.app import`
- ❌ 手写 `set_xxx_deps()` setter
- ❌ `from core.data_cache import` / `from core.utils import`（v2 废除 `core/` 业务模块）
- ❌ 业务代码 `import sqlite3` / `import futu`（必须通过 Protocol Repository）
- ❌ `/api/xxx` 路径（必须 `/api/v1/xxx`）
- ❌ risk 塞进 strategy（v2 独立为 `domains/risk/`）
- ❌ domain service 跨领域直接调用
- ❌ 在 `frontend/src/features/` 写业务
- ❌ 在前端 `services/` 写新文件（只留 `apiClient.ts` + `wsService.ts`）
- ❌ 新增 22 个 requirements.txt 之外的依赖（v2 §2.6）
- ❌ 写兼容代码（v2 文档明确禁止"新旧代码并存"）
- ❌ Pydantic v1 语法（`@validator` / `.dict()` / `class Config`）— 用 v2 风格

**速查命令**（发现任一即 fail）：

```bash
grep -rn "set_xxx_deps" backend/ 2>/dev/null
grep -rn "from core\." backend/ --include="*.py" 2>/dev/null
grep -rn "from web.app import" backend/ --include="*.py" 2>/dev/null
grep -rn "from web.api import" backend/ --include="*.py" 2>/dev/null
grep -rn "from strategies\." backend/ --include="*.py" 2>/dev/null
grep -rn "from factors\." backend/ --include="*.py" 2>/dev/null
grep -rn "from risk\." backend/ --include="*.py" 2>/dev/null
grep -rn '"/api/[^v]' backend/ --include="*.py" 2>/dev/null
grep -rn "features/.*/" frontend/src/ --include="*.tsx" 2>/dev/null
```

***

## 12. License

Private / 内部项目
