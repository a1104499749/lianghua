---
alwaysApply: true
---

# lianghua 项目总览

依据文档：
- [docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md)（942 行）
- [docs/API架构升级/前端DDD架构与各领域设计-v2.md](../../docs/API架构升级/前端DDD架构与各领域设计-v2.md)
- [docs/ui/10_UI线框设计_SmartWorkspace_v3.md](../../docs/ui/10_UI线框设计_SmartWorkspace_v3.md)
- [docs/ui/10_渲染架构设计_SmartWorkspace_v3.md](../../docs/ui/10_渲染架构设计_SmartWorkspace_v3.md)

## 项目目标

本地化部署的个人量化研究工具。**单租户、无账号、无 RBAC、不做微服务/集群/套利/移动端**。技术栈与 8 大功能严格按 v2 文档与 requirements.txt。

## 8 个后端 contexts（v2 §2.2 ADR-004 + v2.7 新增 report）

- `domains/market_data/` — K线 / 实时行情 / 复权 / 多周期
- `domains/factor/` — 因子库 / 计算 / 评价 / 组合
- `domains/strategy/` — 策略编辑 / 信号生成
- `domains/backtest/` — 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点
- `domains/portfolio/` — 模拟下单 / 撮合 / 订单 / 持仓 / 资金（v1 缺，v2 新增）
- `domains/alert/` — 规则匹配 / 通知 / 异常
- `domains/risk/` — 止损 / 止盈 / 集中度 / 回撤 / 夏普（v1 塞进 strategy，v2 独立）
- `domains/report/` — PnL / 持仓 / 交易 / HTML 报告（v2.7 从 backtest 独立）

## 11 个 application services（v2 §3 + v2.7/v3.0 增量）

`applications/{x}/services.py` 编排跨领域业务（满足 ADR-005 三准则之一即用）：

- `market_data/` — K 线查询 / 保存 / 摘要 / futu-api 回源
- `factor/` — 因子评价 / 分层回测 / LLM 命名
- `strategy/` — 策略信号生成 / 单策略回测
- `backtest/` — 回测执行 / 多策略对比
- `portfolio/` — 模拟下单 / 撮合 / 持仓
- `alert/` — 告警规则 / 异常检测
- `risk/` — 风控配置 / 开仓出场检查
- `report/` — 报告生成 / 导出
- `signal/` — 信号组合引擎 / 因子评分 / 相关性分析
- `kline/` — K 线 BFF 聚合（跨域 markers）
- `meta/` — 元数据 / 健康检查

## 8 个前端领域（v1.0 §1.1，与后端 1:1 镜像）

`frontend/src/domains/{market-data,factor,strategy,backtest,portfolio,monitor,report,risk}/`

## V3 SmartWorkspace 视觉栈（无向后兼容）

V3 在 V2 业务架构（8 领域）不变前提下，**完全替换** V2 视觉栈（MUI 5）为 SmartWorkspace 视觉栈。**V2 与 V3 不共存**。

- 详见 [docs/ui/10_UI线框设计_SmartWorkspace_v3.md](../../docs/ui/10_UI线框设计_SmartWorkspace_v3.md) 与 [docs/ui/10_渲染架构设计_SmartWorkspace_v3.md](../../docs/ui/10_渲染架构设计_SmartWorkspace_v3.md)
- 组件：`shared/components/{ui,quantum,kline}/` —— shadcn/ui (Radix UI) + Tailwind CSS + 量子渐变/光晕/玻璃态
- K 线渲染：**Lightweight Charts v5**
- 面板分栏：**react-resizable-panels v4**（API: `Group`/`Separator`/`orientation`）
- 路由：URL 作为 `currentDomain` 单一数据源（AppLayout 通过 `useLocation` 解析，无 Page 协调器）
- 注册表：`featureContentRegistry.ts` + `smartContextRegistry.ts`（8 领域 lazy 加载）
- 规范：[.trae/rules/02-frontend-react.md](./02-frontend-react.md)
- **兼容策略**：❌ V2 (MUI 5) 已完全废除，禁止再引入；所有页面统一 V3

## 5 条硬约束

1. **API 路径必须是 `/api/v1/*`**（v2 §2.1）
2. **依赖注入必须用 FastAPI Depends + Protocol**（v2 §2.2 ADR-006，不用 `set_xxx_deps` setter）
3. **业务逻辑必须落 `domains/{x}/`**，禁止 `core/` `strategies/` `factors/` `risk/` `alerts/` 等 v1 目录
4. **跨领域必须用 application service 编排**（v2 §2.2 ADR-005），domain service 不可跨领域直接调用
5. **前端业务必须放 `domains/{x}/`**，禁止 `features/{x}/`（v1 风格）

## 严禁事项

- ❌ 新增 Flask 兼容层 / `from backend.web.app import`（v2 文档明确禁止）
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
- ❌ Pydantic v1 语法（`@validator` / `.dict()` / `class Config`）— 用 v2 风格（`@field_validator` / `model_dump` / `ConfigDict`）
- ❌ 前端引入 V2 视觉栈（MUI 5 / Emotion）— V3 已完全替换
- ❌ 创建 `domains/{x}/pages/*.tsx`（V3 不用 Page 协调器，URL 直接驱动 currentDomain）
- ❌ 使用 react-resizable-panels v2/v3 API（必须用 v4：`Group`/`Separator`/`orientation`）
- ❌ 使用 lightweight-charts v4 API（必须用 v5）
- ❌ 在 `useGlobalStore` 塞业务状态（业务状态落 `domains/{x}/store/`）
- ❌ 调用 `strategy.backtest()`（BaseStrategy 无此方法，v2.7 已修复，回测由 BacktestEngine 编排）
- ❌ 因子算法重复造轮子（TA-Lib 已有的指标必须用 TA-Lib，详见 01-backend-python.md §11）

## v2.7 增量

- **futu-api 接入**：`infrastructure/market_data/futu_repository.py` 包装 FutuClient 为 IMarketDataRepository 实现，缓存优先 + futu-api 回源
- **多组合分组**：`frontend/src/domains/portfolio/store/usePortfolioGroupStore.ts` 管理多组合，自选股 = 当前激活组合 + 持仓股合并
- **L1 因子 TA-Lib 迁移**：49 个因子中可映射的（RSI/MACD/BBANDS/ATR/KDJ/SMA/STDDEV/EMA）改为 TA-Lib 主实现 + 手写 fallback
- **回测引擎 T+1/T+0**：日线 T+1（信号次日成交），1min T+0（信号当根 K 线成交），按 kline_type 自动选择

## 速查命令（发现任一即 fail）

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
