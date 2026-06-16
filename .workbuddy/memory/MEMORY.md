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
