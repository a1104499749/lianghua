# 项目长期记忆

## 项目基本信息
- **项目名**: `lianghua`（禁止用"梁华"指代）
- **全称**: lianghua 量化分析系统
- **入口**: `start.py` → FastAPI + uvicorn (端口 5023)
- **启动**: `start.bat`（自动用 .venv Python）或 `py -3.13 start.py --dev`
- **Python**: >= 3.13（唯一硬性前置，start.py 漏斗式自检+自动安装）
- **数据库**: `data/quant_cache.db` (SQLite)

## 技术栈
- **后端**: Python FastAPI + SQLite + pandas/numpy/scipy + DuckDB(可选) + vectorbt(可选)
- **前端**: React 18 + TypeScript 5 + Vite 5 + MUI 5 + TanStack Query + Zustand + Tailwind CSS
- **前端目录**: `frontend/`（pnpm 管理，构建输出到 `backend/web/static/react/`）
- **K线图表**: TradingView Lightweight Charts v5
- **富途API**: `futu_api` 包，需在运行 Python 环境中安装

## 项目结构 (v2 DDD 架构，2026-06-15 重构)
- `backend/` — FastAPI 后端，DDD 分层 (web/api/core/domains/infrastructure/shared)
- `frontend/` — React 前端，DDD 分层 (app/domains/shared/infrastructure)
- `data/` — 数据库、PDF 交割单等
- `scripts/` — 工具脚本
- `docs/` — 设计文档
- `.venv/` — Python 虚拟环境 (Python 3.13.12)

## 技术指标
- **17个**: MA/EMA/BOLL/SAR/VWAP(叠加) + MACD/RSI/KDJ/ATR/OBV/WR/CCI/DMI/BIAS/TRIX/DMA/ROC(独立)

## 开发路线图
- **Phase 1** ✅ A股回测规则
- **Phase 2** ✅ 风控模块 (risk/ 目录)
- **Phase 3** ✅ 因子框架 (factors/ 目录，29因子)
- **Phase 4** ✅ 基本面数据
- **Phase 5** 🟢 自动报告

## 因子系统架构 (2026-06-14 定版)
- **29因子**: A价格动量(8)+B K线形态(5)+C成交量(5)+D波动率(4)+E技术指标(5)+F资金流(2)
- **表达式引擎策略**: Phase A Python类(当前) → Phase B TypeScript表达式引擎(未来)
- **核心文档**: `docs/因子系统-架构与边界.md` + `实操规则手册.md` + `项目落地实操指南.md` + `消费端UI设计规范.md`

## 统一架构 v2.0 (2026-06-14)
- **主干文档**: `docs/信号预警与统计分析统一架构设计-v2.0.md`
- **五层架构**: Data → Expression Engine → Factor Pipeline → Event Detector → Consumer
- **60预置因子 + 30基础算子**
- **Factor Store 四维索引**: (code, factor_id, time_key, params_hash)

## 数据流
- **三层缓存**: L1前端内存 → L2 SQLite → L3 富途 OpenD API
- **WebSocket推送**: 进度/回测结果/预警通知

## 交易记录模块
- **数据源**: `data/BalanceStatement/` PDF交割单
- **处理**: `process_pdf_statement.py`，JSON+SQLite双写
- **同步**: `python data/BalanceStatement/process_pdf_statement.py --sync`

## 关键注意
- 股票搜索完全依赖富途API，不写死股票列表
- `start.py` 漏斗式自检: 当前Python够→.venv切换→系统扫描→自动下载安装Python 3.13→创建.venv
- `start.bat` 优先使用 .venv/Scripts/python.exe
- 前端 `node_modules` 符号链接可能因 pnpm 异常中断而损坏，`pnpm install --force` 可修复

## K线中枢设计（2026-06-17 新增）

- **设计文档**: `docs/K线中枢/K线面板优化设计文档-v1.1.md`（V1.1 版本，已修复架构规范性问题）
- **审阅报告**: `docs/K线中枢/K线面板优化设计文档-v1.0-审阅报告.md`
- **核心功能**: K 线中枢定位（缠论走势级别递归体系）
- **后端架构**: 第 8 个领域 `domains/chanlun/`（Entities/Services/Repositories）
- **前端架构**: 基于现有 V3 代码（`KLineChartEngine.tsx`、`KLineChartContainer.tsx`）
- **关键技术**: LWC v5 Primitive（ZhongshuPrimitive）、FastAPI Depends + Protocol、Pydantic v2
- **API 端点**: `POST /api/v1/chanlun/analyze`、`GET /api/v1/chanlun/result/{code}`
- **WebSocket**: `chanlun_update` 消息（增量更新）
- **规范依据**: `.trae/rules/00-project-overview.md`、`01-backend-python.md`、`02-frontend-react.md`、`03-api-design.md`

## 文档编写规范（2026-06-17 新增）

### 标杆文档标准
- **指导思想**：以 `docs/项目目标/项目目标-个人量化到底要什么V1.1.md` 为指导思想
- **架构基准**：严格遵循 `.trae/rules` 项目边界
- **技术栈**：不脱离当前项目技术栈（Lightweight Charts v5、React 18、FastAPI、SQLite）
- **内容要求**：只写功能有哪些、如何实现、主流行业怎么做、当前项目怎么做、用户视角怎么看
- **禁止内容**：历史包袱、辩论记录、无效信息

### 文档结构模板
```
§1. 文档定位与阅读指南 — 为什么需要这份文档？文档结构？
§2. 功能清单 — 核心功能+高级功能+用户操作流
§3. 技术架构 — 前端分层+后端分层+数据流
§4. 主流行业实践 — 对标TradingView/富途/同花顺
§5. 当前项目实现 — 现状+重构方案
§6. 用户视角 — 典型使用场景+FAQ
§7. 开发路线图 — 分阶段实施计划
§8. 附录 — 技术细节（TA-Lib fallback等）
```

### 多AI辩论验证流程
当需要验证设计方案时，使用三个角色进行辩论：
1. **全栈开发专家**：关注技术实现、代码分层、规范遵循
2. **市场调研专家**：关注用户视角、行业对标、产品落地
3. **交易分析专家**：关注量化专业性、因子评价、交易决策

**注意**：辩论过程只在对话中呈现，最终输出文档必须是干净的标杆文档（没有废话和辩论相关记录）。
