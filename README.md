# lianghua 量化分析系统

基于富途 OpenAPI 的模块化量化分析平台，支持多策略回测、参数优化、异常检测、因子系统、行业联动分析，Web 实时可视化。

## 快速启动

### 前置条件

- [Python 3.13+](https://www.python.org/downloads/)（推荐 3.13+，已测试 3.13.12；3.10+ 也可运行）
- [Node.js 18+](https://nodejs.org/)（开发模式需要，用于前端热更新）
- [富途 OpenD](https://www.futunn.com/download/openAPI)（行情数据源，需登录运行）

### 一键启动

首次运行会自动创建虚拟环境、安装依赖，之后直接启动服务：

- **生产模式**：
```bash
python start.py
```

- **开发模式**（Flask + Vite 热更新）：
```bash
python start.py --dev
```

启动后访问 http://127.0.0.1:5023

> 自动化流程：检测虚拟环境 → 创建 `.venv`（如不存在）→ 安装 Python 依赖 → 安装前端依赖（开发模式）→ 启动服务

### 其他启动方式

| 命令 | 说明 |
|------|------|
| `python start.py --port 8080` | 自定义端口 |
| `python start.py --setup` | 强制重新安装依赖（修改 requirements.txt 后使用） |
| `start.bat` | Windows 双击启动 |


## 架构

```
lianghua/
├── backend/                    # 后端代码
│   ├── config.py              # 全局配置（股票池、API、回测参数）
│   ├── core/                  # 核心引擎层
│   │   ├── data_cache.py      # SQLite 数据缓存（K线、资金流、回测结果）
│   │   ├── futu_client.py     # 富途 API 客户端封装
│   │   ├── backtest_engine.py # 通用回测引擎
│   │   ├── multi_period.py    # 多周期联合分析器
│   │   └── models.py         # 数据模型定义
│   ├── strategies/            # 策略层（可插拔）
│   │   ├── registry.py        # 策略注册中心
│   │   ├── base.py            # 策略基类
│   │   ├── ma_strategy.py     # 均线交叉策略
│   │   └── strategy_optimizer.py  # 策略参数网格优化器
│   ├── detectors/             # 异常检测层
│   │   ├── anomaly_detector.py    # 多维异常检测
│   │   └── industry_analyzer.py   # 行业联动分析
│   ├── factors/               # 因子系统层
│   │   ├── factor_engine.py   # 因子计算引擎
│   │   └── factor_library.py  # 因子库
│   ├── risk/                  # 风险管理层
│   │   ├── risk_manager.py    # 风险管理器
│   │   └── position_sizer.py # 仓位管理器
│   ├── alerts/                # 预警系统层
│   │   ├── alert_engine.py    # 预警引擎
│   │   └── alert_rules.py     # 预警规则
│   ├── web/                   # Web 服务层
│   │   ├── app.py             # Flask 应用入口
│   │   ├── api/               # API 路由（按模块拆分）
│   │   │   ├── alerts.py      # 预警 API
│   │   │   ├── data_ops.py    # 数据操作 API
│   │   │   ├── events.py      # 事件 API
│   │   │   ├── factors.py     # 因子 API
│   │   │   ├── finance.py     # 财务 API
│   │   │   ├── indicators.py  # 指标 API
│   │   │   ├── risk.py        # 风险 API
│   │   │   ├── stats.py       # 统计 API
│   │   │   ├── trace.py       # 追踪 API
│   │   │   └── trade_records.py   # 交易记录 API
│   │   ├── frontend/          # React 前端（Vite + TypeScript）
│   │   │   ├── src/
│   │   │   └── package.json
│   │   ├── static/            # 静态文件
│   │   ├── templates/         # 模板文件
│   │   └── ws.py              # WebSocket 实时推送
│   └── tests/                 # 单元测试
├── data/                      # 数据目录（自动生成）
│   ├── quant_cache.db         # SQLite 数据库
│   └── stocks.json            # 股票列表配置
├── docs/                      # 文档目录
├── start.py                   # 统一启动入口
└── requirements.txt           # Python 依赖
```

## 核心特性

- **策略可插拔**: 继承 `BaseStrategy`，注册即可使用
- **参数优化**: 网格搜索 + 热力图可视化
- **多周期共振**: 日/周/月线联合趋势判断
- **异常检测**: 成交量、价格、资金流多维异常识别
- **行业联动**: 龙头/跟随判断，板块放量对比
- **因子系统**: 多因子计算、因子库管理、因子回测
- **风险管理**: 仓位管理、风险指标监控、止损止盈
- **预警系统**: 自定义预警规则、实时推送、冷却机制
- **结果持久化**: 回测/优化结果自动保存本地数据库
- **Web 实时更新**: WebSocket 推送分析进度和结果
- **前端技术栈**: React 18 + TypeScript + Vite + MUI + Zustand


## 策略开发

```python
from strategies.base import BaseStrategy

class MyStrategy(BaseStrategy):
    name = "my_strategy"
    description = "自定义策略"

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        # 实现信号逻辑
        df['signal'] = 0
        return df

    def default_params(self) -> dict:
        return {"threshold": 0.05}
```

## 依赖

### Python 依赖
- Python 3.13+（推荐，已测试 3.13.12）
- TA-Lib>=0.6.8（技术指标计算基准，Windows 下使用预编译 wheel，无需单独安装 C 库）
- futu-api（需配合 OpenD 使用）
- flask, flask-sock（Web 服务）
- pandas, numpy（数据处理）
- react, react-dom, react-router-dom（前端框架）
- chart.js, lightweight-charts（图表库）
- zustand（状态管理）

### 前端依赖
- React 18 + TypeScript
- Vite（构建工具）
- MUI + Emotion（UI 组件库）
- React Query（数据请求）
- Zustand（状态管理）
- Chart.js + Lightweight Charts（图表）
