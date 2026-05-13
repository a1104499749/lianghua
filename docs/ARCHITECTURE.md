# 富途量化分析系统 - 架构文档

## 项目概述
基于富途 OpenAPI 的 A 股量化分析系统，支持多周期K线分析、资金流回测、行业联动分析、均线策略回测。

## 目标股票
| 名称 | A股代码 | 港股代码 | 行业 |
|------|---------|----------|------|
| 工业富联 | SH.601138 | - | 电子制造 |
| 比亚迪 | SZ.002594 | HK.01211 | 新能源汽车 |
| 东方财富 | SZ.300059 | - | 互联网券商 |
| 三峡能源 | SH.600905 | - | 新能源电力 |

## Futu API 关键接口

### K线数据
- `get_history_kline(code, start, end, ktype, autype)` - 历史K线
- `get_cur_kline(code, num, ktype, autype)` - 最近N根K线
- K线类型: K_1M, K_5M, K_15M, K_30M, K_60M, K_DAY, K_WEEK, K_MON
- 每次请求最大返回1000根（历史K线）

### 资金流数据
- `get_capital_flow(stock_code, period_type, start, end)` - 资金流向
- `get_capital_distribution(stock_code)` - 资金分布（当前快照）
- 字段: in_flow, main_in_flow, super_in_flow, big_in_flow, mid_in_flow, sml_in_flow

### 板块数据
- `get_owner_plate(code_list)` - 获取股票所属板块
- `get_plate_stock(plate_code)` - 获取板块内股票列表
- 板块类型: INDUSTRY(行业), CONCEPT(概念), REGION(地域)

### 历史K线额度策略
- 历史K线有调用次数限制（非无限量）
- **策略**: 优先使用日线获取长期数据，短线数据仅获取近期
- **缓存**: 所有数据本地SQLite缓存，避免重复请求
- **增量更新**: 仅获取上次缓存之后的新数据

## 系统架构

```
┌─────────────────────────────────────────────────┐
│                 Web Frontend (Flask)             │
│   ECharts 图表 │ 策略回测面板 │ 异常告警面板     │
├─────────────────────────────────────────────────┤
│                API Layer (REST)                  │
│   /api/kline  /api/backtest  /api/anomaly       │
├────────────┬────────────┬───────────────────────┤
│ Backtest   │ Anomaly    │ Industry              │
│ Engine     │ Detector   │ Analyzer              │
├────────────┴────────────┴───────────────────────┤
│              Data Layer (SQLite + Futu API)      │
│   K线缓存 │ 资金流缓存 │ 板块数据缓存           │
├─────────────────────────────────────────────────┤
│              Futu OpenAPI SDK                    │
│   K线 │ 资金流 │ 板块 │ 实时行情               │
└─────────────────────────────────────────────────┘
```

## 核心模块

### 1. 数据采集 (core/futu_client.py)
- Futu API 封装，含连接管理、请求限流
- K线数据批量拉取 + 本地缓存
- 资金流数据拉取 + 缓存

### 2. 数据缓存 (core/data_cache.py)
- SQLite 存储所有历史数据
- 增量更新机制
- 数据完整性校验

### 3. 均线策略 (strategies/ma_strategy.py)
- 支持 EMA/SMA 自定义周期（5,10,20,30,60,120,250）
- 金叉/死叉信号生成
- 与成交量/资金流联合分析

### 4. 异常检测 (detectors/anomaly_detector.py)
- 成交量异常（超过均量 N 倍）
- 资金流异常（大额净流入/流出）
- 价格异常（涨跌幅/振幅超阈值）
- 记录异常时间点及关联数据

### 5. 行业联动分析 (detectors/industry_analyzer.py)
- 龙头识别：先于板块启动、成交量领先
- 跟随识别：滞后于龙头、被动跟涨
- 板块资金流向对比

### 6. 回测引擎 (core/backtest_engine.py)
- 信号 → 模拟交易 → 统计胜率
- 支持多周期回测
- 异常数据点标注与追溯

### 7. Web 前端 (web/app.py + web/templates/)
- Flask 微服务
- ECharts 精美图表
- 多周期K线图、资金流图、回测曲线

## 依赖
- futu-api (富途SDK)
- pandas, numpy
- flask
- plotly/echarts (前端图表)
- sqlite3 (内置)

## 常用命令
```bash
# 安装依赖
pip install futu-api pandas numpy flask

# 启动 OpenD (需要先运行)
# ./OpenD -login_mode 2 -login_user_id 7320091

# 启动 Web 服务
cd /root/.openclaw/workspace/futu_quant
python -m web.app

# 运行回测
python -m core.backtest_engine --stock SH.601138 --strategy ma_cross

# 运行异常检测
python -m detectors.anomaly_detector --stock SH.601138

# 数据同步
python -m core.data_cache --sync --stock SH.601138
```
