---
alwaysApply: true
---

# lianghua 项目总览

依据文档：[docs/API架构升级/后端DDD重构迁移计划-v2.md](../../docs/API架构升级/后端DDD重构迁移计划-v2.md)（942 行）与 [docs/API架构升级/前端DDD架构与各领域设计-v1.md](../../docs/API架构升级/前端DDD架构与各领域设计-v1.md)（1366 行）。

## 项目目标

本地化部署的个人量化研究工具。**单租户、无账号、无 RBAC、不做微服务/集群/套利/移动端**。技术栈与 8 大功能严格按 v2 文档与 requirements.txt。

## 7 个后端 contexts（v2 §2.2 ADR-004）

- `domains/market_data/` — K线 / 实时行情 / 复权 / 多周期
- `domains/factor/` — 因子库 / 计算 / 评价 / 组合
- `domains/strategy/` — 策略编辑 / 信号生成
- `domains/backtest/` — 回测 / 优化 / 基准 / 蒙特卡洛 / 滑点
- `domains/portfolio/` — 模拟下单 / 撮合 / 订单 / 持仓 / 资金（v1 缺，v2 新增）
- `domains/alert/` — 规则匹配 / 通知 / 异常
- `domains/risk/` — 止损 / 止盈 / 集中度 / 回撤 / 夏普（v1 塞进 strategy，v2 独立）

## 7 个 application services（v2 §3）

`applications/{x}/services.py` 编排跨领域业务（满足 ADR-005 三准则之一即用）。

## 8 个前端领域（v1.0 §1.1，与后端 1:1 镜像）

`frontend/src/domains/{market-data,factor,strategy,backtest,portfolio,monitor,report,risk}/`

## V3 视觉栈（Quant Terminal Pro 阶段新增）

V2.5+ 在 V2 业务架构（8 领域）不变前提下，引入 Quant Terminal Pro 视觉栈：

- 详见 [docs/ui/06_UI设计方案_Quant_Terminal_Pro.md](../../docs/ui/06_UI设计方案_Quant_Terminal_Pro.md) 与 [docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md](../../docs/ui/07_渲染架构设计_Quant_Terminal_Pro.md)
- 组件：`shared/components/{ui,quantum}/` —— shadcn/ui (Radix UI) + Tailwind CSS + 量子渐变/光晕/玻璃态
- 规范：[.trae/rules/02-frontend-react.md §0/§7](./02-frontend-react.md)
- 兼容策略：V2 (MUI 5) 与 V3 (Tailwind + shadcn) **可共存**；新页面统一 V3，旧页面**不强制迁移**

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
