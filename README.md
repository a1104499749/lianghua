# lianghua 量化分析系统

> 基于富途 OpenAPI + FastAPI + orval 的模块化量化分析平台（v2.0）
> Flask → FastAPI 全量迁移完成 · 无向后兼容代码 · 标准 orval 架构

## 项目特性

- **策略可插拔**: 继承 `BaseStrategy`，注册即用
- **多策略回测**: MA / MACD / RSI 三大基础策略 + 参数优化
- **多周期共振**: 1分/3分/5分/15分/30分/1时/日K/周K 联合分析
- **异常检测**: 成交量、价格、资金流多维异常识别
- **行业联动**: 龙头/跟随判断、板块放量对比
- **因子系统**: 多因子计算、因子库管理、因子评价（胜率/收益）
- **风险管理**: 仓位管理、风险指标监控、止损止盈
- **预警系统**: 自定义规则、实时推送、冷却机制
- **结果持久化**: 回测/优化结果自动保存 SQLite + DuckDB 分析
- **Web 实时更新**: WebSocket 推送分析进度和结果
- **PnL 报告**: quantstats 量化绩效归因（v2.1+）

## 快速启动

### 前置条件

| 组件 | 版本 | 说明 |
|------|------|------|
| Python | 3.13+（已测试 3.13.12） | 3.10+ 可运行 |
| Node.js | 18+ | 开发模式需要 |
| pnpm | 9+ | 包管理 |
| 富途 OpenD | - | 行情数据源（需登录运行） |

### 一键启动

```bash
# 首次运行自动创建 venv + 安装依赖
python start.py

# 开发模式（FastAPI + Vite 热更新）
python start.py --dev
```

启动后访问：
- **React UI**: http://127.0.0.1:5023
- **Swagger UI**: http://127.0.0.1:5023/docs
- **OpenAPI**: http://127.0.0.1:5023/openapi.json

> 自动化流程：检测 venv → 创建 `.venv` → 安装 Python 依赖 → 安装前端依赖（开发模式）→ 启动 FastAPI + Vite

### 其他命令

| 命令 | 说明 |
|------|------|
| `python start.py --port 8080` | 自定义端口 |
| `python start.py --setup` | 强制重新安装依赖 |
| `start.bat` | Windows 双击启动 |
| `python scripts/clean_pycache_legacy.py 3.11` | 清理历史 Python 版本的 .pyc 缓存 |

## 技术栈

### 后端（Python 3.13）

| 类别 | 组件 | 用途 |
|------|------|------|
| Web 框架 | FastAPI 0.100+ | HTTP + WebSocket |
| 数据验证 | Pydantic v2 | Schema / OpenAPI 自动生成 |
| 异步运行时 | Uvicorn | ASGI 服务器 |
| 数据库 | SQLite + DuckDB | 事务 + 分析双库 |
| 回测 | vectorbt | 研究阶段参数扫描 |
| 报告 | quantstats | PnL / 风险归因 |
| 指标 | TA-Lib + pandas-ta | 技术指标（双引擎） |
| 重试 | tenacity | 富途 API 重试 |
| 缓存 | diskcache | K线/因子本地加速 |
| 日志 | loguru | 结构化日志 |
| 配置 | python-dotenv | .env 加载 |
| 调度 | APScheduler | 定时任务 |
| 行情 | futu-api | 富途 OpenAPI |

### 前端（Node.js 18+ / pnpm 9+）

| 类别 | 组件 | 用途 |
|------|------|------|
| 框架 | React 18 + TypeScript 5.5 | UI |
| 构建 | Vite 5 | 开发/构建 |
| 组件库 | MUI 5 + Emotion | UI 组件 |
| 状态 | Zustand 5 | 客户端状态 |
| 数据 | React Query 5 | 服务端状态 |
| 图表 | Chart.js + Lightweight Charts | K线/数据可视化 |
| 代码生成 | orval 8.17 | OpenAPI → React Query Hooks |
| Lint/Format | Biome 2.5 | Lint + Format |

### 工具链

| 组件 | 用途 |
|------|------|
| vulture | 死代码检测（CI） |
| pytest + pytest-asyncio | 单元/集成测试 |
| httpx | FastAPI TestClient 底层 |
| GitHub Actions | CI 自动化 |

## 架构

```
lianghua/
├── backend/
│   ├── config.py                  # 全局配置
│   ├── core/                      # 核心引擎层（15 个文件）
│   │   ├── data_cache.py          # SQLite 数据缓存
│   │   ├── duckdb_analytics.py    # DuckDB 分析引擎
│   │   ├── futu_client.py         # 富途 API 客户端
│   │   ├── backtest_engine.py     # 通用回测引擎
│   │   ├── multi_period.py        # 多周期联合分析
│   │   ├── evaluation.py          # 因子评价
│   │   ├── event_engine.py        # 事件引擎
│   │   ├── market_rules.py        # 市场规则
│   │   ├── minute_aggregator.py   # 分钟聚合
│   │   ├── scheduler.py           # APScheduler
│   │   ├── services.py            # 核心服务
│   │   ├── stats_algorithms.py    # 统计算法
│   │   ├── virtual_bar.py         # 虚拟 K 线
│   │   └── cache_monitor.py       # 缓存监控
│   ├── strategies/                # 策略层（6 个文件）
│   │   ├── base.py                # 策略基类
│   │   ├── registry.py            # 策略注册中心
│   │   ├── ma_strategy.py         # 均线策略
│   │   ├── macd_strategy.py       # MACD 策略
│   │   ├── rsi_strategy.py        # RSI 策略
│   │   └── strategy_optimizer.py  # 参数优化器
│   ├── detectors/                 # 异常检测层（2 个文件）
│   │   ├── anomaly_detector.py    # 多维异常
│   │   └── industry_analyzer.py   # 行业联动
│   ├── factors/                   # 因子系统层（2 个文件）
│   │   ├── factor_lib.py          # 因子库
│   │   └── technical.py           # 技术因子
│   ├── risk/                      # 风险管理层（7 个文件）
│   │   ├── risk_manager.py        # 风险管理器
│   │   ├── concentration.py       # 集中度
│   │   ├── drawdown_control.py    # 回撤控制
│   │   ├── metrics.py             # 风险指标
│   │   ├── position_sizer.py      # 仓位管理
│   │   ├── stop_loss.py           # 止损
│   │   └── take_profit.py         # 止盈
│   ├── alerts/                    # 预警系统层（3 个文件）
│   │   ├── alert_engine.py        # 预警引擎
│   │   ├── alert_evaluator.py     # 规则评估
│   │   └── alert_notifier.py      # 通知器
│   ├── research/                  # 研究工具（1 个文件）
│   │   └── vectorbt_screener.py   # 向量化筛选
│   ├── tests/                     # 业务单元测试（1 个文件）
│   │   └── test_stats_algorithms.py
│   └── web/                       # Web 服务层
│       ├── main.py                # FastAPI 应用入口
│       ├── ws.py                  # WebSocket 路由
│       ├── api/                   # 15 个 API 路由模块
│       ├── frontend/              # React 前端
│       ├── _deprecated/           # 历史归档
│       │   └── static_legacy/     # Flask 时代静态资源
│       └── static/                # 静态资源（仅 react/）
├── data/                          # 运行时数据（gitignore）
├── docs/                          # 项目文档
│   ├── API架构升级/               # v2.0 升级文档
│   │   ├── API升级总结-v2.0.md
│   │   ├── 项目结构清理报告-v1.md
│   │   ├── 开发流程注意事项-v1.md
│   │   └── 商业化量化平台现状与路线图-v1.md
│   ├── api-inventory.md           # 123 端点清单
│   ├── conversation-log.md        # AI 对话日志
│   └── ui/                        # UI 设计文档
├── scripts/                       # 工具脚本
│   ├── export_openapi.py          # OpenAPI 导出
│   ├── smoke_test.py              # API 冒烟测试
│   ├── verify_legacy_9.py         # 9 端点验证
│   ├── smoke_legacy_9.py          # 9 端点冒烟
│   └── clean_pycache_legacy.py    # 清理历史 pyc
├── tests/                         # FastAPI 集成测试（31 个文件）
│   ├── conftest.py                # pytest 全局 fixtures
│   ├── test_api_*.py              # 17 个 API 模块测试
│   └── test_*.py                  # 14 个核心层单元测试
├── .github/workflows/ci.yml       # GitHub Actions CI
├── .vulture.toml                  # vulture 死代码检测配置
├── .biome.json                    # Biome Lint/Format 配置
├── biome.json
├── .gitignore                     # Git 忽略规则
├── orval.config.ts                # OpenAPI 代码生成配置
├── start.py                       # 统一启动入口
└── requirements.txt               # Python 依赖（21 个）
```

## 策略开发

```python
# backend/strategies/my_strategy.py
from strategies.base import BaseStrategy

class MyStrategy(BaseStrategy):
    name = "my_strategy"
    description = "自定义策略"

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        df['signal'] = 0
        # 实现信号逻辑
        return df

    def default_params(self) -> dict:
        return {"threshold": 0.05}

# 自动注册（import 时即生效）
from strategies.registry import strategy_registry
strategy_registry.register(MyStrategy)
```

## API 开发

```python
# backend/web/api/my_module.py
from fastapi import APIRouter, Query
from pydantic import BaseModel

router = APIRouter(prefix="/mymodule", tags=["mymodule"])

class MyResponse(BaseModel):
    field: str

@router.get("/list", summary="我的列表")
async def list_items(
    code: str = Query(..., description="股票代码"),
) -> dict:
    return api_success([MyResponse(field="...")])

# main.py 中：app.include_router(my_module.router, prefix="/api")
```

启动 `start.py --dev` 后，orval 自动重新生成前端 hooks：
```typescript
import { useListItemsApiMymoduleListGet } from '@/api/generated';
```

## 测试

```bash
# 全部测试
python -m pytest tests/ -v -W ignore::pytest.PytestUnhandledThreadExceptionWarning

# 单个模块
python -m pytest tests/test_api_market.py -v

# 收集（不运行）
python -m pytest tests/ --collect-only -q  # 491 tests

# 死代码检测
python -m vulture backend/ --config .vulture.toml --min-confidence 60
```

## 文档索引

| 文档 | 用途 |
|------|------|
| [docs/API架构升级/API升级总结-v2.0.md](docs/API架构升级/API升级总结-v2.0.md) | 升级全过程总结 |
| [docs/API架构升级/项目结构清理报告-v1.md](docs/API架构升级/项目结构清理报告-v1.md) | 物理结构 + 未用文件清单 |
| [docs/API架构升级/开发流程注意事项-v1.md](docs/API架构升级/开发流程注意事项-v1.md) | 升级后开发规范 |
| [docs/API架构升级/商业化量化平台现状与路线图-v1.md](docs/API架构升级/商业化量化平台现状与路线图-v1.md) | 商业化功能 + 完成度 + 路线图 |
| [docs/api-inventory.md](docs/api-inventory.md) | 123 端点清单 |
| [docs/conversation-log.md](docs/conversation-log.md) | AI 对话日志 |
| [docs/ui/03_UI详细设计与实施路线图.md](docs/ui/03_UI详细设计与实施路线图.md) | UI 设计 |

## License

Private / 内部项目
