# 统计分析模块设计文档

## 文档信息

- **项目名称**: lianghua (量化回测平台)
- **模块名称**: 统计分析模块 (Statistical Analysis Module)
- **文档版本**: v1.0
- **创建日期**: 2026-06-12
- **作者**: AI Assistant
- **审核状态**: 待用户确认

***

## 1. 调研报告：主流股票软件统计分析功能

### 1.1 同花顺 (Tonghuashun)

**核心统计功能**:

1. **资金流向统计**
   - 主力资金净流入/流出
   - 超大单/大单/中单/小单资金流
   - 资金流强度指标
   - 行业资金流排名
2. **成交量分析**
   - 量比 (今日量/历史平均量)
   - 换手率 (成交量/流通股本)
   - 成交量移动平均 (5日/10日/20日)
   - 放量/缩量识别
3. **涨跌统计**
   - 涨跌幅分布
   - 连涨/连跌天数
   - 涨停/跌停统计
   - 振幅统计
4. **分时统计**
   - 分时成交量分布
   - 分时价格分布
   - 分时资金流
5. **龙虎榜**
   - 涨幅偏离值达7%的证券
   - 换手率达20%的证券
   - 振幅达15%的证券

### 1.2 东方财富 (East Money)

**核心统计功能**:

1. **资金流向**
   - 主力净流向 (今日/3日/5日/10日)
   - 机构游资动向
   - 南北向资金
2. **成交量**
   - 成交量柱状图
   - 量比指标
   - 换手率排名
3. **涨停板统计**
   - 涨停板数量
   - 涨停板封单金额
   - 涨停板打开次数
4. **大宗交易**
   - 大宗交易记录
   - 折价/溢价率
5. **股权质押**
   - 质押比例
   - 预警线/平仓线

### 1.3 TradingView

**核心统计功能**:

1. **Volume Profile (成交量分布)**
   - 按价格级别的成交量分布
   - Point of Control (POC) - 成交量最大的价格点
   - Value Area (VA) - 70%成交量所在价格区间
2. **Volume Indicators (成交量指标)**
   - On-Balance Volume (OBV)
   - Accumulation/Distribution (A/D)
   - Chaikin Money Flow (CMF)
   - Volume Price Trend (VPT)
   - Money Flow Index (MFI)
3. **Statistics (统计数据)**
   - Mean (均值)
   - Median (中位数)
   - Standard Deviation (标准差)
   - Variance (方差)
   - Skewness (偏度)
   - Kurtosis (峰度)

### 1.4 雪球 (Xueqiu)

**核心统计功能**:

1. **资金流向**
   - 主力资金流
   - 沪港通/深港通资金流
2. **成交量分析**
   - 成交量对比
   - 量价关系分析
3. **龙虎榜**
   - 每日龙虎榜数据
   - 营业部排名

***

## 2. 当前实现分析

### 2.1 后端实现现状 (`backend/core/data_cache.py`)

**已实现功能**:

- ✅ 基础价格统计: current, avg, max, min, std, range, range\_pct
- ✅ 基础成交量统计: total, avg, max, min, std, latest, volume\_ratio
- ✅ 组合统计: avg\_change\_pct, max\_change\_pct, min\_change\_pct, up\_days, down\_days, flat\_days, win\_rate, price\_volume\_corr
- ✅ 分时统计: volume\_distribution, price\_distribution

**缺失功能**:

- ❌ 资金流向分析 (需要capital\_flow数据)
- ❌ 换手率分析 (需要turnover\_rate数据)
- ❌ 涨停/跌停统计 (需要limit\_up/limit\_down识别)
- ❌ 成交量移动平均 (MA5/MA10/MA20)
- ❌ 量比详细分析
- ❌ 大单分析 (需要逐笔成交数据)
- ❌ 风险指标 (Sharpe, Sortino, Max Drawdown, VaR)
- ❌ 相关性分析
- ❌ 技术形态识别

### 2.2 前端实现现状 (`backend/web/frontend/src/features/stats/components/StatsPanel.tsx`)

**已实现功能**:

- ✅ UI框架: StatsPanel组件
- ✅ 策略模式选择: combined/volume/price
- ✅ 时间周期选择: 30d/90d/1y/3y
- ✅ 粒度选择: K\_DAY/K\_WEEK/K\_MON等
- ✅ 图表框架: Chart.js集成

**缺失功能**:

- ❌ 真实数据接入 (当前使用MOCK数据)
- ❌ 资金流向图表
- ❌ 换手率图表
- ❌ 涨停板统计图表
- ❌ 风险指标展示
- ❌ 相关性分析展示

### 2.3 API端点现状 (`backend/web/api/stats.py`)

**已实现API**:

- ✅ `GET /api/stats/<code>` - 获取股票量价统计
- ✅ `GET /api/stats/<code>/intraday` - 获取分时统计
- ✅ `POST /api/stats/<code>/custom` - 自定义时段统计
- ✅ `GET /api/stats/<code>/granularity` - 按粒度获取统计数据
- ✅ `GET /api/annotations/<code>` - 获取统计标注
- ✅ `POST /api/annotations/<code>` - 添加统计标注
- ✅ `DELETE /api/annotations/<code>/<ann_id>` - 删除标注
- ✅ `GET /api/data_summary` - 获取数据概览
- ✅ `GET /api/fetch_log` - 获取数据获取记录

**缺失API**:

- ❌ `GET /api/stats/<code>/capital_flow` - 资金流向统计
- ❌ `GET /api/stats/<code>/turnover` - 换手率统计
- ❌ `GET /api/stats/<code>/limit_up` - 涨停板统计
- ❌ `GET /api/stats/<code>/risk_metrics` - 风险指标
- ❌ `GET /api/stats/<code>/correlation` - 相关性分析

***

## 3. 功能设计

### 3.1 核心功能模块

#### 3.1.1 量价统计模块 (Price & Volume Statistics)

**功能描述**: 计算股票价格和成交量的基础统计数据

**输入**:

- `code`: 股票代码
- `kline_type`: K线类型 (K\_DAY/K\_WEEK/K\_MON等)
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "kline_type": "K_DAY",
  "period": {"start": "2026-01-01", "end": "2026-06-12"},
  "count": 100,
  "price_stats": {
    "current": 1850.00,
    "avg": 1820.50,
    "max": 1920.00,
    "min": 1750.00,
    "std": 35.20,
    "range": 170.00,
    "range_pct": 9.71,
    "median": 1815.00,
    "skewness": 0.25,
    "kurtosis": 2.10
  },
  "volume_stats": {
    "total": 1250000000,
    "avg": 12500000,
    "max": 25000000,
    "min": 5000000,
    "std": 4500000,
    "latest": 15000000,
    "volume_ratio": 1.20,
    "volume_ma5": 11800000,
    "volume_ma10": 12200000,
    "volume_ma20": 12500000
  },
  "combined_stats": {
    "avg_change_pct": 0.35,
    "max_change_pct": 5.20,
    "min_change_pct": -4.80,
    "up_days": 55,
    "down_days": 40,
    "flat_days": 5,
    "win_rate": 55.0,
    "price_volume_corr": 0.65,
    "turnover_rate_avg": 0.85,
    "limit_up_count": 3,
    "limit_down_count": 1
  }
}
```

**算法**:

1. 从SQLite缓存读取K线数据
2. 计算价格统计: current, avg, max, min, std, range, range\_pct, median, skewness, kurtosis
3. 计算成交量统计: total, avg, max, min, std, latest, volume\_ratio, volume\_ma5/10/20
4. 计算组合统计: avg\_change\_pct, max\_change\_pct, min\_change\_pct, up\_days, down\_days, flat\_days, win\_rate, price\_volume\_corr, turnover\_rate\_avg, limit\_up/down\_count

#### 3.1.2 资金流向统计模块 (Capital Flow Statistics)

**功能描述**: 分析股票的资金流入流出情况

**输入**:

- `code`: 股票代码
- `period_type`: 周期类型 (DAY/WEEL/MONTH)
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "period_type": "DAY",
  "period": {"start": "2026-06-01", "end": "2026-06-12"},
  "capital_flow": {
    "total_in_flow": 1250000000,
    "total_out_flow": -980000000,
    "net_flow": 270000000,
    "main_force_net_flow": 180000000,
    "super_large_net_flow": 120000000,
    "large_net_flow": 60000000,
    "medium_net_flow": 30000000,
    "small_net_flow": -60000000,
    "in_flow_ratio": 56.0,
    "main_force_ratio": 66.7
  },
  "daily_flow": [
    {
      "date": "2026-06-12",
      "in_flow": 150000000,
      "out_flow": -120000000,
      "net_flow": 30000000,
      "main_net_flow": 25000000,
      "super_large_net_flow": 18000000,
      "large_net_flow": 7000000,
      "medium_net_flow": 4000000,
      "small_net_flow": -5000000
    }
  ]
}
```

**算法**:

1. 从SQLite缓存读取capital\_flow数据
2. 计算总流入/流出/净流入
3. 计算主力资金净流入 (super\_large + large)
4. 计算各类型资金净流入
5. 计算流入占比
6. 生成每日资金流序列

#### 3.1.3 换手率统计模块 (Turnover Rate Statistics)

**功能描述**: 分析股票的换手率情况

**输入**:

- `code`: 股票代码
- `kline_type`: K线类型
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "kline_type": "K_DAY",
  "period": {"start": "2026-01-01", "end": "2026-06-12"},
  "turnover_stats": {
    "avg_turnover_rate": 0.85,
    "max_turnover_rate": 2.50,
    "min_turnover_rate": 0.15,
    "std_turnover_rate": 0.45,
    "turnover_rate_ma5": 0.78,
    "turnover_rate_ma10": 0.82,
    "high_turnover_days": 15,
    "low_turnover_days": 30
  },
  "daily_turnover": [
    {
      "date": "2026-06-12",
      "turnover_rate": 1.20,
      "volume": 15000000,
      "shares_outstanding": 1250000000
    }
  ]
}
```

**算法**:

1. 从SQLite缓存读取K线数据 (包含turnover\_rate字段)
2. 计算换手率统计: avg, max, min, std, ma5, ma10
3. 识别高换手率/低换手率天数
4. 生成每日换手率序列

#### 3.1.4 涨停板统计模块 (Limit Up Statistics)

**功能描述**: 统计股票的涨停板情况

**输入**:

- `code`: 股票代码
- `kline_type`: K线类型
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "kline_type": "K_DAY",
  "period": {"start": "2026-01-01", "end": "2026-06-12"},
  "limit_up_stats": {
    "total_limit_up": 8,
    "total_limit_down": 2,
    "consecutive_limit_up_max": 3,
    "consecutive_limit_down_max": 1,
    "limit_up_open_count": 5,
    "limit_down_open_count": 1,
    "avg_limit_up_duration": 2.5,
    "limit_up_days": [
      {
        "date": "2026-06-10",
        "open_price": 1850.00,
        "close_price": 1900.00,
        "high_price": 1900.00,
        "low_price": 1845.00,
        "volume": 8500000,
        "turnover": 16150000000,
        "is_open": false,
        "duration": 3
      }
    ]
  }
}
```

**算法**:

1. 从SQLite缓存读取K线数据
2. 识别涨停板: close == limit\_up\_price (涨跌幅>=9.5% for A股)
3. 识别跌停板: close == limit\_down\_price (涨跌幅<=-9.5% for A股)
4. 计算连续涨停/跌停天数
5. 计算涨停板打开次数 (盘中打开)
6. 计算平均涨停持续时间

#### 3.1.5 风险指标模块 (Risk Metrics)

**功能描述**: 计算股票的风险指标

**输入**:

- `code`: 股票代码
- `kline_type`: K线类型
- `benchmark_code`: 基准代码 (可选, 默认沪深300)
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "benchmark_code": "000300.SH",
  "period": {"start": "2026-01-01", "end": "2026-06-12"},
  "risk_metrics": {
    "sharpe_ratio": 1.25,
    "sortino_ratio": 1.58,
    "max_drawdown": -15.20,
    "max_drawdown_duration": 25,
    "var_95": -3.50,
    "cvar_95": -4.80,
    "beta": 0.85,
    "alpha": 0.025,
    "treynor_ratio": 0.035,
    "volatility": 0.18,
    "downside_volatility": 0.12
  },
  "drawdown_series": [
    {
      "date": "2026-06-12",
      "cumulative_return": 0.15,
      "peak": 0.20,
      "drawdown": -0.05
    }
  ]
}
```

**算法**:

1. 从SQLite缓存读取K线数据
2. 计算日收益率: daily\_return = (close\_t - close\_{t-1}) / close\_{t-1}
3. 计算累计收益率: cumulative\_return = prod(1 + daily\_return) - 1
4. 计算Sharpe Ratio: (mean\_return - risk\_free\_rate) / std\_return
5. 计算Sortino Ratio: (mean\_return - risk\_free\_rate) / downside\_deviation
6. 计算最大回撤: max(peak - trough) / peak
7. 计算VaR: percentile(daily\_return, 5%)
8. 计算CVaR: mean(daily\_return < VaR)
9. 计算Beta: cov(stock\_return, benchmark\_return) / var(benchmark\_return)
10. 计算Alpha: stock\_return - (risk\_free\_rate + beta \* (benchmark\_return - risk\_free\_rate))

#### 3.1.6 相关性分析模块 (Correlation Analysis)

**功能描述**: 分析股票与基准/行业/市场的相关性

**输入**:

- `code`: 股票代码
- `benchmark_code`: 基准代码 (可选)
- `sector_code`: 行业代码 (可选)
- `market_code`: 市场代码 (可选)
- `kline_type`: K线类型
- `start`: 开始日期 (可选)
- `end`: 结束日期 (可选)

**输出**:

```json
{
  "code": "600519.SH",
  "benchmark_code": "000300.SH",
  "period": {"start": "2026-01-01", "end": "2026-06-12"},
  "correlation": {
    "vs_benchmark": 0.75,
    "vs_sector": 0.82,
    "vs_market": 0.68,
    "rolling_correlation_30d": [
      {
        "date": "2026-06-12",
        "vs_benchmark": 0.72,
        "vs_sector": 0.79,
        "vs_market": 0.65
      }
    ]
  }
}
```

**算法**:

1. 从SQLite缓存读取股票和基准的K线数据
2. 计算日收益率
3. 计算Pearson相关系数: corr = cov(x, y) / (std(x) \* std(y))
4. 计算滚动相关系数 (30日窗口)
5. 返回相关性矩阵

### 3.2 辅助功能模块

#### 3.2.1 分时统计模块 (Intraday Statistics)

**功能描述**: 分析分时数据显示

**输入**:

- `code`: 股票代码
- `granularity`: 粒度 (K\_1M/K\_5M/K\_30M)
- `date`: 日期 (可选, 默认今天)

**输出**:

```json
{
  "code": "600519.SH",
  "granularity": "K_5M",
  "date": "2026-06-12",
  "volume_distribution": [
    {
      "time": "09:30",
      "volume": 125000,
      "price": 1850.00,
      "change_pct": 0.25
    }
  ],
  "price_distribution": [
    {
      "range": "1845.00-1850.00",
      "volume": 2500000,
      "count": 150
    }
  ]
}
```

#### 3.2.2 统计标注模块 (Statistical Annotations)

**功能描述**: 允许用户添加统计标注

**API**:

- `GET /api/annotations/<code>` - 获取标注
- `POST /api/annotations/<code>` - 添加标注
- `DELETE /api/annotations/<code>/<ann_id>` - 删除标注

**标注类型**:

- `marker` - 标记点
- `zone` - 区域
- `trendline` - 趋势线
- `text` - 文本标注

***

## 4. UI设计

### 4.1 整体布局

```
+--------------------------------------------------+
|  统计分析面板                                      |
+--------------------------------------------------+
| [综合] [量统计] [价统计] [资金流] [风险]         |  <- 模式选择
+--------------------------------------------------+
| [近30天] [近90天] [近1年] [全部]                |  <- 时间选择
+--------------------------------------------------+
| 粒度: [日线 ▼] [周线] [月线]                    |  <- 粒度选择
+--------------------------------------------------+
|                                                   |
|  【价格统计】                                      |  <- 可折叠区域
|  +------------------+------------------+          |
|  | 当前价格: 1850.00 | 最高价: 1920.00  |          |
|  +------------------+------------------+          |
|  | 最低价: 1750.00  | 均价: 1820.50    |          |
|  +------------------+------------------+          |
|  | 振幅: 170.00    | 振幅%: 9.71%     |          |
|  +------------------+------------------+          |
|                                                   |
|  【成交量统计】                                     |  <- 可折叠区域
|  +------------------+------------------+          |
|  | 均量: 1250万    | 最大量: 2500万   |          |
|  +------------------+------------------+          |
|  | 最小量: 500万    | 量比: 1.20       |          |
|  +------------------+------------------+          |
|  | 量MA5: 1180万   | 量MA10: 1220万   |          |
|  +------------------+------------------+          |
|                                                   |
|  【资金流向】                                       |  <- 可折叠区域
|  +------------------+------------------+          |
|  | 主力净流入: 1.8亿 | 超大单: 1.2亿     |          |
|  +------------------+------------------+          |
|  | 大单: 6000万     | 中单: 3000万      |          |
|  +------------------+------------------+          |
|  | 小单: -6000万    | 流入占比: 56.0%   |          |
|  +------------------+------------------+          |
|                                                   |
|  【风险指标】                                       |  <- 可折叠区域
|  +------------------+------------------+          |
|  | Sharpe: 1.25    | Sortino: 1.58    |          |
|  +------------------+------------------+          |
|  | 最大回撤: -15.2%  | VaR: -3.5%       |          |
|  +------------------+------------------+          |
|  | Beta: 0.85       | Alpha: 0.025     |          |
|  +------------------+------------------+          |
|                                                   |
|  【累计收益率曲线】                                  |  <- Chart.js图表
|  +----------------------------------------------+ |
|  |                                              | |
|  |     /\                                       | |
|  |    /  \                                     | |
|  |   /    \___                                 | |
|  |                                              | |
|  +----------------------------------------------+ |
|                                                   |
|  【资金流向曲线】                                    |  <- Chart.js图表
|  +----------------------------------------------+ |
|  |                                              | |
|  |  __/\_                                        | |
|  | /      \                                      | |
|  |                                              | |
|  +----------------------------------------------+ |
|                                                   |
|  【换手率分布】                                     |  <- Chart.js图表
|  +----------------------------------------------+ |
|  |                                              | |
|  |   ||                                          | |
|  | ||||                                         | |
|  |                                              | |
|  +----------------------------------------------+ |
+--------------------------------------------------+
```

### 4.2 组件结构

```
StatsPanel.tsx (主面板)
├── ModeSelector.tsx (模式选择: 综合/量统计/价统计/资金流/风险)
├── TimeRangeSelector.tsx (时间范围选择: 30d/90d/1y/all)
├── GranularitySelector.tsx (粒度选择: 日线/周线/月线)
├── PriceStatsCard.tsx (价格统计卡片)
├── VolumeStatsCard.tsx (成交量统计卡片)
├── CapitalFlowCard.tsx (资金流向卡片)
├── RiskMetricsCard.tsx (风险指标卡片)
├── LimitUpStatsCard.tsx (涨停板统计卡片)
├── CorrelationCard.tsx (相关性分析卡片)
├── CumulativeReturnChart.tsx (累计收益率曲线图)
├── CapitalFlowChart.tsx (资金流向曲线图)
├── TurnoverRateChart.tsx (换手率分布图)
├── VolumePriceChart.tsx (量价关系图)
└── AnnotationManager.tsx (标注管理器)
```

***

## 5. 算法设计

### 5.1 量价统计计算算法

**输入**: K线数据DataFrame (包含open, high, low, close, volume, turnover\_rate)

**步骤**:

1. 计算价格统计:
   - current = close.iloc\[-1]
   - avg = close.mean()
   - max = close.max()
   - min = close.min()
   - std = close.std()
   - range = max - min
   - range\_pct = (max - min) / min \* 100
   - median = close.median()
   - skewness = close.skew() (使用scipy.stats.skew)
   - kurtosis = close.kurtosis() (使用scipy.stats.kurtosis)
2. 计算成交量统计:
   - total = volume.sum()
   - avg = volume.mean()
   - max = volume.max()
   - min = volume.min()
   - std = volume.std()
   - latest = volume.iloc\[-1]
   - volume\_ratio = latest / avg
   - volume\_ma5 = volume.rolling(5).mean().iloc\[-1]
   - volume\_ma10 = volume.rolling(10).mean().iloc\[-1]
   - volume\_ma20 = volume.rolling(20).mean().iloc\[-1]
3. 计算组合统计:
   - changes = close.pct\_change().dropna() \* 100
   - avg\_change\_pct = changes.mean()
   - max\_change\_pct = changes.max()
   - min\_change\_pct = changes.min()
   - up\_days = (changes > 0).sum()
   - down\_days = (changes < 0).sum()
   - flat\_days = (changes == 0).sum()
   - win\_rate = up\_days / len(changes) \* 100
   - price\_volume\_corr = close.corr(volume)
   - turnover\_rate\_avg = turnover\_rate.mean()
   - limit\_up\_count = (changes >= 9.5).sum()
   - limit\_down\_count = (changes <= -9.5).sum()

**输出**: 字典包含price\_stats, volume\_stats, combined\_stats

### 5.2 资金流向计算算法

**输入**: capital\_flow数据DataFrame (包含in\_flow, main\_in\_flow, super\_in\_flow, big\_in\_flow, mid\_in\_flow, sml\_in\_flow)

**步骤**:

1. 计算总流入/流出:
   - total\_in\_flow = in\_flow\.sum()
   - total\_out\_flow = out\_flow\.sum() (假设out\_flow为负值)
   - net\_flow = total\_in\_flow + total\_out\_flow
2. 计算主力资金净流入:
   - main\_force\_net\_flow = super\_in\_flow\.sum() + big\_in\_flow\.sum()
3. 计算各类型资金净流入:
   - super\_large\_net\_flow = super\_in\_flow\.sum()
   - large\_net\_flow = big\_in\_flow\.sum()
   - medium\_net\_flow = mid\_in\_flow\.sum()
   - small\_net\_flow = sml\_in\_flow\.sum()
4. 计算流入占比:
   - in\_flow\_ratio = total\_in\_flow / (total\_in\_flow + abs(total\_out\_flow)) \* 100
   - main\_force\_ratio = main\_force\_net\_flow / net\_flow \* 100 (如果net\_flow > 0)
5. 生成每日资金流序列:
   - 按日期分组
   - 每天计算in\_flow, out\_flow, net\_flow, main\_net\_flow等

**输出**: 字典包含capital\_flow统计和daily\_flow序列

### 5.3 风险指标计算算法

**输入**: K线数据DataFrame, benchmark K线数据DataFrame (可选)

**步骤**:

1. 计算日收益率:
   - daily\_return = (close / close.shift(1) - 1).dropna()
2. 计算累计收益率:
   - cumulative\_return = (1 + daily\_return).cumprod() - 1
3. 计算Sharpe Ratio:
   - risk\_free\_rate = 0.03 / 252 (假设无风险利率3%, 日化)
   - excess\_return = daily\_return - risk\_free\_rate
   - sharpe\_ratio = excess\_return.mean() / excess\_return.std() \* np.sqrt(252)
4. 计算Sortino Ratio:
   - downside\_return = excess\_return\[excess\_return < 0]
   - downside\_deviation = downside\_return.std() \* np.sqrt(252)
   - sortino\_ratio = excess\_return.mean() \* 252 / downside\_deviation
5. 计算最大回撤:
   - cumulative = (1 + daily\_return).cumprod()
   - peak = cumulative.cummax()
   - drawdown = (cumulative - peak) / peak
   - max\_drawdown = drawdown.min() \* 100
   - max\_drawdown\_duration = (cumulative\[cumulative == peak].index\[-1] - cumulative\[cumulative == peak].index\[0]).days
6. 计算VaR (Value at Risk):
   - var\_95 = np.percentile(daily\_return, 5) \* 100
7. 计算CVaR (Conditional VaR):
   - cvar\_95 = daily\_return\[daily\_return <= var\_95].mean() \* 100
8. 计算Beta (如果有benchmark):
   - benchmark\_return = benchmark\_close.pct\_change().dropna()
   - beta = daily\_return.cov(benchmark\_return) / benchmark\_return.var()
9. 计算Alpha:
   - alpha = (daily\_return.mean() - risk\_free\_rate) - beta \* (benchmark\_return.mean() - risk\_free\_rate)

**输出**: 字典包含risk\_metrics统计和drawdown\_series

***

## 6. 开发计划

### 6.1 阶段1: 后端API增强 (预计2天)

**任务**:

1. 增强`compute_price_volume_stats()`函数:
   - 添加median, skewness, kurtosis计算
   - 添加volume\_ma5/10/20计算
   - 添加turnover\_rate\_avg计算
   - 添加limit\_up/down\_count计算
2. 新增`compute_capital_flow_stats()`函数:
   - 实现资金流向统计计算
   - 添加API端点: `GET /api/stats/<code>/capital_flow`
3. 新增`compute_turnover_stats()`函数:
   - 实现换手率统计计算
   - 添加API端点: `GET /api/stats/<code>/turnover`
4. 新增`compute_limit_up_stats()`函数:
   - 实现涨停板统计计算
   - 添加API端点: `GET /api/stats/<code>/limit_up`
5. 新增`compute_risk_metrics()`函数:
   - 实现风险指标计算
   - 添加API端点: `GET /api/stats/<code>/risk_metrics`
6. 新增`compute_correlation()`函数:
   - 实现相关性分析计算
   - 添加API端点: `GET /api/stats/<code>/correlation`

**交付物**:

- 更新后的`backend/core/data_cache.py`
- 更新后的`backend/web/api/stats.py`
- 单元测试

### 6.2 阶段2: 前端API集成 (预计1天)

**任务**:

1. 更新`statsService.ts`:
   - 添加capital\_flow API调用
   - 添加turnover API调用
   - 添加limit\_up API调用
   - 添加risk\_metrics API调用
   - 添加correlation API调用
2. 更新`useStats.ts` Hook:
   - 添加各类统计数据的state
   - 添加数据fetching逻辑

**交付物**:

- 更新后的`backend/web/frontend/src/features/stats/services/statsService.ts`
- 更新后的`backend/web/frontend/src/features/stats/hooks/useStats.ts`

### 6.3 阶段3: 前端UI组件开发 (预计3天)

**任务**:

1. 创建`PriceStatsCard.tsx`组件
2. 创建`VolumeStatsCard.tsx`组件
3. 创建`CapitalFlowCard.tsx`组件
4. 创建`RiskMetricsCard.tsx`组件
5. 创建`LimitUpStatsCard.tsx`组件
6. 创建`CorrelationCard.tsx`组件
7. 创建`CumulativeReturnChart.tsx`图表组件
8. 创建`CapitalFlowChart.tsx`图表组件
9. 创建`TurnoverRateChart.tsx`图表组件
10. 更新`StatsPanel.tsx`主面板集成所有组件

**交付物**:

- 10个新的/更新的前端组件
- 集成测试

### 6.4 阶段4: 测试与优化 (预计1天)

**任务**:

1. 后端单元测试
2. 前端组件测试
3. API集成测试
4. 性能优化 (缓存策略)
5. 文档更新

**交付物**:

- 测试报告
- 性能报告
- 更新后的README文档

***

## 7. 技术栈

### 7.1 后端

- **语言**: Python 3.11+
- **框架**: Flask 2.3+
- **数据库**: SQLite 3.x
- **计算库**: pandas 2.0+, numpy 1.24+, scipy 1.10+
- **API格式**: RESTful JSON

### 7.2 前端

- **语言**: TypeScript 5.0+
- **框架**: React 18+
- **UI库**: Material-UI 5.14+
- **图表库**: Chart.js 4.4+ / react-chartjs-2 5.2+
- **状态管理**: Zustand 4.4+
- **数据获取**: TanStack Query 5.0+

***

## 8. 数据库设计

### 8.1 现有表结构 (无需修改)

**stat\_results表** (已存在):

```sql
CREATE TABLE IF NOT EXISTS stat_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    stat_type TEXT NOT NULL,
    granularity TEXT NOT NULL,
    time_key TEXT NOT NULL,
    open REAL, high REAL, low REAL, close REAL,
    volume INTEGER, turnover REAL,
    avg_price REAL, price_range REAL,
    amplitude REAL, change_pct REAL,
    turnover_rate REAL, volume_ratio REAL,
    trade_count INTEGER,
    extra_json TEXT,
    UNIQUE(code, stat_type, granularity, time_key)
)
```

**stat\_annotations表** (已存在):

```sql
CREATE TABLE IF NOT EXISTS stat_annotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    annotation_type TEXT NOT NULL,
    time_key TEXT NOT NULL,
    label TEXT,
    description TEXT,
    color TEXT DEFAULT '#f59e0b',
    data_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
```

### 8.2 新增表结构 (可选, 用于缓存计算结果)

**stat\_risk\_metrics表** (新增, 可选):

```sql
CREATE TABLE IF NOT EXISTS stat_risk_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    benchmark_code TEXT,
    kline_type TEXT NOT NULL,
    start_date TEXT,
    end_date TEXT,
    sharpe_ratio REAL,
    sortino_ratio REAL,
    max_drawdown REAL,
    var_95 REAL,
    cvar_95 REAL,
    beta REAL,
    alpha REAL,
    volatility REAL,
    calculated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(code, benchmark_code, kline_type, start_date, end_date)
)
```

***

## 9. API设计规范

### 9.1 端点命名规范

- 使用复数形式: `/api/stats` (不是`/api/stat`)
- 使用下划线分隔单词: `/api/stats/capital_flow` (不是`/api/stats/capitalFlow`)
- 使用HTTP动词表示操作: GET(查询), POST(创建), PUT(更新), DELETE(删除)

### 9.2 请求参数规范

- 必需参数: 路径参数 (如`/api/stats/<code>`中的code)
- 可选参数: 查询参数 (如`?start=2026-01-01&end=2026-06-12`)
- 复杂参数: 请求体 (POST/PUT请求)

### 9.3 响应格式规范

```json
{
  "code": 0,          // 0=成功, 非0=错误码
  "message": "success", // 成功/错误信息
  "data": {...}        // 响应数据
}
```

### 9.4 错误码规范

- `0`: 成功
- `-1`: 通用错误
- `-100`: 参数错误
- `-200`: 数据不存在
- `-300`: 计算错误
- `-500`: 服务器内部错误

***

## 10. 性能优化策略

### 10.1 后端缓存策略

1. **SQLite缓存**: K线数据/资金流数据已缓存在SQLite中
2. **计算结果缓存**: 统计计算结果缓存到`stat_results`表
3. **内存缓存**: 热点数据缓存到内存 (使用functools.lru\_cache)
4. **增量更新**: 只计算新增数据,不重复计算历史数据

### 10.2 前端缓存策略

1. **React Query缓存**: 使用TanStack Query缓存API响应
2. **Stale-While-Revalidate**: 数据过期时先返回缓存,后台更新
3. **按需加载**: 只在用户切换到对应Tab时才加载数据

### 10.3 计算优化策略

1. **向量化计算**: 使用pandas/numpy向量化操作,避免Python循环
2. **并行计算**: 使用concurrent.futures并行计算多个股票
3. **延迟计算**: 只在用户请求时才计算复杂指标 (如风险指标)

***

## 11. 测试策略

### 11.1 后端测试

1. **单元测试**: 测试每个计算函数 (使用pytest)
2. **集成测试**: 测试API端点 (使用requests)
3. **性能测试**: 测试计算耗时 (使用pytest-benchmark)

### 11.2 前端测试

1. **组件测试**: 测试React组件渲染 (使用@testing-library/react)
2. **Hook测试**: 测试自定义Hook (使用@testing-library/react-hooks)
3. **E2E测试**: 测试用户操作流程 (使用playwright)

***

## 12. 部署计划

### 12.1 开发环境部署

1. 本地运行Flask后端: `python start.py`
2. 本地运行React前端: `cd backend/web/frontend && npm run dev`
3. 访问: `http://localhost:3000/react/`

### 12.2 生产环境部署

1. 构建React前端: `cd backend/web/frontend && npm run build`
2. 前端构建输出到: `backend/web/static/react/`
3. 运行Flask生产服务器: `gunicorn -w 4 -b 0.0.0.0:5023 run:app`

***

## 13. 风险评估

### 13.1 技术风险

| 风险     | 影响 | 概率 | 缓解措施        |
| ------ | -- | -- | ----------- |
| 计算性能瓶颈 | 高  | 中  | 使用向量化计算+缓存  |
| 数据质量问题 | 中  | 高  | 添加数据验证+异常检测 |
| API响应慢 | 高  | 中  | 使用异步计算+进度推送 |

### 13.2 项目风险

| 风险   | 影响 | 概率 | 缓解措施        |
| ---- | -- | -- | ----------- |
| 需求变更 | 中  | 高  | 敏捷开发+快速迭代   |
| 时间延期 | 高  | 中  | 优先级排序+分阶段交付 |
| 资源不足 | 高  | 低  | 自动化测试+代码审查  |

***

## 14. 附录

### 14.1 参考资料

1. 同花顺统计分析功能文档
2. 东方财富统计分析功能文档
3. TradingView Statistics文档
4. 雪球统计分析功能文档
5. Python量化分析库 (pandas/numpy/scipy)
6. Chart.js图表库文档

### 14.2 相关文档

1. `docs/DATA_FLOW_ANALYSIS.md` - 数据流分析文档
2. `docs/DEVELOPMENT_ROADMAP.md` - 开发路线图文档
3. `backend/core/data_cache.py` - 数据缓存层代码
4. `backend/web/api/stats.py` - 统计API代码
5. `backend/web/frontend/src/features/stats/` - 前端统计模块代码

***

## 15. 审批记录

- [ ] 用户确认设计方案
- [ ] 技术负责人审批
- [ ] 项目经理审批

**用户确认意见**:

```
(待填写)
```

**技术负责人审批意见**:

```
(待填写)
```

**项目经理审批意见**:

```
(待填写)
```

***

**文档结束**
