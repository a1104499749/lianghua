# DAG 与前端 V5 重构审查报告（V1.0）

> **审查范围**：git 未提交的 70+ 个文件（后端 27 + 前端 48）
> **审查基线**：
> - `docs/重构方案/数据基础设施层总体设计方案-v3.0.md`（实际为 v4.0）
> - `docs/重构方案/数据基础设施层执行与验收文档-v2.0.md`（实际为 v3.0）
> - `docs/重构方案/功能需求与架构演进路线图-v2.0.md`（实际为 v3.0）
> - `docs/V5主题与UI架构深度分析_V5.2.md`
> - `docs/V5升级对照表-现有API核对_V5.2.md`
> - `.trae/rules/00-project-overview.md` 全局硬约束
> - 用户记忆约束："不写兼容层代码"、"一次性综合修改，不重复"
> **审查日期**：2026-06-26
> **审查结论**：❌ **不通过合并**。发现 **3 项架构违规**、**4 项 DAG 设计能力缺失**、**多处妥协/兼容代码**、**1 个违规临时脚本**、**系统性 async 路由阻塞隐患**、**V5 主题统一未完成**。

---

## 目录

1. [执行摘要](#1-执行摘要)
2. [审查范围与方法](#2-审查范围与方法)
3. [后端 DAG 重构审查](#3-后端-dag-重构审查)
4. [前端 V5 重构审查](#4-前端-v5-重构审查)
5. [妥协代码与向后兼容问题专项](#5-妥协代码与向后兼容问题专项)
6. [Bug 隐患与风险评估](#6-bug-隐患与风险评估)
7. [修复优先级矩阵](#7-修复优先级矩阵)
8. [建议的修复执行顺序](#8-建议的修复执行顺序)
9. [附录：未审查文件清单](#9-附录未审查文件清单)

---

## 1. 执行摘要

### 1.1 总体结论

| 维度 | 通过 | 警告 | 失败 | 备注 |
|------|------|------|------|------|
| 架构合规（A） | 12 | 1 | 1 | presentation 直接 import infrastructure 是硬伤 |
| DAG 设计合规（B） | 1 | 2 | 4 | 声明式因子/流批一体/version 列均未实现 |
| V5 5列布局（A 前端） | 5 | 1 | 0 | 布局基本到位 |
| 单一数据源（B 前端） | 6 | 0 | 0 | 唯一干净的部分 |
| 主题系统统一（C 前端） | 2 | 3 | 1 | V3/V5 双主题并存是最大偏差 |
| 代码质量（C/D） | 5 | 1 | 5 | f-string logger + 手写 service |
| 妥协/兼容代码（D/E） | 0 | 4 | 8 | **重灾区**，多处显式向后兼容 |
| Bug 隐患（E/F） | 4 | 4 | 2 | async 阻塞 + FOUC 闪烁 |

### 1.2 阻塞合并的硬伤（必须修复）

**P0 阻塞项**（10 项）：

1. 🔴 `backend/_check_lineage.py` 违规临时脚本（`import sqlite3` + `print()` + 硬编码路径）
2. 🔴 `applications/market_data/prefetch.py` 全文件 13 处 f-string logger 违反日志规范
3. 🔴 `data_health.py`/`factors.py`/`kline.py` async 路由直接调用同步 IO，最长可阻塞事件循环 60 秒
4. 🔴 `factors.py:21`/`kline.py:12` presentation 直接 import infrastructure 具体类（违反 DDD 分层）
5. 🔴 `kline.py:118` 路由函数体内 `import pandas`（明确违反禁令）
6. 🔴 `factors.py:260,266,298,334` 路由访问 `svc._results` 私有属性
7. 🔴 `prefetch.py:68-83`/`futu_repository.py:109-123` setter 反模式（`set_repository`/`set_on_kline_ready`）
8. 🔴 DAG 设计能力缺失：B5（kline/factor_results 加 version 列）、B6（@factor_definition）、B7（StreamBatchEngine）
9. 🔴 `frontend/index.html` FOUC 主题恢复脚本不识别三主题，V3 用户刷新必闪烁
10. 🔴 `frontend/src/domains/factor/services/factorApi.ts` 手写 service 违反项目硬约束

**P1 合并前修**（5 项）：

1. 🟠 `AShareConfig.ts`/`HKStockConfig.ts`/`USStockConfig.ts` 硬编码 hex 未读取 CSS 变量
2. 🟠 `portfolio/components/SmartContextPanel.tsx`（1142 行）+ `FeatureContent.tsx`（754 行）HoldingsTab/TradesTab 重复实现
3. 🟠 非 K 线面板（WatchlistPanel/HoldingsPanel/SmartContextPanel/RightPanel）保留 V3 颜色类名
4. 🟠 `OrderBookPanel.tsx`/`FeatureContent.tsx` Mock 数据占位（应渲染空态/Skeleton）
5. 🟠 `useKlineFetchWs.ts:38` progress undefined 时 `undefined * 100 = NaN` 风险

---

## 2. 审查范围与方法

### 2.1 审查文件清单（70 个）

**后端 27 个**：
- data_infrastructure（4）：container.py、dag/providers/kline_provider.py、lineage/tracker.py、observability/center.py
- applications（5）：factor/async_service.py、market_data/prefetch.py、market_data/unified_service.py、realtime/broadcasters.py、signal/services.py
- infrastructure（3）：market_data/futu_dedup.py、market_data/futu_repository.py、market_data/repositories.py
- domains（1）：factor/correlation.py
- presentation（4）：api/v1/data_health.py、api/v1/factors.py、api/v1/market_data/kline.py、dependencies/service_providers.py
- 临时脚本（1）：`backend/_check_lineage.py`（违规）
- 测试（9）：data_infrastructure/dag/* 7 个 + lineage/test_lineage_tracker.py + test_kline_factor_management_api.py

**前端 48 个**：
- app 布局（7）：AppLayout.tsx、CenterPanel.tsx、LeftSidebar.tsx、RightPanel.tsx、TopBar.tsx、DomainPanel.tsx（新）、DomainRail.tsx（新）
- store（7）：5 个域 store + useKLineDataStore + useWatchlistStore
- market-data（17）：FeatureContent、KLineChartArea、KLineChartContainer、KLineDataActions、KLineToolbar、WatchlistPanel、OrderBookPanel（新）、TimeShareAdapter、loadStrategy、KLineChartEngine、VolumeManager、engine/types、AShareConfig、HKStockConfig、USStockConfig、markets/types、KLinePeriod
- factor（6）：FeatureContent、SmartContextPanel、hooks/index、hooks/useFactor、services/factorApi（违规）、types/index
- portfolio（3）：FeatureContent、HoldingsPanel、SmartContextPanel
- 主题与样式（5）：theme.css、tailwind.config.ts、quantum/ThemeProvider.tsx（新）、quantum/index.ts、main.tsx、index.html
- orval 与 hooks（2）：lianghuaQuantAPI.ts、useKlineFetchWs.ts（新）

### 2.2 审查方法

1. **基线对照**：将每个文件对照设计文档明确要求的能力逐项核对
2. **规则扫描**：按 `.trae/rules/00-project-overview.md` + `01-backend.md` + `02-frontend.md` + `07-security.md` 硬约束逐条验证
3. **妥协代码识别**：搜索 "兼容"/"v3.x"/"fallback"/"TODO"/"stub"/"mock" 等关键词 + 检查双实现/僵尸字段/死代码
4. **Bug 隐患评估**：检查异步边界/线程安全/资源泄漏/SQL 注入/敏感信息泄漏

---

## 3. 后端 DAG 重构审查

### 3.1 架构合规（A 类）

#### A1 领域层反向依赖 data_infrastructure ✅ PASS
- `domains/factor/correlation.py` 仅 import 同领域 services，未反向依赖。

#### A2 data_infrastructure 持有 application 服务引用 ⚠️ WARN（双向依赖）
- **位置**：`backend/data_infrastructure/container.py:89-225`
- **问题**：`DataInfrastructureContainer.initialize()` 接收 `signal_service/portfolio_service/risk_service/alert_service/backtest_service` 五类应用服务并注入到 Provider。Provider 在 `load_asset()` 中调用应用服务的业务方法（如 `signal_service.scan_signals()`）。
- **违反设计**：v3.0 总体方案 §4.3 原则二"数据基础设施层不包含业务规则"，且分层方向应是 application → data_infrastructure，此处出现**双向依赖**（`applications/factor/async_service.py:31` import data_infrastructure.container，data_infrastructure 又持有 applications 服务引用）。
- **修复建议**：Provider 不应直接持有应用服务引用。改为：
  - 方案 A：Provider 只负责数据加载/缓存/血缘，业务计算由 application 层在 Provider 返回数据后自行编排
  - 方案 B：通过事件总线解耦（设计文档明确"通过事件解耦，复用 event_bus/bus.py"）

#### A3/A4 sqlite3/futu import 越层 ✅ PASS
- `data_infrastructure/lineage/tracker.py:21` 和 `infrastructure/market_data/repositories.py:11` 的 `import sqlite3` 属于允许层（infrastructure / data_infrastructure 持久化实现）。
- domains/applications 层无违规 import。

#### A5 Protocol 无 I 前缀 ✅ PASS
- `LineageTracker(Protocol)`、`ObservabilityCenter(Protocol)` 均无 I 前缀。

#### A6 API 路径 `/api/v1/*` ✅ PASS
- `data_health.py:15`（`/data-health`）、`factors.py:24`（`/factor`）、`kline.py:24`（`/market-data`）均用相对前缀，由 main.py 统一加 `/api/v1`。

#### A7 不引入 Qlib/QuantFlow/Polars ✅ PASS
- 全部审查文件未发现 `import qlib/quantflow/dolphindb/polars`。

#### 附加违规：presentation 直接 import infrastructure ❌ FAIL
- **位置**：
  - `backend/presentation/api/v1/factors.py:21` `from infrastructure.market_data.futu_repository import FutuMarketDataRepository`
  - `backend/presentation/api/v1/kline.py:12` 同上
  - `factors.py:45,94,123,146` 路由参数注解用具体实现类而非 Protocol
- **违反**：DDD 分层规范，presentation 应依赖 application + domain Protocol。
- **修复**：改为 `from domains.market_data.repositories import MarketDataRepository`（Protocol），路由参数注解用 Protocol 类型。

### 3.2 DAG 设计合规（B 类）

#### B1 DataAsset 字段完整性 ⚠️ WARN
- `container.py:337-344, 393-400` 创建 DataAsset 时只设置 `asset_id/asset_type/symbol/period/priority/metadata`，**未显式设置 `depends_on/status/version/last_updated`**。
- **风险**：若 DataAsset 这些字段无默认值会运行时报错；若有默认值，version 始终为默认值，与"版本管理"能力脱节。

#### B2 DAG 四大能力 ⚠️ PARTIAL
- 失效传播 ✅：`container.py:336` `self.dag.invalidate(asset_id)`
- 优先级调度 ✅：`container.py:346` `self.dag.submit(asset_id, priority)`
- 依赖图 ⚠️：KLineProvider.load_asset 内部未声明 depends_on，FactorProvider 通过 make_asset_id 构造依赖（未审查到 _DEPENDENCY_RULES 注册）
- Lazy 按需计算 ⚠️：未发现 Lazy 加载机制，`get_kline`/`get_factor` 都是阻塞 `get_asset(timeout=)`

#### B3 KLineProvider P0-P3 优先级 ⚠️ WARN
- `kline_provider.py` 的 `load_asset(asset)` 方法**无 priority 参数**，Provider 内部不处理优先级。
- 优先级由 DAGEngineImpl 在调度层处理，Provider 层无法验证。

#### B4 血缘记录字段完整 ✅ PASS
- `tracker.py:51-65` LineageRecord 含全部 10 个字段：`lineage_id/asset_id/version/source_type/upstream_assets/processing_steps/compute_engine/computed_at/compute_duration_ms/quality_score/quality_issues`。
- SQLite 表结构（`tracker.py:124-161`）与 dataclass 字段一一对应。

#### B5 版本管理 SQLite 加列方案 ❌ FAIL
- **设计文档要求**：在 `kline_cache`/`factor_results` 表加 `version INT DEFAULT 0` 列。
- **实际实现**：
  - `repositories.py:294-320` SQLiteMarketDataRepository._init_schema 中 **kline 表无 version 列**。
  - `tracker.py:124-161` 新建独立的 `lineage_records` 表有 version 列，但这不是设计文档要求的"kline_cache/factor_results 加列方案"。
- **影响**：无法按版本查询/回滚 K 线和因子数据本身，只能在血缘表里看到 version 标签。
- **修复**：在 `kline` 表和 `factor_results` 表执行 `ALTER TABLE ... ADD COLUMN version INTEGER DEFAULT 0`。

#### B6 声明式因子定义 ❌ FAIL
- 全部 27 个文件**未发现 `@factor_definition` 装饰器**，**未发现 `FactorDefinition` Protocol**。
- `async_service.py:411-422` `_detect_engine()` 是**硬编码因子集合判断**（`talib_factors = {"rsi_14", "macd_signal", ...}`），属于业务规则硬编码。
- `test_factor_provider.py:228-234` 测试 `FactorProvider._detect_compute_engine`，与 `async_service._detect_engine` 逻辑重复（见 D3）。
- **修复**：按设计文档实现 `@factor_definition` 装饰器 + FactorDefinition Protocol，因子元数据（含 engine/depends_on/category）声明式注册。

#### B7 流批一体 StreamBatchEngine ❌ FAIL
- 全部 27 个文件**未发现 `StreamBatchEngine`/`SlidingWindow`/同源校验**（≤1e-6 SMA / ≤1e-3 EMA）。
- 设计文档明确要求"流批一体计算规范"，但完全未实现。
- **修复**：新建 `data_infrastructure/pipelines/stream_batch.py`，实现 StreamBatchEngine + SlidingWindow + 同源校验测试。

> **注**：执行验收文档 v3.0 §5.3/§5.4 明确声称"声明式因子定义 + 流批一体"已落地（114 新增测试），但本次审查的 git 未提交文件中**未见对应实现代码**。两种可能：(a) 实现在已提交分支，本次未提交部分仅含微调；(b) 验收文档与代码不同步。建议核对 `backend/data_infrastructure/dag/providers/factor_definition.py`、`backend/data_infrastructure/pipelines/stream_batch.py` 是否存在。

### 3.3 代码质量（C 类）

#### C1 print() 替代 logger ❌ FAIL
- **`backend/_check_lineage.py:5,8,9,11,13`** — 5 处 `print()` 替代 logger。
- **该文件本身是违规临时脚本**（详见 §5.1）。

#### C2 f-string 格式化 logger ❌ FAIL（重灾区）
**`applications/market_data/prefetch.py` 全文件 13 处违规**：
| 行号 | 违规代码片段 |
|------|------------|
| 131-133 | `logger.debug(f"[prefetch.waiter] {code} {kline_type} 注册 waiter ...")` |
| 145-147 | `logger.warning(f"[prefetch.waiter] {code} {kline_type} waiter 超时 ({timeout}s)")` |
| 181-183 | `logger.info(f"[prefetch.waiter] {code} {kline_type} K线就绪，唤醒 {len(events)} waiter")` |
| 208 | `logger.debug(f"[prefetch] peek_kline_any_adjust {code} {kline_type} 异常: {e}")` |
| 232 | `logger.debug(f"[prefetch] WS broadcast failed: {e}")` |
| 242 | `logger.warning(f"[prefetch] 任务状态持久化失败 {task.task_id}: {e}")` |
| 275 | `logger.warning(f"[prefetch] 读取任务 {task_id} 失败: {e}")` |
| 295 | `logger.warning(f"[prefetch] 按代码查询任务失败 {code}: {e}")` |
| 313-315 | `logger.info(f"[prefetch] 恢复未完成任务 {task.task_id} ...")` |
| 318 | `logger.warning(f"[prefetch] 恢复任务失败: {e}")` |
| 344 | `logger.error(f"[prefetch] 日线拉取失败 {task.code}: {e}")` |
| 387 | `logger.warning(f"[prefetch] 分段拉取失败 ...")` |
| 401 | `logger.error(f"[prefetch] 分钟分段拉取失败 {task.code}: {e}")` |

**`infrastructure/market_data/repositories.py:469-472`** — 1 处。

**`applications/realtime/broadcasters.py:48-51`** — 双重违规：
1. f-string 格式化
2. 在 `__call__` 内动态 `import logging` 创建 logger（违反"每个模块独立 logger，不共享"）

**修复**：全部改为 `%` 占位符，如 `logger.warning("[prefetch] 任务状态持久化失败 %s: %s", task.task_id, e)`。broadcaster 的 logger 应在模块顶部声明。

#### C3 路由函数体内 5+ 步业务逻辑 ❌ FAIL
- **`factors.py:41-86` evaluate_factor**：拉K线 → 算因子 → 算 fwd_returns → calc_ic → calc_ir → calc_decay → layered_backtest，**7 步业务逻辑在路由内**。应抽到 FactorApplicationService。
- **`data_health.py:291-333` compute_factor**：调用 `infra.get_factor()` + 结果统计 + 异常处理 + asset_id 拼接，**5 步业务逻辑在路由内**。

#### C4 setter 反模式 ❌ FAIL
| 位置 | 违规 |
|------|------|
| `applications/market_data/prefetch.py:68-75` | `set_repository(repository: object)` |
| `applications/market_data/prefetch.py:77-83` | `set_task_repository(task_repository)` |
| `infrastructure/market_data/futu_repository.py:109-123` | `set_on_kline_ready(callback)` |

- 设计文档明确禁止 `set_xxx_deps()` setter，应用 Depends 工厂或构造函数注入。
- **修复**：`TieredPrefetchService.__init__` 改为接收 repository 和 task_repository 参数；`FutuMarketDataRepository.__init__` 改为接收 on_kline_ready 参数。`service_providers.py:264-276` 装配逻辑相应调整。

#### C5 Pydantic v2 语法 ✅ PASS
- 审查文件中未使用 Pydantic 模型（大部分用 `@dataclass`），未发现 `@validator`/`.dict()`/`class Config` 残留。

#### C6 敏感信息日志 ✅ PASS
- `futu_repository.py:191` 不含 host/port。未发现密码/密钥/host:port 完整记录。

### 3.4 附加发现

#### 附加-1 路由访问服务私有属性 ❌ FAIL
- **位置**：
  - `factors.py:260` `svc._results.list_computed_factors(...)`
  - `factors.py:266` `svc._results.load_results(...)`
  - `factors.py:298` `svc._results.clear(...)`
  - `factors.py:334` `svc._results.clear(...)`
  - `test_kline_factor_management_api.py:93` `mock_factor_svc._results = mock_results`
- **修复**：在 FactorAsyncService 暴露公共方法 `list_computed_factors()/load_results()/clear_results()`，路由调用公共方法。

#### 附加-2 路由函数体内 import ❌ FAIL
| 位置 | 违规 |
|------|------|
| `kline.py:118` | `import pandas as pd` — 明确违反"路由函数体内 import pandas"禁令 |
| `data_health.py:20-21` | `from presentation.deps import get_data_infrastructure` 函数内 import |
| `data_health.py:157` | `from data_infrastructure.cache.manager import CacheLevel` 函数内 import |
| `factors.py:258-263` | `from domains.strategy.signal_combination import (...)` 在 save_rule 方法内 import |
| `unified_service.py:49` | 函数内 `import time`（顶部第 18 行已 import）冗余 |

- **修复**：全部上提到模块顶部。

#### 附加-3 路由访问 infra 私有属性 ⚠️
- `data_health.py:280,282,287` `infra.dag._queue.peek_all()` / `len(infra.dag._queue)` / `len(infra.dag._assets)` — 用 `# noqa: SLF001` 抑制警告，访问 DAGEngineImpl 私有属性。
- **修复**：DAGEngineImpl 暴露 `get_status()` 公共方法返回 queue_size/queue_items/registered_assets。

#### 附加-4 assert 做运行时检查 ⚠️
- `async_service.py:441` `assert self._market is not None  # noqa: S101` — assert 在 `python -O` 下会被移除。
- **修复**：改为 `if self._market is None: raise RuntimeError(...)` 或直接删除（已校验）。

#### 附加-5 infrastructure 层访问外部库私有方法 ⚠️
- `futu_repository.py:364` `self._futu._parse_market(code)` — 访问 FutuClient 私有方法。
- **修复**：FutuClient 暴露公共 `parse_market()` 方法。

#### 附加-6 血缘 processing_steps 无真实耗时 ⚠️
- `async_service.py:382-397` `_record_lineage` 中所有 ProcessingStep 的 `duration_ms=0.0` — 血缘记录的耗时字段无真实数据，失去"分析瓶颈"能力。
- **修复**：在 `_run_task` 中用 `time.perf_counter()` 记录每步耗时，传入 LineageRecord。

#### 附加-7 魔法数字硬编码 ⚠️
| 位置 | 硬编码值 |
|------|---------|
| `data_health.py:183` | `total_types = 8` 应从 `len(AssetType)` 获取 |
| `prefetch.py:49` | `MINUTE_PERIODS = {"K_1M", ...}` 应从 KLinePeriod 枚举派生 |
| `futu_repository.py:240` | `futu_count = count if count > 0 else 10000` |
| `futu_repository.py:364` | `"lot_size": 100` |
| `tracker.py:100` | `db_path: str = "data/quant_cache.db"` 应从 config 获取 |

#### 附加-8 命名规范 ⚠️
- `observability/center.py:110` `self._ALERT_COOLDOWN_SECONDS = 300` — 实例属性用全大写，违反 PEP 8（全大写应为类常量）。应改为 `self._alert_cooldown_seconds` 或提升为类常量 `ALERT_COOLDOWN_SECONDS = 300`。

---

## 4. 前端 V5 重构审查

### 4.1 V5 5列布局合规（A 类）

#### A1 AppLayout 5 列 Grid ✅ PASS
- `frontend/src/app/AppLayout.tsx`：`gridTemplateColumns: '220px 48px 300px 1fr 280px'` 完全符合 V5 基线，TopBar 44px 横跨 5 列。

#### A2 DomainRail + DomainPanel 独立 ✅ PASS
- `DomainRail.tsx`（48px 竖向导航，8 领域分 RESEARCH/TRADE 两组）+ `DomainPanel.tsx`（300px SmartContext 注册表动态渲染）独立成列，URL 驱动。

#### A3 CenterPanel 结构 ✅ PASS
- `CenterPanel.tsx`：OrderBookPanel(200px) + KLineChartArea(flex-1) 垂直布局，使用 `useGlobalStore.currentSymbol` 单一数据源。

#### A4 TopBar 全宽 ✅ PASS
- `TopBar.tsx`：44px 顶栏跨 5 列，含通知、跑马灯、主题切换。但见 C4/E1 颜色与主题兼容问题。

#### A5 RightPanel 三段式 ✅ PASS
- `RightPanel.tsx`：Settings + Notes + Lineage 三段，LineageSection 使用 orval `useGetLineageApiV1DataHealthLineageAssetIdGet` 真实 hook。

#### A6 react-resizable-panels v4 API ⚠️ WARN
- 当前布局使用固定 CSS Grid，未引入 react-resizable-panels。若 V5 基线要求可拖拽分隔条则不合规；若仅要求"使用 v4 API 而非 v2/v3"则 ✅。建议明确基线意图。

### 4.2 股票代码单一数据源（B 类）— 全部通过 ✅

| 检查项 | 结论 | 证据 |
|--------|------|------|
| B1 5 个域 store 僵尸字段删除 | ✅ | useBacktestStore:31 / useFactorStore:31 / useMonitorStore:29 / useRiskStore:27 / useStrategyStore:35 注释确认删除 |
| B2 useKLineDataStore.currentSymbol ghost 字段删除 | ✅ | useKLineDataStore:62-64 注释确认 |
| B3 WatchlistPanel 改用 useGlobalStore.currentSymbol | ✅ | WatchlistPanel.tsx:71-72 |
| B4 所有切换股票入口统一 setCurrentSymbol | ✅ | 跨文件检索未见旁路 |
| B5 localStorage 一次性迁移脚本 | ✅ | main.tsx:46-80 MIGRATION_KEY 锁，幂等保护到位 |
| B6 useGlobalStore 不含业务状态 | ✅ | 仅承载 currentSymbol/currentDomain/systemProgress |

**这是本次重构最干净的部分**，符合用户记忆"一次性综合修改，不重复"。

### 4.3 主题系统统一（C 类）— 1 严重 3 警告

#### C1 tailwind.config V4 兼容别名 ⚠️ WARN
- `tailwind.config.ts:95-113`：保留 `quantum: { blue, 'blue-light', cyan, purple, ... }` 与 `deep: { space, 'space-2', surface, border }` 别名，将旧 token 映射到 V5 琥珀。注释标注 "V4 兼容别名"。
- **问题**：这是显式的向后兼容层。若 V5 基线要求"统一 HSL"，应在重构完成后删除别名并替换所有引用。
- **修复**：先批量替换组件中的 `quantum-blue`/`deep-space` 类名为 V5 token（见 E6 清单），再删除别名。

#### C2 theme.css 三主题选择器 ✅ PASS
- `theme.css:33-314`：`:root,.dark,[data-theme="v5"]` + `[data-theme="v3"]` + `.light` 三组完整定义。

#### C3 ThemeProvider + useTheme ✅ PASS
- `ThemeProvider.tsx:43-93`：useLocalStorage 持久化、CustomEvent 派发、class/data-theme 双标记。

#### C4 TopBar 主题切换硬编码颜色 ⚠️ WARN
- `TopBar.tsx:208-263`：`text-yellow-500`、`text-red-400`、`text-blue-400`、`bg-blue-500`、`bg-yellow-600` 等 Tailwind 原生色板硬编码，未走 HSL 变量。
- `NotificationMarquee` 在 483-491 行硬编码 `#60A5FA`/`#34D399`/`#FBBF24`/`#F87171`/`#94A3B8`。
- **修复**：替换为 `text-warning`/`text-error`/`text-info`/`text-success`/`text-tertiary`。

#### C5 ❌ 严重 — 市场配置硬编码 hex 未迁移
| 文件 | 行号 | 硬编码值 |
|------|------|---------|
| `domains/market-data/markets/AShareConfig.ts` | 14-22 | `up: '#f85149'`, `down: '#3fb950'`, `volumeUp: 'rgba(248,81,73,0.6)'` 等 |
| `domains/market-data/markets/HKStockConfig.ts` | 同上 | 同模式 |
| `domains/market-data/markets/USStockConfig.ts` | 同上 | 同模式 |

- 注释标注 "fallback" 但实际是常量定义，未读取 CSS 变量。这导致 **V3↔V5 主题切换时 K 线涨跌色不变**，违背 V5 "主题切换全覆盖" 要求。
- **修复**：在 MarketConfig 中将颜色字段改为 `readCssVar('--market-up', '#f85149')` 等运行时读取，或通过 props 由 KLineChartEngine 注入。

#### C6 KLineChartEngine 硬编码琥珀 fallback ⚠️ WARN
- `engine/KLineChartEngine.tsx:412, 704`：`hsla(38, 92%, 50%, 0.15)` 硬编码 + 注释 "V5 琥珀色"。
- `adapters/TimeShareAdapter.ts:33-35`：`hsl(38 92% 50%)` 同样硬编码。
- **修复**：统一改为 `readCssVar('--accent', 'hsl(44 80% 46%)')` + alpha 包装。

### 4.4 代码质量与规范（D 类）

#### D1 ❌ 严重 — factorApi.ts 手写 service 违规
- `domains/factor/services/factorApi.ts`：手写 8 个方法（listFactors / evaluate / fullEvaluation / bestFactors / nameFactor / getICAnalysis / getCorrelation / getLayeredBacktest / getDecayAnalysis），手动包装 useQuery/useMutation。
- `domains/factor/hooks/useFactor.ts:10`：`import { factorApi } from '../services/factorApi'`。
- **违反**：项目硬约束 "❌ 新增 services/xxxService.ts（除 apiClient.ts + wsService.ts）" + 用户记忆 "前端 service 层必须从手写 services 全量迁移到 orval 生成的 hooks"。
- **修复**：删除 `services/factorApi.ts`，在 `hooks/useFactor.ts` 中直接调用 `lianghuaQuantAPI.ts` 已生成的 `useEvaluateFactorApiV1FactorEvaluatePost` / `useBestFactorsApiV1FactorBestPost` 等 hook。

#### D2-D8 其他规范 ✅ PASS
- D2 业务代码在 domains/{x}/ 写入 ✅
- D3 features/ 目录无业务代码 ✅
- D4 未引入 MUI 5 / Emotion ✅
- D5 未创建 domains/{x}/pages/*.tsx ✅
- D6 lightweight-charts v5 API ✅（KLineChartEngine 使用 createSeriesMarkers + SeriesApi 原语）
- D7 orval hooks 用于 data-health ✅（RightPanel 使用 `useGetLineageApiV1DataHealthLineageAssetIdGet`、`useGetHealthSnapshotApiV1DataHealthHealthGet`）
- D8 骨架屏无白屏 ✅（DomainPanel Suspense fallback 使用 Skeleton）

### 4.5 妥协代码与向后兼容（E 类）

#### E1 ❌ V3/V5 双主题 = 向后兼容代码
- `ThemeProvider.tsx:23, 41`：`ThemeMode = 'v3-dark' | 'v5-dark' | 'light'`，`THEME_CYCLE = ['v3-dark', 'v5-dark']`。
- `theme.css:84-122, 186-225`：`[data-theme="v3"]` 段保留 V3 玻璃态、多色发光、品牌色完整定义；`:root` 段保留 `--quantum-*` / `--deep-*` 兼容别名。
- `TopBar.tsx:177`：`v{theme === 'v3-dark' ? '3.x' : '5.0'}` 双版本号显示。
- **违反**：用户记忆 "不写兼容层代码" + V5 基线 "统一 HSL 色彩系统"。
- **修复**：明确 V3 是否仍需保留。若 V5 是唯一目标主题，删除 `'v3-dark'` 枚举、删除 `[data-theme="v3"]` 段、删除 `--quantum-*`/`--deep-*` 别名、删除 toggleTheme 循环逻辑（保留 light↔dark 二态）。

#### E2 ❌ 多处占位桩与 Mock 数据
| 文件 | 行号 | 问题 |
|------|------|------|
| `domains/factor/components/FeatureContent.tsx` | 全文件 | 仅渲染 "个股关联资料（开发中）— {symbol}"，`@TODO` 桩 |
| `app/components/LeftSidebar.tsx` | MarketIndexCards | 硬编码静态指数 + "TODO: 接入真实 API" |
| `app/components/LeftSidebar.tsx` | NewsList | 硬编码 mock 新闻 + "TODO: 接入真实新闻数据源" |
| `domains/market-data/components/OrderBookPanel.tsx` | 421-495 | 新组件全 Mock：`generateMockTrades` / `generateMockBigOrders` / `generateMockPriceLevels` + "待 API 接入" |
| `domains/market-data/components/FeatureContent.tsx` | 39-68 | `TECH_SIGNALS` / `CAPITAL_FLOW` / `SECTOR_INFO` mock 常量 + "待后端 indicator.signals API" |
| `app/components/RightPanel.tsx:288` | — | Notes 段硬编码 `:28` 假时间戳 |
| `app/components/TopBar.tsx:232` | — | 硬编码 `12.38MB` 内存桩 |

- **违反**：用户记忆 "不写兼容层代码" + V5 基线 "无桩代码"。
- **修复**：OrderBookPanel/FeatureContent 若无对应 API，应渲染空态（EmptyState）或 Skeleton，而非 Mock 数据；LeftSidebar 的 MarketIndexCards/NewsList 同理。TopBar 内存值应连接已有的 system stats API 或删除该字段。

#### E3 ❌ 严重 — portfolio HoldingsTab/TradesTab 重复实现
- `domains/portfolio/components/FeatureContent.tsx`（1-754 行）与 `domains/portfolio/components/SmartContextPanel.tsx`（1-1142 行）**各自实现了 HoldingsTab + TradesTab**，逻辑大量重复（持仓表、成交表、pnlStats 前端计算）。
- **违反**：DRY 原则 + 用户记忆 "一次性综合修改，不重复" + 单文件 > 1000 行硬约束（SmartContextPanel 1142 行）。
- **修复**：抽取 `HoldingsTab` / `TradesTab` / `PnlTab` 为独立组件文件，由 FeatureContent 与 SmartContextPanel 共享导入。同时拆分超长文件。

#### E4 ⚠️ 死代码注释
- `domains/market-data/components/KLineChartArea.tsx:56`：`// const count = useKLineDataStore((s) => s.count);  // v3.6 弃用`。
- **修复**：直接删除该注释行。

#### E5 ⚠️ 空 catch 块
- `engine/KLineChartEngine.tsx` 多处 `catch {}` 静默吞错（见 Effect #5 主题切换、数据合并等）。
- **修复**：至少 `catch (e) { console.warn('[KLineChartEngine] xxx', e); }`，便于排查。

#### E6 ❌ K 线面板保留 V3 颜色体系
| 文件 | 行号 | V3 残留类名 |
|------|------|------------|
| `WatchlistPanel.tsx` | 154, 161, 175, 233, 293 | `bg-deep-space-2/60`, `text-quantum-blue-light`, `glow-blue`, `bg-quantum-blue/15`, `ring-quantum-blue`, `bg-white/5`, `bg-white/10` |
| `HoldingsPanel.tsx` | 65, 72, 106, 108 | `bg-deep-space-2/60`, `text-quantum-green`, `bg-quantum-green/10`, `hover:bg-white/5` |
| `KLineToolbar.tsx` | 148, 163 | `hover:bg-white/5`, `bg-deep-space/60` |
| `KLineDataActions.tsx` | 273 | `hover:border-quantum-blue/50`, `hover:text-quantum-blue-light`, `bg-deep-space/40` |
| `KLineChartContainer.tsx` | 397, 404 | `bg-deep-space-2/80`, `bg-deep-space-2/30`, `via-primary/60` |
| `KLineChartArea.tsx` | 186 | `text-quantum-blue-light` |
| `SmartContextPanel.tsx (factor)` | 380-384, 416 | 硬编码 hex `#166534`/`#991B1B`/`#22C55E`/`#EF4444`/`#86EFAC`/`#FCA5A5`/`#374151`/`#fff`/`#9CA3AF` |
| `SmartContextPanel.tsx (portfolio)` | 203, 1024, 1032, 1068, 1123 | `text-yellow-500`, `bg-yellow-500/10`, `border-yellow-500/20` |
| `RightPanel.tsx` | 363-369 | 硬编码 hex `#3B82F6`/`#F59E0B`/`#EF4444`/`#8B5CF6`/`#10B981`/`#6B7280` + DataSourceCard `#00CC66`/`#D4A017`/`#8B5CF6` |

- **用户上下文**：用户明确说 "只有 K 线面板没有重构" — 但 WatchlistPanel/HoldingsPanel/SmartContextPanel **不在 K 线面板范围内**，却仍保留 V3 颜色，属于遗漏。
- **修复**：
  - K 线面板内（KLineChartArea/Container/Toolbar/DataActions）：可暂保留，但应标注 "K 线面板待重构" 一次性 TODO 头注释，避免被误认为已完成；
  - 非 K 线面板（WatchlistPanel/HoldingsPanel/SmartContextPanel/RightPanel）：必须立即迁移到 V5 token。

---

## 5. 妥协代码与向后兼容问题专项

### 5.1 违规临时脚本 ❌ 必须删除

**`backend/_check_lineage.py`** 全文件 14 行：
```python
import sqlite3
conn = sqlite3.connect('data/quant_cache.db')  # 硬编码路径
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
print('Tables:', [r[0] for r in cur.fetchall()])  # print() 替代 logger
...
```

**违规点**：
1. `import sqlite3` 在 `backend/` 根目录（业务代码违规，虽然脚本不算业务代码，但放在 backend/ 根目录会被打包）
2. 5 处 `print()` 替代 logger（违反 `06-logging.md`）
3. 直接硬编码路径 `'data/quant_cache.db'`（违反 `07-security.md` "SQLite/DuckDB 文件路径从 config 获取，不硬编码"）
4. 脚本本身是临时调试代码，不应提交到仓库（违反 `10-diary.md` "禁止的反模式：创建临时 Python 脚本写日记再删除"）

**修复**：**直接删除该文件**。如需调试工具，应放到 `scripts/` 或 `tools/` 目录，并用 logger 替代 print。

### 5.2 后端妥协代码

| 位置 | 类型 | 内容 | 修复 |
|------|------|------|------|
| `broadcasters.py:43-44` | 显式向后兼容注释 | "v3.8 修复：转发 data['type'] 字段作为 WS 事件 type，而非硬编码 'progress'。向后兼容：data 中无 type 字段时默认 'progress'。" | 删除默认 'progress' 兼容，要求调用方必传 type |
| `kline.py:47-49` | v3.3 参数兼容 | "兼容 v3.3 count/limit 参数：count 优先，limit 兜底" `repo_count = count if count > 0 else (limit if limit > 0 else 0)` | 删除 limit 参数及兼容逻辑，统一用 count |
| `service_providers.py:421-428` | 死代码 stub | `register_service_providers()` 函数体只有 `pass` + 注释"保留作为未来需要 registry 统一管理的扩展点" | 直接删除 |
| `broadcasters.py:242-250` | 死代码 | `_verify_protocols()` 函数定义但未被任何地方调用 | 直接删除 |
| `async_service.py:411-422` + `factor_provider.py` `_detect_compute_engine` | 重复实现 | 因子引擎检测逻辑两份硬编码 `talib_factors` 集合 | 统一到一处（建议放 `domains/factor/` 的 FactorCalculator 元数据） |
| `service_providers.py:309-310` | 静默吞错误 | `except ImportError: pass` diskcache 未安装时静默降级，无日志 | 至少 `logger.info("diskcache 未安装，降级为仅 L1 内存缓存")` |
| `futu_repository.py:545-547` | 静默吞错误 | `is_futu_available()` 中 `except Exception: return False` 无日志 | `logger.debug("is_futu_available check failed: %s", e)` |

### 5.3 前端妥协代码

| 位置 | 类型 | 内容 | 修复 |
|------|------|------|------|
| `ThemeProvider.tsx:23, 41` | V3/V5 双主题兼容 | `ThemeMode = 'v3-dark' \| 'v5-dark' \| 'light'`，`THEME_CYCLE = ['v3-dark', 'v5-dark']` | 若 V5 是唯一目标，删除 v3-dark 枚举与 [data-theme="v3"] 段 |
| `theme.css:84-122, 186-225` | V3 主题段保留 | 完整 V3 玻璃态、多色发光、品牌色定义 | 同上 |
| `tailwind.config.ts:95-113` | V4 兼容别名 | `quantum.*` / `deep.*` 别名映射到 V5 琥珀 | 批量替换组件类名后删除别名 |
| `OrderBookPanel.tsx:421-495` | Mock 数据 | `generateMockTrades` / `generateMockBigOrders` / `generateMockPriceLevels` | 渲染 EmptyState 或 Skeleton |
| `LeftSidebar.tsx` MarketIndexCards/NewsList | Mock 数据 + TODO | 硬编码静态指数/新闻 + "TODO: 接入真实 API" | 渲染 EmptyState 或接入 API |
| `factor/components/FeatureContent.tsx` | 桩代码 | "个股关联资料（开发中）" `@TODO` | 渲染 EmptyState |
| `RightPanel.tsx:288` | 假数据 | Notes 段硬编码 `:28` 假时间戳 | 接入真实 Notes 数据 |
| `TopBar.tsx:232` | 假数据 | 硬编码 `12.38MB` 内存桩 | 接入 system stats API 或删除 |
| `portfolio/SmartContextPanel.tsx` 1142 行 | 超长文件 + 重复实现 | 与 FeatureContent.tsx 重复 HoldingsTab/TradesTab | 抽取共享组件，拆分文件 |
| `KLineChartArea.tsx:56` | 死注释 | `// const count = useKLineDataStore((s) => s.count);  // v3.6 弃用` | 删除 |

---

## 6. Bug 隐患与风险评估

### 6.1 后端 Bug 隐患

#### E1 数据库连接关闭 ✅ PASS
- `tracker.py:122-161,163-205,207-263,265-276` 全部用 `with self._connect() as conn`。
- `repositories.py` 全部用 with 或 try/finally。

#### E2 SQL 参数化 ✅ PASS
- `tracker.py:167-196`、`repositories.py` 全部用 `?` 占位符，未发现 f-string 拼接 SQL。

#### E3 线程安全 ⚠️ PARTIAL
- `tracker.py:102` `self._lock = threading.Lock()` ✅
- `observability/center.py:108` `self._lock` ✅
- `prefetch.py:63` `self._waiters_lock` ✅
- `async_service.py:158,161` `_tasks_lock` + `_running_keys_lock` ✅
- `futu_repository.py:105` `_fetch_lock_guard` ✅
- **❌ 风险点**：`applications/market_data/unified_service.py:44` `_LAST_LOG_TS: dict[str, float] = {}` 是**模块级共享字典，无锁保护**。`_should_log_info()` 在多线程下读写该字典有竞态。虽仅影响日志降级，但仍违反线程安全约束。
- **修复**：用 `threading.Lock` 保护，或改用 `cachetools.TTLCache`。

#### E4 异步边界 ❌ FAIL（系统性问题）
**全部 presentation 路由均为 `async def`，但内部直接调用同步阻塞 IO**：

| 路由 | 阻塞操作 | 阻塞时长 |
|------|---------|---------|
| `data_health.py:25-27` get_metrics | `infra.observability.get_all_metrics()` 同步 | 数十 ms |
| `data_health.py:46-52` get_alerts | `infra.observability.get_recent_alerts()` 同步 | 数十 ms |
| `data_health.py:55-95` get_lineage | `infra.lineage.get_lineage()` 同步 SQLite | 数十 ms |
| `data_health.py:98-109` get_impact | `infra.lineage.get_downstream_impact()` 同步 | 数十 ms |
| `data_health.py:165-174` get_health_snapshot | `infra.metrics_collector.get_snapshot()` 同步 | 数十 ms |
| `data_health.py:193-200` get_quality_events | 同步 | 数十 ms |
| `data_health.py:257-272` collect_metrics | `infra.metrics_collector.collect_all()` 同步 | 数十 ms |
| `data_health.py:275-288` get_dag_status | `infra.dag._queue.peek_all()` 同步 | 数十 ms |
| **`data_health.py:291-333` compute_factor** | **`infra.get_factor(timeout=60.0)` 同步阻塞最多 60 秒** | **最长 60s** |
| `factors.py:61,103,131,167` | `repo.get_kline()` 同步 futu/SQLite | 数百 ms |
| `factors.py:203-210` | `svc.submit()` 内部提交 ThreadPoolExecutor，但路由仍 async | - |
| `kline.py:56,93` | `unified_svc.fetch()` 同步 | 数百 ms |
| `kline.py:241-248` | `infra.get_kline(force_refresh=True)` 同步阻塞 | 数百 ms |

**规则 01-backend.md 明确**："futu-api / pandas / numpy 是同步库。路由层用 `async def`，仓储层用同步实现（FastAPI 自动线程池调度）" — **此规则本身有误**：FastAPI 对 `async def` 路由**不会**自动线程池调度，只有 `def` 路由才会。`async def` 中调同步 IO 会阻塞事件循环。

**风险等级**：🔴 高 — 单个 `compute_factor` 请求可阻塞整个事件循环 60 秒，期间所有其他请求被挂起。

**修复**：
1. 短期：将 `data_health.py`/`factors.py`/`kline.py` 中调用同步 IO 的路由改为 `def`（非 async），让 FastAPI 自动线程池调度。
2. 长期：仓储层提供 `async def get_kline_async()`，内部用 `asyncio.to_thread()` 包装同步实现。

#### E5 资源泄漏 ❌ FAIL
| 位置 | 问题 | 修复 |
|------|------|------|
| `async_service.py:146-148` | `self._executor = ThreadPoolExecutor(max_workers=1, ...)` — FactorAsyncService 无 shutdown 方法，进程退出时线程池未关闭 | 加 `shutdown()` 调 `self._executor.shutdown(wait=True)` |
| `container.py:405-411` | `shutdown()` 只关闭 `self._dag`，未关闭 `_quality/_cache/_lineage/_versioning/_observability/_metrics_collector/_alert_rules` | 加关闭所有引擎 |
| `tracker.py:100-106` | LineageTrackerImpl 持有 `_mem_conn`（`:memory:` 模式的 SQLite 连接），无 close 方法 | 加 `close()` 方法关闭 `_mem_conn` |
| `service_providers.py:281-326` | `get_data_infrastructure()` 用 `@lru_cache` 创建容器单例，但 `clear_service_caches()` 只清 lru_cache，不调用容器 shutdown | clear_service_caches 调用容器 shutdown |

### 6.2 前端 Bug 隐患

#### F1 useEffect 依赖缺失 ⚠️ WARN
- `KLineChartArea.tsx:127`：useEffect 内使用 `factorCalcTimerRef.current` 但依赖数组未包含。Ref 可变不需进依赖（lint 规则通常豁免），但若 ref 重置逻辑变更需注意。建议加 eslint-disable 注释明确意图。

#### F2 useEffect 清理 ✅ PASS
- KLineChartEngine、useKlineFetchWs 等 useEffect 均正确 return unsubscribe / clearTimeout。

#### F4 localStorage 迁移幂等 ✅ PASS
- `main.tsx:46-80` 使用 MIGRATION_KEY 锁，重复执行安全。

#### F5 React Query staleTime 不一致 ⚠️ WARN
| 场景 | staleTime | 来源 |
|------|-----------|------|
| 因子列表 | 5min | useFactor |
| 股票搜索 | 60s | search hook |
| health snapshot | 5s | RightPanel |
| lineage | 默认 | RightPanel |

- **修复**：在 `infrastructure/cache/queryClient.ts` 中按 queryKey 前缀统一配置默认 staleTime。

#### F6 ❌ 新发现 — FOUC 主题恢复 bug
- `index.html:22-23`：
```js
var theme = raw ? JSON.parse(raw) : 'dark';
if (theme !== 'light' && theme !== 'dark') theme = 'dark';
```
- ThemeProvider 实际存储的是 `'v3-dark'`/`'v5-dark'`/`'light'`（三主题），但 FOUC 脚本只识别 `'light'`/`'dark'` 二态。
- **当用户选择 V3 主题后刷新页面**：localStorage 中存 `"v3-dark"` → FOUC 脚本判定为非法值 → 回退为 `'dark'` → 首屏渲染为 V5 默认主题 → React hydrate 后 ThemeProvider 才应用 `data-theme="v3"` → **用户看到一次主题闪烁**。
- **修复**：FOUC 脚本同步识别三主题：
```js
var theme = raw ? JSON.parse(raw) : 'v5-dark';
if (['v3-dark','v5-dark','light'].indexOf(theme) === -1) theme = 'v5-dark';
var root = document.documentElement;
root.classList.remove('dark','light');
root.removeAttribute('data-theme');
if (theme === 'light') { root.classList.add('light'); }
else {
  root.classList.add('dark');
  root.setAttribute('data-theme', theme === 'v3-dark' ? 'v3' : 'v5');
}
```

#### F7 ⚠️ useKlineFetchWs 类型与 NaN 风险
- `useKlineFetchWs.ts:24`：`(msg as unknown as Record<string, unknown>) ?? {}` 双重类型转换丢失 WsMessage 泛型安全。
- `useKlineFetchWs.ts:38`：`const percent = (data.progress as number) * 100;` — 当 `data.progress` 为 undefined 时 `undefined * 100 = NaN`，会写入 `updateSystemProgress` 显示为 `NaN%`。
- **修复**：
```ts
const progress = typeof data.progress === 'number' ? data.progress : 0;
const percent = progress * 100;
```
并为 WsMessage 增加泛型 payload 类型，避免 unknown 强转。

---

## 7. 修复优先级矩阵

### 7.1 P0 阻塞合并（必须修复）

| 序号 | 问题 | 位置 | 影响 |
|------|------|------|------|
| P0-1 | 违规临时脚本 | `backend/_check_lineage.py` | 违反多项硬约束 |
| P0-2 | prefetch.py 13 处 f-string logger | `applications/market_data/prefetch.py` | 违反日志规范 |
| P0-3 | async 路由同步 IO 阻塞 | `data_health.py`/`factors.py`/`kline.py` | 事件循环阻塞最长 60s |
| P0-4 | presentation 直接 import infrastructure | `factors.py:21`/`kline.py:12` | 违反 DDD 分层 |
| P0-5 | 路由内 `import pandas` | `kline.py:118` | 明确违反禁令 |
| P0-6 | 路由访问 `svc._results` 私有属性 | `factors.py:260,266,298,334` | 封装破坏 |
| P0-7 | setter 反模式 | `prefetch.py:68-83`/`futu_repository.py:109-123` | 违反 DI 规范 |
| P0-8 | DAG 能力缺失 | B5/B6/B7 | 设计文档要求未实现 |
| P0-9 | FOUC 主题恢复 bug | `frontend/index.html:22-23` | V3 用户刷新必闪烁 |
| P0-10 | factorApi.ts 手写 service | `domains/factor/services/factorApi.ts` | 违反项目硬约束 |

### 7.2 P1 合并前修

| 序号 | 问题 | 位置 | 影响 |
|------|------|------|------|
| P1-1 | 市场配置硬编码 hex | AShareConfig.ts/HKStockConfig.ts/USStockConfig.ts | 主题切换 K 线涨跌色不变 |
| P1-2 | portfolio 重复实现 + 超长文件 | SmartContextPanel.tsx(1142行)/FeatureContent.tsx(754行) | DRY 违规 + 单文件 > 1000 行 |
| P1-3 | 非 K 线面板保留 V3 颜色 | WatchlistPanel/HoldingsPanel/SmartContextPanel/RightPanel | 重构遗漏 |
| P1-4 | OrderBookPanel/FeatureContent Mock 数据 | OrderBookPanel.tsx:421-495 | 应渲染空态/Skeleton |
| P1-5 | useKlineFetchWs NaN 风险 | useKlineFetchWs.ts:38 | 边界场景显示 NaN% |
| P1-6 | broadcasters.py 动态创建 logger | broadcasters.py:48-51 | 违反"模块独立 logger" |
| P1-7 | 路由 5+ 步业务逻辑 | factors.py:41-86/data_health.py:291-333 | 应抽到 application service |
| P1-8 | 死代码 stub | service_providers.py:421-428/broadcasters.py:242-250 | 死代码 |
| P1-9 | 因子引擎检测重复实现 | async_service.py:411-422 + factor_provider.py | DRY 违规 |
| P1-10 | 资源泄漏 | async_service.py:146-148/container.py:405-411/tracker.py:100-106 | 线程/连接泄漏 |

### 7.3 P2 后续迭代

| 序号 | 问题 | 位置 | 影响 |
|------|------|------|------|
| P2-1 | V3 主题整体移除 | ThemeProvider.tsx/theme.css/tailwind.config.ts | 需产品决策 |
| P2-2 | 颜色变量化收尾 | TopBar.tsx:208-263/KLineChartEngine.tsx:412,704/TimeShareAdapter.ts:33-35 | 一致性优化 |
| P2-3 | data_infrastructure 持有 application 服务 | container.py:89-225 | 双向依赖 |
| P2-4 | 路由访问 infra 私有属性 | data_health.py:280,282,287 | 封装破坏 |
| P2-5 | 魔法数字硬编码 | data_health.py:183/prefetch.py:49/futu_repository.py:240,364 | 可维护性 |
| P2-6 | 命名规范 | observability/center.py:110 | PEP 8 |
| P2-7 | 血缘 processing_steps 无真实耗时 | async_service.py:382-397 | 失去瓶颈分析能力 |

### 7.4 P3 低优

| 序号 | 问题 | 位置 | 影响 |
|------|------|------|------|
| P3-1 | 死注释 | KLineChartArea.tsx:56 | 代码整洁度 |
| P3-2 | 空 catch 块 | KLineChartEngine.tsx 多处 | 排查难度 |
| P3-3 | React Query staleTime 不一致 | 多处 | 认知负担 |
| P3-4 | useEffect 依赖注释 | KLineChartArea.tsx:127 | 代码可读性 |
| P3-5 | assert 做运行时检查 | async_service.py:441 | -O 模式失效 |
| P3-6 | infrastructure 访问外部库私有方法 | futu_repository.py:364 | 封装破坏 |
| P3-7 | unified_service.py 重复 import | unified_service.py:49 | 代码整洁度 |
| P3-8 | container.py 日志条件不一致 | container.py:145,248 | 日志误导 |

---

## 8. 建议的修复执行顺序

### 阶段 1：删除与清理（无风险，立即执行）

1. 删除 `backend/_check_lineage.py`
2. 删除 `service_providers.py:421-428` register_service_providers 死代码
3. 删除 `broadcasters.py:242-250` _verify_protocols 死代码
4. 删除 `KLineChartArea.tsx:56` 死注释
5. 删除 `unified_service.py:49` 重复 import

### 阶段 2：日志规范修复（机械替换）

1. 修复 `prefetch.py` 13 处 f-string logger → `%` 占位符
2. 修复 `repositories.py:469-472` 1 处
3. 修复 `broadcasters.py:48-51` 模块顶部声明 logger + 改 `%` 占位符

### 阶段 3：分层与依赖修复（架构性）

1. `factors.py:21`/`kline.py:12` presentation 改 import Protocol
2. `kline.py:118` 删除路由内 `import pandas`，上提到模块顶部
3. `factors.py:260,266,298,334` FactorAsyncService 暴露公共方法替代 `_results` 私有访问
4. `prefetch.py:68-83`/`futu_repository.py:109-123` 改构造函数注入替代 setter
5. `data_health.py:20-21,157`/`factors.py:258-263` 函数内 import 上提到模块顶部

### 阶段 4：异步边界修复（性能关键）

1. 将 `data_health.py`/`factors.py`/`kline.py` 中调用同步 IO 的路由改为 `def`（非 async）
2. 或在路由内用 `await asyncio.to_thread(infra.get_factor, ...)` 包装同步调用

### 阶段 5：前端 P0 修复

1. `frontend/index.html` FOUC 脚本支持三主题识别
2. 删除 `domains/factor/services/factorApi.ts`，`hooks/useFactor.ts` 改用 orval hooks

### 阶段 6：前端主题统一

1. `AShareConfig.ts`/`HKStockConfig.ts`/`USStockConfig.ts` hex 改为 readCssVar
2. 非 K 线面板（WatchlistPanel/HoldingsPanel/SmartContextPanel/RightPanel）V3 颜色类名迁移到 V5 token
3. `TopBar.tsx:208-263,483-491` 硬编码颜色改为 HSL 变量
4. `KLineChartEngine.tsx:412,704`/`TimeShareAdapter.ts:33-35` 琥珀色改为 readCssVar

### 阶段 7：DAG 能力补齐（与设计文档对齐）

1. 核对 `data_infrastructure/dag/providers/factor_definition.py` 是否存在
2. 核对 `data_infrastructure/pipelines/stream_batch.py` 是否存在
3. 若不存在，按设计文档 §5.3/§5.4 实现 @factor_definition + StreamBatchEngine
4. 在 `kline` 表和 `factor_results` 表加 `version INTEGER DEFAULT 0` 列

### 阶段 8：Mock 数据清理

1. `OrderBookPanel.tsx:421-495` Mock 改为 EmptyState/Skeleton
2. `LeftSidebar.tsx` MarketIndexCards/NewsList 改为 EmptyState 或接入 API
3. `factor/components/FeatureContent.tsx` 桩代码改为 EmptyState
4. `RightPanel.tsx:288`/`TopBar.tsx:232` 假数据接入真实 API 或删除

### 阶段 9：portfolio 重构

1. 抽取 `HoldingsTab`/`TradesTab`/`PnlTab` 为独立组件文件
2. `FeatureContent.tsx` 与 `SmartContextPanel.tsx` 共享导入
3. 拆分 SmartContextPanel.tsx（1142 行）至 < 1000 行

### 阶段 10：资源泄漏与线程安全

1. `async_service.py` 加 `shutdown()` 关闭 ThreadPoolExecutor
2. `container.py:405-411` shutdown() 关闭所有引擎
3. `tracker.py:100-106` 加 `close()` 方法关闭 `_mem_conn`
4. `unified_service.py:44` `_LAST_LOG_TS` 加锁保护

---

## 9. 附录：未审查文件清单

以下文件在本次审查范围外，建议后续补充审查：

### 9.1 后端未审查

| 文件 | 原因 | 建议优先级 |
|------|------|----------|
| `backend/data_infrastructure/dag/engine.py`（DAGEngineImpl 实现） | 未在 git 未提交清单 | 高 — 验证 B2/B3 |
| `backend/data_infrastructure/assets/base.py`（DataAsset 定义） | 未在 git 未提交清单 | 高 — 验证 B1 |
| `backend/data_infrastructure/dag/providers/factor_provider.py` | 未在 git 未提交清单 | 高 — 验证 D3 重复实现 |
| `backend/data_infrastructure/dag/providers/factor_definition.py` | 设计文档声称已实现 | 高 — 验证 B6 |
| `backend/data_infrastructure/pipelines/stream_batch.py` | 设计文档声称已实现 | 高 — 验证 B7 |
| `backend/data_infrastructure/versioning/manager.py` | 未在 git 未提交清单 | 中 — 验证 B5 |
| `backend/data_infrastructure/observability/alert_rules.py` | 未在 git 未提交清单 | 中 |
| `backend/data_infrastructure/observability/metrics_collector.py` | 未在 git 未提交清单 | 中 |

### 9.2 前端未审查

| 文件 | 原因 | 建议优先级 |
|------|------|----------|
| `frontend/src/shared/hooks/useWsQuerySync.ts` | 未在 git 未提交清单 | 中 — WebSocket 重连验证 |
| `frontend/src/infrastructure/cache/queryClient.ts` | 未在 git 未提交清单 | 中 — staleTime 统一配置 |
| `frontend/src/domains/market-data/engine/registry.ts` | 未在 git 未提交清单 | 中 — K 线 19 指标颜色主题化 |
| `frontend/src/shared/services/wsService.ts` | 未在 git 未提交清单 | 低 |

### 9.3 文档同步问题

执行验收文档 v3.0 §5.3/§5.4 声称"声明式因子定义 + 流批一体"已落地（114 新增测试），但本次审查的 git 未提交文件中**未见对应实现代码**。两种可能：
- (a) 实现在已提交分支，本次未提交部分仅含微调
- (b) 验收文档与代码不同步

**建议**：核对 `backend/data_infrastructure/dag/providers/factor_definition.py`、`backend/data_infrastructure/pipelines/stream_batch.py` 是否存在，若不存在则验收文档存在虚假陈述，需更新文档。

---

## 10. 审查结论

本次 git 未提交的 70+ 个文件中，**前端股票代码单一数据源重构（B 类）执行彻底**，是本次重构最干净的部分，符合用户"一次性综合修改"的偏好。但存在以下系统性问题：

1. **DAG 系统设计能力与代码实现不同步**：B5（version 加列）、B6（@factor_definition）、B7（StreamBatchEngine）三项设计文档明确要求的能力未在未提交代码中体现，需核对是否在已提交分支。
2. **后端分层与异步边界存在系统性违规**：presentation 直接 import infrastructure、async 路由同步阻塞 IO 是合并阻塞项。
3. **前端主题统一未完成**：V3/V5 双主题并存、市场配置硬编码 hex、非 K 线面板保留 V3 颜色类名，违背"统一 HSL 色彩系统"基线。
4. **妥协代码与 Mock 数据散落**：从 `backend/_check_lineage.py` 违规脚本到前端 OrderBookPanel Mock 数据，多处显式向后兼容代码违反"不写兼容层"约束。
5. **资源泄漏与线程安全风险**：FactorAsyncService 线程池无 shutdown、LineageTracker 内存连接无 close、unified_service 共享字典无锁保护。

**建议**：按 §8 修复执行顺序分 10 阶段处理，**阶段 1-5 必须在合并前完成**，阶段 6-10 可在合并后迭代。完成阶段 1-5 后，本审查报告所列 P0 阻塞项可全部清除，达到可合并状态。

---

> **审查报告版本**：V1.0
> **审查执行**：基于 git 未提交文件 + 设计文档基线对照
> **下次审查建议**：完成 P0/P1 修复后，重新执行 arch-audit + consistency-check + openapi-sync 三项 skill 验证。
