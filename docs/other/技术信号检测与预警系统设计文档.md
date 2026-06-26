# 量化分析系统 - 因子系统与信号检测平台设计文档 V5.0

> **V5.0 统一架构**：融合表达式引擎设计（V4.0）、架构边界定义（因子系统-架构与边界 v1.0）、实操规则手册（因子系统-实操规则手册 v1.0）三份文档为统一设计。
>
> **核心变更**：在保持表达式引擎为核心的基础上，补充系统边界定义、概念模型、实操规则、A股适配、追溯体系，形成可落地的完整设计。

---

## 一、系统定位与边界

### 1.1 我们是什么

**一个基于 OHLCV + 资金流数据的因子分析与事件预警平台。**

把 K 线和资金流数据算清楚：算出可量化的因子值（MA、RSI、量比等），找出历史上因子的穿越点（事件），评估事件触发后的历史胜率，在新数据到达时实时检测事件。

### 1.2 我们不是什么

| 我们不是 | 说明 |
|---------|------|
| LLM 驱动的智能投顾 | 不做"问财"式的自然语言选股 |
| AI 预测模型 | 不做"预测明天涨不涨"的机器学习 |
| 智能推荐系统 | 不做"为您推荐"的功能 |
| 基本面分析平台 | 没有 PE/PB/ROE/财报等数据 |
| 舆情情感分析 | 没有新闻/公告/社交媒体数据 |

**一句话定位**：**"我们把数据算清楚，结果交给用户判断。"** 不替用户做决策，不预测涨跌，不推荐股票。

### 1.3 数据边界

**我们有的数据**：

| 表 | 字段 | 能算什么 |
|---|------|---------|
| `kline_cache` | code, name, kline_type, time_key, open, high, low, close, pe_ratio, turnover_rate, volume, turnover, change_rate, last_close | 价格、成交量、换手率、涨跌、K线形态 |
| `capital_flow_cache` | code, period_type, capital_flow_item_time, in_flow, main_in_flow, super_in_flow, big_in_flow, mid_in_flow, sml_in_flow | 资金方向、主力强度 |

**我们没有的数据**（明确不做）：L2逐笔成交、盘口挂单、龙虎榜/机构持仓、融资融券、北向资金、基本面财务、新闻舆情、期权数据。

**数据频率限制**：K线最低1分钟（不做tick/秒级）；资金流实际仅日级（API限制），因此资金流相关因子/事件**只在日线及以上**提供。

### 1.4 K线粒度支持

| K线类型 | 每日根数 | 1年根数 | 状态 |
|---------|---------|---------|------|
| K_DAY | 1 | ~250 | **启用** |
| K_WEEK | 1/5 | ~50 | **启用** |
| K_MON | 1/20 | ~12 | **启用** |
| K_60M | 4 | ~1000 | **启用** |
| K_30M | 8 | ~2000 | Phase 2 |
| K_15M | 16 | ~4000 | Phase 2 |
| K_5M | 48 | ~12000 | Phase 2 |
| K_1M | 240 | ~60000 | Phase 2 |

**规则**：先做日线+周线+月线+60分钟线，验证稳定后再扩展分钟线。

---

## 二、核心设计理念

### 2.1 五个原则

**原则一：万物皆表达式。**
MA5不是"一个算法"，而是表达式 `MA(CLOSE, 5)`。MACD金叉不是"一个信号"，而是表达式 `CROSS(MACD_DIF(CLOSE), MACD_DEA(CLOSE))`。用户看到的每个指标、每个信号，底层都是一个表达式。预置的信号只是"命名表达式"——用户可以自己写新的。

**原则二：AI写公式，人定方向。**
普通用户不需要学会DSL语法。用户用自然语言描述想要的信号，AI翻译成表达式。高深的数学算法封装在操作符中，AI知道何时使用。人负责定义规则、方向、边界和目标。

**原则三：计算图自动优化。**
多个表达式共享子表达式（比如10个信号都用到了 `MA(CLOSE, 20)`），计算图引擎自动识别并只计算一次。用户无需关心性能，引擎负责共享、缓存和增量计算。

**原则四：因子 ≠ 事件 ≠ 信号 ≠ 评测。**
四个核心概念不可混用——因子是连续数值序列，事件是因子穿越阈值的离散瞬间，信号是用户对事件的订阅配置，评测是对一组事件的统计结果。这是整个系统的数据模型基石。

**原则五：前期难，后期快。**
表达式引擎开发周期长，但一旦建成：新增信号 = 写一行表达式（不需要改代码）。用户社区可以分享因子公式。AI可以批量生成因子并自动评估。系统能力随时间指数增长。

### 2.2 架构总览

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           前端 (Browser)                                  │
│                                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────┐ │
│  │ 统计面板  │  │ 预警面板  │  │ 因子面板  │  │ 扫描面板  │  │ K线主图   │ │
│  │StatsPanel│  │AlertPanel│  │FactorPanel│ │ScanPanel │  │KLineChart │ │
│  │          │  │          │  │           │  │          │  │           │ │
│  │·因子质量 │  │·预警配置 │  │·因子库   │  │·条件选股 │  │·叠加层    │ │
│  │·任务进度 │  │·触发记录 │  │·AI创作   │  │·信号扫描 │  │·信号标记  │ │
│  │·IC/IR    │  │·实时通知 │  │·自定义   │  │·排名列表 │  │·K线形态   │ │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  └───────────┘ │
│       │              │              │              │        ↑             │
│       └──────────────┼──────────────┼──────────────┼────────┼── Overlay  │
│                      ↓              ↓              ↓        │    Store   │
│  ┌─────────────────────────────────────────────────────────────────────┐│
│  │                    ExpressionEngine (表达式引擎)                     ││
│  │                                                                     ││
│  │  ┌───────────────────────────────────────────────────────────────┐  ││
│  │  │ 表达式解析器 (Parser)                                         │  ││
│  │  │ "CROSS(MA(CLOSE,5), MA(CLOSE,20)) AND VOL > MA(VOL,5) * 2"   │  ││
│  │  │  → AST (抽象语法树) → 计算DAG                                 │  ││
│  │  └─────────────────────────────────┬─────────────────────────────┘  ││
│  │                                    ↓                                 ││
│  │  ┌───────────────────────────────────────────────────────────────┐  ││
│  │  │ 操作符库 (40+ Operators)                                      │  ││
│  │  │ 算术: add/sub/mul/div/abs/log/power                           │  ││
│  │  │ 比较: gt/lt/eq/neq/gte/lte                                    │  ││
│  │  │ 时序: ref/ma/ema/hhv/llv/std/count/every/slope/rsq/corr       │  ││
│  │  │ 条件: if/and/or/not/cross/longabove                           │  ││
│  │  │ K线: body/shadow/amplitude/is_bullish/cdl_pattern              │  ││
│  │  │ 统计: rank/zscore/quantile/beta/residual                       │  ││
│  │  │ 事件: cross_detect/spike_detect/consecutive_detect/divergence  │  ││
│  │  │ 回测: win_rate/avg_return/max_drawdown/ic/sharpe               │  ││
│  │  └───────────────────────────────────────────────────────────────┘  ││
│  │                                    ↓                                 ││
│  │  ┌───────────────────────────────────────────────────────────────┐  ││
│  │  │ 计算图执行器 (DAG Executor)                                   │  ││
│  │  │ · 子表达式共享: MA(CLOSE,20) 只算一次                          │  ││
│  │  │ · 拓扑排序: 按依赖顺序执行                                     │  ││
│  │  │ · 增量计算: 新K线只更新delta                                   │  ││
│  │  │ · 异步调度: 复杂计算不阻塞UI                                   │  ││
│  │  └───────────────────────────────────────────────────────────────┘  ││
│  └─────────────────────────────────────────────────────────────────────┘│
│                      ↑                                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐│
│  │  AI因子创作助手                                                      ││
│  │  · 自然语言 → 表达式: "MACD金叉且放量3倍" → CROSS(DIF,DEA) AND... ││
│  │  · 表达式验证: 检查语法、类型、回看偏差                              ││
│  │  · 因子解释: 把表达式翻译回自然语言描述                              ││
│  └─────────────────────────────────────────────────────────────────────┘│
└──────────────────────────────────────────────────────────────────────────┘
                          ↕ API (按需)
┌──────────────────────────────────────────────────────────────────────────┐
│                         后端 (Python)                                     │
│  · 提供K线数据 API                                                       │
│  · 后端表达式引擎 (与前端对齐，用于批量计算和大规模回测)                  │
│  · 收盘后批量扫描所有监控股票                                            │
│  · 存储: factor_value + event_log + event_evaluation + signal_subscription│
│  · WebSocket推送盘中实时触发                                              │
└──────────────────────────────────────────────────────────────────────────┘
```

### 2.3 实现策略（分阶段演进）

表达式引擎是架构目标，但实现可以分步：

**阶段一（落地期）**：算法用 Python 类实现（后端），每个算法是一个纯函数类。前端通过 API 调用获取计算结果。但接口设计按表达式引擎的模型来——算法类输入输出与未来的表达式操作符对齐，确保无缝升级。

**阶段二（引擎上线）**：TypeScript 表达式引擎在前端上线，40+ 操作符就位。内置因子全部迁移为表达式定义。后端保留 Python 引擎用于批量计算。

**阶段三（AI创作）**：AI辅助因子创作上线，LLM + 操作符目录 → 自动生成表达式。

**原则**：**"算法只写一份"**。无论哪个阶段，同一因子/算法在统计、信号、回测、扫描模块中共享同一个实现，不允许重复。

---

## 三、概念模型

### 3.1 四个核心概念

| 概念 | 定义 | 例子 | 存储位置 |
|------|------|------|---------|
| **因子 Factor** | 可计算的连续数值序列 | MA5, RSI14, VOL_RATIO_20 | `factor_value` 表 |
| **事件 Event** | 因子值穿越阈值的瞬间 | MA5 上穿 MA10, RSI14 < 30 | `event_log` 表 |
| **信号 Signal** | 用户对事件的订阅配置 | "MA5×MA10金叉" = ma_cross + params={5,10} + direction=long | `signal_subscription` 表 |
| **评测 Evaluation** | 对一组事件的胜率/收益统计 | 128次金叉，5日胜率 62% | `event_evaluation` 表 |

**这四个概念不可混用**：因子 ≠ 事件（一个是连续值，一个是离散点）；事件 ≠ 信号（一个是数据点，一个是用户配置）；信号 ≠ 评测（一个是配置，一个是统计结果）。

### 3.2 事件 = 因子值 + Filter

**事件不是独立计算的**。事件 = 已缓存的因子值 + 过滤条件。

```
MA5×MA10金叉事件 = filter(MA5 > MA10 AND LAG(MA5, 1) <= LAG(MA10, 1))
```

MA5 和 MA10 一旦算出来，金叉死叉零成本得到。用户加新事件类型 = 写个 Filter，不需要重算因子。因子值是"数据"，事件是"查询"。

### 3.3 金叉/死叉 — 同一事件的两个方向

"MA5×MA10金叉" 和 "MA5×MA10死叉" 是**同一个事件的两种方向**，不是两个独立事件，不是两个独立算法。用 `direction` 字段区分（+1 = 金叉，-1 = 死叉）。

**同样适用**：多头/空头排列（`MA_ALIGN` + direction）、N连阳/N连阴（`CONSECUTIVE` + direction）、向上/向下跳空（`GAP` + direction）、涨停/跌停（`LIMIT_MOVE` + direction）、放量1.5x/2x/3x/5x（`VOLUME_SPIKE` + multiplier）。

### 3.4 概念混淆区

| 混淆 | 区分 |
|------|------|
| 事件 vs 信号 | 事件是数据点（历史N个），信号是用户配置（订阅M个，M << N） |
| 因子值 vs 事件值 | 因子值每天都存（factor_value表），事件值仅触发那天存（event_log表，冗余字段便于追溯） |
| 评测 vs 实时统计 | 评测是预计算+缓存（event_evaluation表），实时统计是用户框选区间时临时算 |

---

## 四、表达式引擎

### 4.1 DSL 语法设计

表达式DSL融合通达信公式、TradingView Pine Script和WorldQuant FEL的优点，设计为简单直观但功能强大。

**基础语法**：

```
// 单行表达式（最后一个表达式的值为信号输出）
MA(CLOSE, 5)

// 变量赋值
ma5 = MA(CLOSE, 5)
ma20 = MA(CLOSE, 20)
CROSS(ma5, ma20)

// 多变量 + 条件组合
vol_ma = MA(VOL, 5)
spike = VOL > vol_ma * 3
trend = CLOSE > MA(CLOSE, 20)
spike AND trend AND IS_BULLISH()

// 注释
// 这是注释
/* 多行注释 */
```

**数据字段**（大小写不敏感）：

| 字段 | 含义 | 字段 | 含义 |
|------|------|------|------|
| `OPEN` / `O` | 开盘价 | `CLOSE` / `C` | 收盘价 |
| `HIGH` / `H` | 最高价 | `LOW` / `L` | 最低价 |
| `VOL` / `V` | 成交量 | `AMOUNT` | 成交额 |
| `TURNOVER` | 换手率 | `CHANGE` | 涨跌幅(%) |
| `LAST_CLOSE` | 昨收价 | `CAP_FLOW_BIG` | 大单净流入 |

### 4.2 操作符体系（8大类 40+）

#### 类别1：算术操作符

| 操作符 | 签名 | 说明 | 示例 |
|--------|------|------|------|
| `ADD` / `+` | (a, b) → number | 加法 | `CLOSE + OPEN` |
| `SUB` / `-` | (a, b) → number | 减法 | `HIGH - LOW` |
| `MUL` / `*` | (a, b) → number | 乘法 | `VOL * CLOSE` |
| `DIV` / `/` | (a, b) → number | 除法(除零安全) | `CLOSE / REF(CLOSE,1)` |
| `ABS` | (a) → number | 绝对值 | `ABS(CLOSE - OPEN)` |
| `LOG` | (a) → number | 自然对数 | `LOG(VOL + 1)` |
| `POWER` / `POW` | (a, n) → number | 幂运算 | `POWER(ret, 2)` |
| `SQRT` | (a) → number | 平方根 | `SQRT(VAR(CLOSE,20))` |
| `SIGN` | (a) → -1/0/1 | 符号 | `SIGN(CLOSE - OPEN)` |
| `MIN` / `MAX` | (a, b) → number | 取较小/较大 | `MIN(OPEN, CLOSE)` |

#### 类别2：比较操作符

| 操作符 | 签名 | 说明 |
|--------|------|------|
| `GT` / `>` | (a, b) → bool | 大于 |
| `LT` / `<` | (a, b) → bool | 小于 |
| `GTE` / `>=` | (a, b) → bool | 大于等于 |
| `LTE` / `<=` | (a, b) → bool | 小于等于 |
| `EQ` / `==` | (a, b) → bool | 等于 |
| `NEQ` / `!=` | (a, b) → bool | 不等于 |

#### 类别3：时序操作符（核心 — 沿时间轴计算）

| 操作符 | 签名 | 说明 | 示例 |
|--------|------|------|------|
| `REF` | (field, n) → number | n根前的值 | `REF(CLOSE, 1)` = 昨收 |
| `DELTA` | (field, n) → number | n根变化量 | `DELTA(CLOSE, 5)` |
| `MA` | (field, n) → number | 简单移动均线 | `MA(CLOSE, 20)` |
| `EMA` | (field, n) → number | 指数移动均线 | `EMA(CLOSE, 12)` |
| `HHV` | (field, n) → number | n根内最高值 | `HHV(HIGH, 20)` |
| `LLV` | (field, n) → number | n根内最低值 | `LLV(LOW, 60)` |
| `STD` | (field, n) → number | n根标准差 | `STD(CLOSE, 20)` |
| `SUM` | (field, n) → number | n根求和 | `SUM(VOL, 5)` |
| `COUNT` | (cond, n) → number | n根内true次数 | `COUNT(CLOSE>REF(CLOSE,1), 10)` |
| `EVERY` | (cond, n) → bool | n根内是否全true | `EVERY(CLOSE>OPEN, 3)` |
| `EXIST` | (cond, n) → bool | n根内是否至少一次true | `EXIST(VOL>MA(VOL,5)*3, 10)` |
| `SLOPE` | (field, n) → number | 线性回归斜率 | `SLOPE(CLOSE, 20)` |
| `RSQ` | (field, n) → number | R²(趋势质量) | `RSQ(CLOSE, 20)` |
| `CORR` | (a, b, n) → number | 滚动相关系数 | `CORR(CLOSE, LOG(VOL+1), 20)` |
| `HHVBARS` | (field, n) → number | 距n根内最高值距离 | `HHVBARS(HIGH, 60)` |
| `LLVBARS` | (field, n) → number | 距n根内最低值距离 | `LLVBARS(LOW, 60)` |
| `SMA` | (field, n, m) → number | 通达信SMA | `SMA(CLOSE, 9, 1)` |

#### 类别4：逻辑与条件操作符

| 操作符 | 签名 | 说明 | 示例 |
|--------|------|------|------|
| `AND` / `&&` | (a, b) → bool | 逻辑与 | `CROSS(ma5,ma20) AND spike` |
| `OR` / `\|\|` | (a, b) → bool | 逻辑或 | |
| `NOT` / `!` | (a) → bool | 逻辑非 | `NOT is_oversold` |
| `IF` | (cond, t, f) → any | 三元条件 | `IF(CLOSE>OPEN, 1, -1)` |
| `CROSS` | (a, b) → bool | a上穿b | `CROSS(MA(C,5), MA(C,20))` |
| `LONG_ABOVE` | (a, b) → bool | a持续在b之上 | `LONG_ABOVE(CLOSE, MA(C,60))` |

#### 类别5：K线特征操作符

| 操作符 | 签名 | 说明 |
|--------|------|------|
| `BODY` | () → number | K线实体: CLOSE - OPEN |
| `BODY_ABS` | () → number | 实体绝对值 |
| `BODY_RATIO` | () → number | 实体占比: \|body\| / (high-low) |
| `UPPER_SHADOW` | () → number | 上影线长度 |
| `LOWER_SHADOW` | () → number | 下影线长度 |
| `AMPLITUDE` | () → number | 振幅: (HIGH-LOW) / LAST_CLOSE |
| `IS_BULLISH` | () → bool | 是否阳线 |
| `CLOSE_POS` | () → number | 收盘位置: (C-L)/(H-L), 0~1 |
| `CDL` | (pattern_name) → -100/0/+100 | K线形态识别(TA-Lib 61种) |

#### 类别6：复合指标操作符

| 操作符 | 签名 | 说明 |
|--------|------|------|
| `MACD_DIF` / `MACD_DEA` / `MACD_HIST` | (field, fast?, slow?, signal?) → number | MACD |
| `RSI` | (field, n?) → number | RSI |
| `KDJ_K` / `KDJ_D` / `KDJ_J` | (n?, k_s?, d_s?) → number | KDJ |
| `BOLL_UP` / `BOLL_MID` / `BOLL_LOW` | (field, n?, std?) → number | 布林带 |
| `ATR` | (n?) → number | ATR |
| `OBV` | () → number | OBV能量潮 |
| `DMI_PDI` / `DMI_MDI` / `DMI_ADX` | (n?) → number | DMI |
| `WR` | (n?) → number | 威廉指标 |
| `CCI` | (n?) → number | CCI |
| `BIAS` | (field, n?) → number | 乖离率 |
| `VWAP` | () → number | VWAP |

#### 类别7：统计因子操作符（Alpha158风格）

| 操作符 | 签名 | 说明 |
|--------|------|------|
| `BETA` | (field, n) → number | 标准化斜率: SLOPE/CLOSE |
| `RESIDUAL` | (field, n) → number | 趋势残差 |
| `UP_RATIO` | (n) → number | n根内阳线比例 0~1 |
| `SUM_POS` / `SUM_NEG` | (n) → number | n根内正/负变化和 |
| `VOL_CORR` | (n) → number | 价量相关性 |
| `VOL_MOMENTUM` | (n) → number | 量能动量 |
| `VOL_CHANGE` | (n) → number | 量变化率 |

#### 类别8：回测评估操作符

| 操作符 | 签名 | 说明 |
|--------|------|------|
| `BACKTEST` | (signal_expr, hold_days) → object | 对信号做回测 |
| `WIN_RATE` | (backtest_result) → number | 胜率 |
| `AVG_RETURN` | (backtest_result) → number | 平均收益 |
| `IC` | (factor_expr, forward_days) → number | 信息系数 |
| `SHARPE` | (backtest_result) → number | 夏普比率 |
| `MAX_DD` | (backtest_result) → number | 最大回撤 |

### 4.3 表达式解析与计算图

**解析流程**：

```
用户输入 (文本 / AI生成)
    ↓
词法分析 (Lexer): 分词 → tokens
    ↓
语法分析 (Parser): tokens → AST (抽象语法树)
    ↓
语义检查 (Validator): 类型检查 / 参数校验 / 回看偏差检查
    ↓
DAG编译 (Compiler): AST → 计算DAG (识别共享子表达式)
    ↓
执行器 (Executor): 按拓扑序执行DAG，结果写入FactorPool
```

**共享子表达式优化示例**：

```
// 用户定义了3个信号:
信号1: CROSS(MA(CLOSE,5), MA(CLOSE,20)) AND VOL > MA(VOL,5) * 2
信号2: MA(CLOSE,20) > MA(CLOSE,60) AND RSI(CLOSE,14) < 70
信号3: CLOSE > BOLL_UP(CLOSE,20) AND VOL > MA(VOL,5) * 1.5

// 计算图识别共享子表达式:
共享节点A: MA(CLOSE, 5)     ← 信号1使用
共享节点B: MA(CLOSE, 20)    ← 信号1、2使用 (只算1次)
共享节点C: MA(CLOSE, 60)    ← 信号2使用
共享节点D: MA(VOL, 5)       ← 信号1、3使用 (只算1次)

// 实际计算: 共享后约10次计算 vs 不共享约14次
```

**DAG数据结构**：

```typescript
interface ExpressionDAG {
  nodes: DAGNode[];
  roots: string[];           // 最终输出节点ID列表
  executionOrder: string[];  // 拓扑排序后的执行顺序
}

interface DAGNode {
  id: string;                // "node_ma_close_20"
  operator: string;          // "MA"
  args: (string | number | boolean)[];
  resultType: 'number' | 'bool' | 'series' | 'events' | 'backtest';
  status: 'pending' | 'computing' | 'done' | 'error';
  result?: Float64Array | Uint8Array;
  cachedAt?: number;
  sharedBy: string[];        // 哪些信号表达式用到此节点
  estimatedMs: number;
}
```

### 4.4 前端实现方案

```typescript
class ExpressionEngine {
  private operatorRegistry = new Map<string, OperatorDef>();
  private dagCache = new Map<string, DAGNode>();

  /** 解析表达式文本 → AST */
  parse(expression: string): ASTNode { ... }
  /** 编译AST → 执行DAG (含共享子表达式优化) */
  compile(ast: ASTNode, context: ExpressionContext): ExpressionDAG { ... }
  /** 执行DAG → 结果 */
  execute(dag: ExpressionDAG, klines: KLineDataPoint[]): ExecutionResult { ... }
  /** 一步到位: 解析+编译+执行 */
  evaluate(expression: string, klines: KLineDataPoint[]): ExecutionResult { ... }
  /** 增量执行: 只计算最新1根K线的更新 */
  incrementalEval(dag: ExpressionDAG, newBar: KLineDataPoint[]): IncrementalResult { ... }
}
```

**操作符注册**：

```typescript
interface OperatorDef {
  name: string;
  arity: number;             // 参数个数, -1=可变
  argTypes: ('number' | 'bool' | 'series' | 'field')[];
  returnType: 'number' | 'bool' | 'series';
  compute: (args: TypedArray[], params: number[]) => TypedArray;
  incremental?: (prevResult: TypedArray, newArgs: number[]) => number;
  costPerK: number;          // 预估耗时 ms/千根K线
  category: 'arithmetic' | 'comparison' | 'timeseries' | 'logic' | 'kline' | 'indicator' | 'stat' | 'backtest';
  description: string;       // 给AI用
  examples: string[];
}
```

### 4.5 后端对齐

后端Python实现一份相同的表达式引擎，确保：同一条表达式在前后端产生完全相同的结果；后端用numpy/pandas加速，处理大规模批量计算；前端优先（实时交互），后端兜底（批量/大规模回测）。

---

## 五、因子库

### 5.1 设计思路

内置因子库 = 一组**命名表达式**。它们不是硬编码的函数，而是预定义的表达式模板。用户可以查看任何一个内置因子的表达式源码，学习写法，然后修改参数创造自己的变体。

### 5.2 精选起始因子（29个，A股最实用）

> 精选对A股最有效的因子作为起始集。不追求数量，覆盖5-6个类别即可。表达式引擎上线后可无限扩展。

#### A. 价格动量（8个）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 1 | `MA5` | 5日均线 | close | MA值 | period=5 |
| 2 | `MA10` | 10日均线 | close | MA值 | period=10 |
| 3 | `MA20` | 20日均线 | close | MA值 | period=20 |
| 4 | `MA60` | 60日均线 | close | MA值 | period=60 |
| 5 | `ROC_5` | 5日变化率 | close | 百分比 | period=5 |
| 6 | `ROC_20` | 20日变化率 | close | 百分比 | period=20 |
| 7 | `BIAS_5` | 5日乖离率 | close, MA5 | 百分比 | period=5 |
| 8 | `CLOSE_POS_60` | 60日价格位置 | close, high60, low60 | 0~1 | period=60 |

#### B. K线形态（5个）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 9 | `KLEN` | 振幅 | high, low, open | 百分比 | - |
| 10 | `KMID` | 实体涨跌幅 | close, open | 百分比 | - |
| 11 | `KUP` | 上影线比例 | high, open, close | 百分比 | - |
| 12 | `KLOW` | 下影线比例 | low, open, close | 百分比 | - |
| 13 | `DOJI` | 十字星识别 | open, close, high, low | 0/1 | threshold=0.1% |

#### C. 成交量（5个）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 14 | `VOL_MA5` | 5日均量 | volume | 数值 | period=5 |
| 15 | `VOL_MA20` | 20日均量 | volume | 数值 | period=20 |
| 16 | `VOL_RATIO_5` | 5日量比 | volume, VOL_MA5 | 比例 | period=5 |
| 17 | `VOL_RATIO_20` | 20日量比 | volume, VOL_MA20 | 比例 | period=20 |
| 18 | `VOL_TREND_5_20` | 量能趋势 | VOL_MA5, VOL_MA20 | 比例 | - |

#### D. 波动率（4个）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 19 | `ATR_14` | 14日真实波幅 | high, low, close | 数值 | period=14 |
| 20 | `STD_20` | 20日波动率 | close | 百分比 | period=20 |
| 21 | `HL_RATIO` | 日内波幅比 | high, low, close | 百分比 | - |
| 22 | `MAX_DD_20` | 20日最大回撤 | close | 百分比 | period=20 |

#### E. 技术指标（5个）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 23 | `RSI_14` | 14日RSI | close | 0~100 | period=14 |
| 24 | `MACD_DIF` | MACD快线 | close | 数值 | fast=12, slow=26 |
| 25 | `MACD_DEA` | MACD慢线 | MACD_DIF | 数值 | signal=9 |
| 26 | `KDJ_K` | KDJ的K值 | high, low, close | 0~100 | n=9, m1=3 |
| 27 | `KDJ_D` | KDJ的D值 | KDJ_K | 0~100 | m2=3 |

#### F. 资金流（2个，仅日线）

| # | 因子ID | 中文名 | 输入 | 输出 | 默认参数 |
|---|--------|--------|------|------|---------|
| 28 | `MAIN_INFLOW_5` | 5日主力净流入 | capital_flow_cache | 数值 | period=5 |
| 29 | `MAIN_INFLOW_RATIO_5` | 5日主力资金强度 | MAIN_INFLOW_5, turnover | 比例 | period=5 |

### 5.3 扩展因子库目标（66+）

表达式引擎上线后，29个起始因子将通过操作符组合扩展至66+个命名表达式：

| 分类 | 目标数量 | 代表因子 |
|------|---------|---------|
| 均线交叉 | 8 | MA金叉(5×20/5×60/10×20...)、MACD金叉、KDJ金叉 |
| 多线穿越 | 3 | 一阳穿三线/四线/五线 |
| 动量/趋势 | 8 | 连续N阳线/阴线、趋势加速、动量衰竭 |
| 波动率 | 6 | 布林缩口突破、ATR极值、蓄力爆发 |
| 量价 | 6 | 放量突破(1.5x/2x/3x/5x)、量价背离 |
| 超买超卖 | 5 | RSI/KDJ/WR极值、布林带外 |
| 背离 | 4 | MACD/RSI底背离/顶背离 |
| K线形态 | 12 | 锤子线、射击之星、吞没、晨星、昏星... |
| 统计因子 | 8 | 趋势质量(BETA+RSQ)、阳线比例极值 |
| 复合策略 | 6 | 综合买入信号、底部反转 |

### 5.4 因子命名规范

**规则**：全大写 + 下划线（不用驼峰）；周期后缀用 `_N` 或 `_MA_N`；纯因子不含方向（方向属于事件层）。

### 5.5 因子数据结构

```typescript
interface FactorDefinition {
  id: string;                  // "macd_golden_cross"
  name: string;                // "MACD金叉"
  expression: string;          // DSL表达式文本
  category: string;            // 分类
  description: string;         // 自然语言描述
  tags: string[];              // 标签
  author: 'builtin' | 'user' | 'ai';
  popularity: number;          // 使用次数
  avgIC?: number;              // 全市场平均IC
  evaluations?: Map<string, FactorEvaluation>;
}
```

---

## 六、事件检测层

### 6.1 10个事件类型

| # | 事件ID | 中文名 | 依赖因子 | direction | 触发条件 |
|---|--------|--------|---------|-----------|---------|
| 1 | `MA_CROSS` | 均线交叉 | MA(fast), MA(slow) | +1=金叉, -1=死叉 | 短均线上穿/下穿长均线 |
| 2 | `MA_ALIGN` | 均线排列 | MA5, MA10, MA20, MA60 | +1=多头, -1=空头 | 短>中>长排列 |
| 3 | `VOLUME_SPIKE` | 放量 | VOL_RATIO_20 | 0(中性) | VOL_RATIO_20 >= multiplier |
| 4 | `CONSECUTIVE` | 连续阳/阴 | close, close.shift(1) | +1=连阳, -1=连阴 | 连续N根涨/跌 |
| 5 | `GAP` | 跳空 | open, close.shift(1) | +1=向上, -1=向下 | open > high.shift(1) |
| 6 | `RSI_THRESHOLD` | RSI阈值 | RSI_14 | 0(中性) | RSI<30(超卖) / RSI>70(超买) |
| 7 | `MACD_CROSS` | MACD交叉 | MACD_DIF, MACD_DEA | +1=金叉, -1=死叉 | DIF上穿/下穿DEA |
| 8 | `KDJ_CROSS` | KDJ交叉 | KDJ_K, KDJ_D | +1=金叉, -1=死叉 | K上穿/下穿D |
| 9 | `LIMIT_MOVE` | 涨停/跌停 | change_rate | +1=涨停, -1=跌停 | change_rate >= 阈值 |
| 10 | `BOLL_BREAK` | 布林突破 | MA20, STD20 | +1=上破, -1=下破 | close > MA20 + 2*STD20 |

**事件总数10个**，每个可有不同参数，实际可产生数百种事件实例。

### 6.2 sub_type 命名规范

| 事件ID | sub_type 示例 | 中文名 |
|--------|--------------|--------|
| `MA_CROSS` | `golden_cross`, `death_cross` | 金叉, 死叉 |
| `VOLUME_SPIKE` | `mild_1.5x`, `moderate_2x`, `heavy_3x`, `extreme_5x` | 轻度/中度/重度/极端放量 |
| `CONSECUTIVE` | `n_bull_N`, `n_bear_N` | N连阳, N连阴 |
| `LIMIT_MOVE` | `limit_up`, `limit_down` | 涨停, 跌停 |

**规则**：全小写 + 下划线；方向用单词（golden/death、bullish/bearish、up/down）；倍数用 `Nx` 格式。

### 6.3 direction 字段规则

| 值 | 含义 | 用户订阅配置 |
|---|------|-------------|
| +1 | 看多（金叉/多头/涨停/向上跳空） | `direction=long` → 只收+1事件 |
| -1 | 看空（死叉/空头/跌停/向下跳空） | `direction=short` → 只收-1事件 |
| 0 | 中性（RSI阈值、放量倍数） | `direction=both` → 同时收+1和-1 |

### 6.4 A股涨跌停阈值（按板块）

| 板块 | 代码前缀 | 涨跌停幅度 | 检测阈值 |
|------|---------|----------|---------|
| 主板 | 60/00 开头 | 10% | 9.5% |
| 创业板 | 30 开头 | 20% | 19.5% |
| 科创板 | 68 开头 | 20% | 19.5% |
| 北交所 | 8 开头 | 30% | 29.5% |

**规则**：先按股票代码前缀判断板块，再用对应阈值。

### 6.5 事件操作符（表达式引擎层）

事件检测在表达式引擎中封装为高级操作符，内部仍然是表达式实现：

| 操作符 | 输出 | 说明 |
|--------|------|------|
| `CROSS_DETECT(a, b)` | 事件列表 [{time, direction, angle, strength}] | 交叉检测(含角度/力度) |
| `MULTI_CROSS(open, close, ma1, ...)` | 事件列表 [{time, crossed_count, lines[]}] | 一阳穿多线 |
| `CONSECUTIVE(cond, min_n)` | 事件列表 [{time, count, start, end}] | 连续条件 |
| `DIVERGENCE(price, indicator, lookback)` | 事件列表 [{time, type:'bull'/'bear'}] | 背离检测 |
| `SPIKE_DETECT(vol, vol_ma, min_ratio)` | 事件列表 [{time, ratio}] | 放量检测 |
| `EXTREME_DETECT(value, window)` | 事件列表 [{time, type:'high'/'low'}] | 极值检测 |
| `ALIGNMENT(line1, line2, ..., lineN)` | 事件列表 [{time, type:'bull'/'bear'}] | 多线排列 |
| `SQUEEZE(width, threshold)` | 事件列表 [{time, level, duration}] | 收缩检测 |
| `CDL_PATTERN(pattern_name)` | 事件列表 [{time, pattern, signal_value}] | K线形态(TA-Lib 61种) |

### 6.6 CROSS_DETECT 详细输出

```typescript
interface CrossEvent {
  time_key: string;
  bar_index: number;
  direction: +1 | -1;         // +1=上穿, -1=下穿
  
  // 交叉角度 (衡量力度)
  angle: number;               // 度, |angle|>5°=strong, 2-5°=moderate, <2°=weak
  strength: 'strong' | 'moderate' | 'weak';
  
  // 交叉时的数值
  values: { a: number; b: number; diff: number; diff_pct: number };
  
  // 上下文
  context: {
    prior_trend_a: 'up' | 'down' | 'flat';
    prior_trend_b: 'up' | 'down' | 'flat';
    bars_since_last_cross: number;
    is_bullish_bar: boolean;
    bar_volume_ratio: number;  // 当根量/5日均量
  };
}
```

角度计算：`angle = atan(normSlopeA - normSlopeB) × (180/π)`，其中 `normSlope = (value[i] - value[i-2]) / 2 / price × 100`。

---

## 七、AI辅助因子创作

### 7.1 工作流程

```
用户自然语言描述
    ↓
"我想找那种缩量下跌后突然放量突破的信号，
 要求突破20日高点，成交量至少是5日均量的2倍"
    ↓
AI 理解意图，选择操作符
    ↓
生成表达式:
  vol_ma5 = MA(VOL, 5)
  shrink = EVERY(VOL < vol_ma5 * 0.7, 3)       // 连续3天缩量
  decline = EVERY(CLOSE < REF(CLOSE,1), 3)       // 连续3天下跌
  breakout = CLOSE >= HHV(HIGH, 20)              // 突破20日最高
  vol_spike = VOL > vol_ma5 * 2                  // 放量2倍以上
  SIGNAL: shrink AND decline AND breakout AND vol_spike
    ↓
引擎验证: 语法正确 ✓ 类型匹配 ✓ 无回看偏差 ✓
    ↓
引擎执行回测: 在用户当前查看的股票上跑一遍
    ↓
展示结果 + 用户操作: [保存到因子库] [调整参数] [应用到预警]
```

### 7.2 AI Prompt 工程

AI创作因子的关键是给LLM提供操作符目录+示例。**不需要训练模型**，只需要系统提示词：

```
你是一个量化因子公式专家。根据用户的自然语言描述，生成因子表达式。

## 可用操作符
[40+操作符的完整列表，含签名和示例]

## 数据字段
OPEN, HIGH, LOW, CLOSE, VOL, AMOUNT, TURNOVER, CHANGE, LAST_CLOSE

## 约束
- 不能使用未来数据(REF负数参数)
- 窗口参数必须为正整数
- 表达式输出: 布尔值(true=触发信号) 或 数值(因子值)

## 用户描述:
{user_input}
```

### 7.3 AI辅助的三种模式

| 模式 | 用户输入 | AI输出 | 适用场景 |
|------|---------|--------|---------|
| 描述→信号 | "MACD金叉且RSI低于30" | 表达式 | 创建新信号 |
| 解释因子 | 选中一个因子点"解释" | 自然语言描述 | 理解已有因子 |
| 优化参数 | "这个信号的胜率能优化吗" | 调整后的表达式 | 改进现有信号 |

### 7.4 AI辅助的边界（明确）

AI辅助是**创作工具**，不是面向用户的查询接口：
- **做**：帮用户把自然语言翻译成表达式、解释已有因子、优化参数
- **不做**："问财"式自然语言选股、AI预测/推荐、代替用户做投资决策

---

## 八、因子质量评估体系

### 8.1 评估指标（借鉴WorldQuant/Qlib/Alphalens）

```typescript
interface FactorQualityReport {
  // ═══ 基础回测 ═══
  backtest: {
    hold_periods: number[];      // [5, 10, 20, 60]
    results: Record<number, {
      total_signals: number;
      win_rate: number;          // 胜率%
      avg_return: number;        // 平均收益%
      median_return: number;     // 中位收益%
      profit_loss_ratio: number; // 盈亏比
      max_gain: number;          // 最大浮盈
      max_dd: number;            // 最大浮亏
    }>;
  };
  
  // ═══ 因子质量指标 ═══
  factor_quality: {
    ic: {
      mean: number;              // IC均值 (>0.03有效, >0.05优秀)
      std: number;
      ir: number;                // IC均值/IC标准差 (>0.5好)
      positive_rate: number;     // IC>0占比 (>60%稳定)
    };
    quantile_returns: {
      q1: number; q2: number; q3: number; q4: number; q5: number;
      long_short: number;        // q5 - q1 (多空收益)
      monotonicity: number;      // 单调性 0~1
    };
    signal_decay: {
      best_hold_period: number;
      half_life: number;
      max_effective_period: number;
    };
  };
  
  // ═══ 市场环境适应性 ═══
  regime: {
    bull: { win_rate: number; avg_return: number; signal_count: number };
    bear: { win_rate: number; avg_return: number; signal_count: number };
    sideways: { win_rate: number; avg_return: number; signal_count: number };
  };
  
  // ═══ 信号时间线 ═══
  timeline: { time_key: string; forward_5d: number; forward_10d: number; forward_20d: number }[];
  
  // ═══ 信号独立性 ═══
  independence: {
    correlations: { factor_id: string; corr: number }[];
    is_redundant: boolean;       // 是否与已有因子相关性>0.8
  };
}
```

### 8.2 评测规则

**胜率定义**：事件触发后持有N根K线，收盘价 > 触发时收盘价 → 胜。触发价 = 事件所在K线的 `close`，持有N期后价格 = 第N+1根K线的 `close`。

**持有期（按K线类型）**：

| K线类型 | 默认持有期（根数） |
|---------|------------------|
| 日线 | 5, 10, 20, 60 |
| 周线 | 4, 8, 12, 24 |
| 月线 | 3, 6, 12 |
| 60分钟线 | 8, 24, 48, 96 |

**样本下限**：

| 样本数 | 显示规则 |
|-------|---------|
| sample_size < 5 | **不显示胜率**（避免误导），仍显示"样本数: N" |
| 5 ≤ sample_size < 20 | 显示胜率但标注"样本不足" |
| sample_size ≥ 20 | 正常显示 |

**评测结果存储**：每条评测 = `(code, kline_type, feature_id, params_hash, hold_period) → evaluation`。同一组合只存一条，覆盖更新。

### 8.3 IC (信息系数) 计算

对于数值型因子：对每个时间点的因子值和未来N日收益计算 rank correlation (Spearman)，IC = 所有时间点的相关系数均值。

对于布尔型信号：触发日 factor_value = 1, 非触发日 factor_value = 0，IC退化为 point-biserial correlation。IC 作为可选指标，优先保证胜率和盈亏比。

---

## 九、计算引擎

### 9.1 离线 vs 在线

| 维度 | 离线 (Offline) | 在线 (Online) |
|------|---------------|---------------|
| 时机 | 加载股票时、用户订阅时 | 新K线到达时 |
| 范围 | 全量历史因子 + 全量历史事件 | 增量更新最新因子值 + 检测最新事件 |
| 存储 | DB (factor_value + event_log) | 内存 (IndicatorCache) |
| 耗时容忍 | 几秒（可后台） | < 5ms（必须快） |
| 触发 | 用户订阅、加载股票 | WebSocket K线推送 |

**规则**：离线计算结果必须持久化到数据库；在线计算结果可以只存内存；全量计算必须异步；查表操作可以同步；实时检测必须同步。

### 9.2 性能边界

| 场景 | 性能要求 | 说明 |
|------|---------|------|
| 日线 5年 × 60因子 | < 200ms | 一次性后台计算 |
| 1分钟线 1年 × 60因子 | < 10s | 后台计算，前端不阻塞 |
| 实时检测单根K线 × 15算法 | < 5ms | 必须快 |
| 拉取因子值 | < 50ms | 查表 |
| 拉取事件列表 | < 30ms | 查表 |
| 拉取评测结果 | < 30ms | 查表 |

### 9.3 前后端分工

| 场景 | 位置 | 原因 |
|------|------|------|
| 当前股票全量计算 | **前端** | K线数据已在内存 |
| 当前股票增量更新 | **前端** | 每根新K线<1ms |
| 其他股票后台批量 | **后端** | 前端只算当前股票 |
| 大规模回测(>1000事件) | **后端** | numpy批量更快 |
| 全市场扫描 | **后端** | 需要跨股票数据 |
| 因子质量评估 | **后端** | 需要跨时间统计 |

### 9.4 异步任务队列

```typescript
class ComputationEngine {
  private engine: ExpressionEngine;
  private pool: FactorPool;
  private taskQueue: TaskQueue;
  
  /** 加载股票时: 批量计算所有启用的因子 */
  async computeForStock(code, granularity, klines) {
    const factors = this.factorLibrary.getEnabled(code, granularity);
    const megaDAG = this.engine.compileMulti(factors.map(f => f.expression));
    const task = this.taskQueue.createTask(code, granularity, megaDAG);
    for (const node of megaDAG.executionOrder) {
      if (task.cancelled) break;
      const result = this.engine.executeNode(node, klines);
      this.pool.set(code, granularity, node.id, result);
      task.reportProgress(node, performance.now() - start);
    }
  }
  
  /** 新K线到达时: 增量更新 */
  incrementalUpdate(code, granularity, newBar) {
    const dag = this.pool.getDAG(code, granularity);
    for (const nodeId of dag.executionOrder) {
      const newValue = this.engine.incrementalCompute(node, newBar);
      this.pool.appendValue(code, granularity, nodeId, newValue);
    }
    // 检查新事件 → 预警检查
    const newEvents = this.pool.getNewEvents(code, granularity);
    for (const event of newEvents) this.alertChecker.check(code, granularity, event);
  }
}
```

---

## 十、因子池 (Factor Pool)

```typescript
class FactorPool {
  /** 存储: code → granularity → factorId → result */
  private data: Map<string, Map<string, Map<string, FactorResult>>>;
  /** DAG缓存: code → granularity → compiledDAG */
  private dagCache: Map<string, Map<string, ExpressionDAG>>;
  
  // 读取
  getValue(code, gran, factorId): Float64Array | null;
  getEvents(code, gran, factorId): DetectedEvent[] | null;
  getBacktest(code, gran, factorId): FactorQualityReport | null;
  
  // 写入
  setValue(code, gran, factorId, value): void;
  appendValue(code, gran, factorId, newValue): void;  // 增量追加
  setEvents(code, gran, factorId, events): void;
  setBacktest(code, gran, factorId, report): void;
  
  // 查询
  getAllEvents(code, gran): { factorId, event }[];
  getNewEvents(code, gran): { factorId, event }[];  // 最新K线触发
  
  // 管理
  clearStock(code, gran?): void;
}
```

---

## 十一、订阅与预计算

### 11.1 订阅数据结构

```python
@dataclass
class SignalSubscription:
    code: str                    # 股票代码
    kline_type: str              # K线类型
    feature_id: str              # 算法/事件ID
    params: dict                 # 参数 {"fast": 5, "slow": 10}
    params_hash: str             # 参数哈希（去重用）
    direction: str               # "long" / "short" / "both"
    alert_type: str              # "popup" / "notification" / "silent"
    enabled: bool = True
    created_at: str
```

### 11.2 订阅规则

**重复订阅**：`(code, kline_type, feature_id, params_hash, direction)` 完全一致 → 不创建新订阅，静默忽略。`direction` 不同或 `params` 不同 → 视为独立订阅。

**参数变更**：视为"取消旧订阅 + 新订阅"。旧订阅的预计算任务继续在后台跑（结果可能还有用），新订阅触发新预计算。

**取消订阅**：删除订阅记录，但不取消正在跑的旧预计算任务，已计算的结果保留在数据库（可复用）。

### 11.3 预计算触发规则

**触发**：用户新增订阅、用户修改参数、新股票被加载、每日收盘后批量更新、用户手动重算。

**不触发**：用户切换K线周期查看、切换统计指标、查看历史事件、切换股票查看、实时检测。

### 11.4 任务去重与调度

**去重**：同一 `(code, kline_type, feature_id, params_hash)` 已有结果 → 不重算。唯一例外：用户手动"重新计算"。

**优先级**（高→低）：用户当前查看的股票 → 新增订阅的股票 → 已订阅但未查看的股票 → 收盘后批量更新。

**取消规则**：切换股票 → 不取消旧任务；关闭应用 → 全部取消；取消/修改订阅 → 不取消旧任务。理由：保留历史结果，下次切换回来时直接用。

### 11.5 任务失败处理

| 失败类型 | 处理 |
|---------|------|
| 数据缺失 | 标记"无数据"，不重试 |
| 算法异常 | 记录日志，允许手动重试 |
| 系统错误 | 自动重试3次，失败后标记 |
| 用户取消 | 标记"已取消"，不重试 |

---

## 十二、预警系统

### 12.1 基于表达式的预警

```typescript
interface AlertRule {
  id: string;
  code: string;
  name: string;                    // "MACD金叉+放量"
  expression: string;              // "CROSS(MACD_DIF(CLOSE), MACD_DEA(CLOSE)) AND VOL > MA(VOL,5) * 2"
  factorId?: string;               // 或引用因子库中的因子
  granularity: string;             // "K_DAY" / "K_60M" / ...
  actions: {
    notify: boolean;
    mark_on_chart: boolean;
    sound: boolean;
  };
  enabled: boolean;
}
```

### 12.2 实时检测流程

```
WebSocket收到新K线 → incrementalUpdate()
    ↓
DAG增量执行 → 检查所有启用的alert规则表达式的最新值
    ↓
某个alert expression在最新K线为true → 触发
    ↓
actions: 通知 + K线标记 + 声音 → 保存到 signal_history
```

### 12.3 推送去重

**规则**：同一 `(code, kline_type, feature_id, params_hash, sub_type)` 在 cooldown 期内不重复推送。默认 **cooldown = 5根K线**。cooldown 内的事件仍记录到 event_log，但不推送。理由：避免同一信号反复触发刷屏。

### 12.4 推送消息格式

```json
{
    "type": "signal_alert",
    "data": {
        "code": "SH600519",
        "name": "贵州茅台",
        "kline_type": "K_DAY",
        "feature_id": "MA_CROSS",
        "sub_type": "golden_cross",
        "direction": 1,
        "params": {"fast": 5, "slow": 10},
        "time_key": "2026-06-13",
        "price": 1856.0,
        "factor_value": { "MA5": 1850.2, "MA10": 1848.5 },
        "evaluations": {
            "5":  {"sample_size": 128, "win_rate": 62.0, "avg_return": 1.2},
            "10": {"sample_size": 128, "win_rate": 58.0, "avg_return": 1.8},
            "20": {"sample_size": 128, "win_rate": 55.0, "avg_return": 2.5}
        }
    }
}
```

---

## 十三、K线叠加层

### 13.1 表达式驱动的叠加

K线叠加层的数据源全部来自因子池：

```typescript
interface FactorVisualization {
  factorId: string;
  overlays: ({
    type: 'line';               // 线条 (均线、布林带等)
    source: string;
    color: string;
    lineWidth: number;
    pane: number;                // 0=主图, 1+=副图
  } | {
    type: 'marker';              // 标记 (交叉点、形态等)
    source: string;
    position: 'above' | 'below';
    color: string;
    shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
    size: number;
  })[];
}
```

### 13.2 内置可视化规则

| 表达式类型 | 默认可视化 | 位置 | 颜色 |
|-----------|-----------|------|------|
| MA(CLOSE,N) | 线条 | 主图 | 按N区分颜色 |
| BOLL_* | 三条线条 | 主图 | 上=红/中=灰/下=绿 |
| MACD_HIST | 柱状图 | 副图 | 红正绿负 |
| RSI | 线条+超买超卖线 | 副图 | 蓝线+80/20红线 |
| CROSS_DETECT(direction=+1, strong) | 红色向上箭头(大) | K线下方 | #FF4444 |
| CROSS_DETECT(direction=-1) | 绿色向下箭头 | K线上方 | 绿系 |
| MULTI_CROSS(≥4) | 金色星形(大) | K线下方 | #FFD700 |
| SPIKE_DETECT(≥3x) | 紫色圆圈(大) | 成交量柱顶 | #9B59B6 |
| DIVERGENCE(bull) | 青色菱形 | K线下方 | #00BCD4 |
| CDL('hammer')==100 | 红色三角 | K线下方 | 红 |

---

## 十四、跨股票扫描

### 14.1 扫描表达式

扫描 = 一个布尔表达式 + 股票池 + 排序：

```typescript
interface ScanRequest {
  universe: string[];              // 股票代码列表
  expression: string;              // "VOL > MA(VOL,5)*3 AND IS_BULLISH()"
  sort_by?: string;                // "VOL/MA(VOL,5)" 或 "RSI(CLOSE,14)"
  sort_order: 'asc' | 'desc';
  limit: number;
}
```

扫描在后端执行：对universe中的每只股票取最新数据，运行表达式，过滤+排序。

---

## 十五、追溯体系

### 15.1 追溯链路

```
用户看到的任何数字
    ↓
[Step 1] 数字来自哪个表 (event_evaluation / event_log / factor_value)
    ↓
[Step 2] 关联的 event_id / time_key
    ↓
[Step 3] 回到 kline_cache 对应的K线行
    ↓
[Step 4] kline_cache 是唯一的"真相源"
```

### 15.2 追溯链路示例

**统计面板"5日胜率 62%"**：
```
event_evaluation 表 (code, kline_type, feature_id, params_hash, hold_period=5)
→ event_ids_json → ["ev_001", "ev_002", ...]
→ event_log 表 (event_id IN [...])
→ time_key → ["2024-06-08", "2024-05-22", ...]
→ kline_cache 表 → 完整K线数据
```

**信号弹窗"MA5×MA10金叉"**：
```
event_log 表 (feature_id="MA_CROSS", sub_type="golden_cross")
→ time_key → 触发时点
→ factor_value → {"MA5": 1850.2, "MA10": 1848.5}
→ factor_value 表完整序列 (用于画K线副图)
```

### 15.3 追溯深度要求

| 数字类型 | 最小追溯深度 |
|---------|------------|
| 统计面板的胜率 | → 至少1个具体事件 + K线 |
| 区间统计的均值 | → 至少1根具体K线 |
| 信号的触发价 | → 1根具体K线 |
| 因子值 | → 1根具体K线 |

**规则**：每个数字至少能追溯到1根K线，不允许"无法解释"的数字，不允许"硬编码"的魔数。

### 15.4 追溯UI规则

所有统计数字旁有"→定位"按钮；点击弹窗显示明细+列表+跳转K线；明细表可导出CSV。

---

## 十六、统计聚合规则

### 16.1 价格统计

当前价、平均价、最高/低价、价格标准差、中位数、区间涨跌幅、偏度、峰度。异常值处理：close=0或NaN排除，数据长度<2不计算涨跌幅。

### 16.2 成交量统计

总量、均量、最大/小量、量比（volume[-1]/mean(volume)，均量=0时为0）、成交量MA5/10/20（不足N根用可用数据）。

### 16.3 涨跌统计

平均涨跌幅、最大涨/跌幅、上涨/下跌/平盘天数、胜率、涨停/跌停次数。涨停阈值按板块区分（见 §6.4）。

### 16.4 换手率统计

平均/最大/最小换手率、标准差、高/低换手天数（mean ± std为界）。

### 16.5 量价关系统计

量价相关系数（至少10根）、1.5x/2x/3x/5x放量次数、价涨量增/缩天数、价跌量增/缩天数。

### 16.6 资金流统计（仅日线）

累计净流入、主力累计净流入、超大/大/中/小单净流入、净流入天数、主力资金强度。

### 16.7 风险指标

夏普比率（rf=2%/年）、最大回撤（滚动算）、年化波动率（std×√252×100）、盈亏比。

---

## 十七、错误处理规则

### 17.1 数据缺失

| 场景 | 处理 |
|------|------|
| 某只股票无K线数据 | 不计算，不订阅；提示"无数据" |
| 某K线OHLCV缺失 | 用前一根填充（标记"填充值"） |
| 某K线全部缺失 | 跳过该点，不参与计算 |
| 资金流数据缺失 | 资金流相关因子/事件不可用（仅日线） |

### 17.2 因子值为空

| 场景 | 处理 |
|------|------|
| 单点NaN | 评测中排除该点；区间统计中用0或跳过 |
| 整列NaN（数据不足） | 该因子标记"不可用"，继续其他因子 |
| 首N个点NaN（周期未满） | 正常现象，不报错 |

### 17.3 跨日/跨月/跨年切换

K线数据按自然日/月/年切换；滚动窗口因子在切换时重置（不跨自然周期）；评测结果保留（不因跨年而失效）；事件log保留（永久）。

### 17.4 参数边界检查

| 参数 | 边界 |
|------|------|
| 周期 (period) | 2 ~ 500 |
| 倍数 (multiplier) | 1.0 ~ 100.0 |
| 持有期 (hold_period) | 1 ~ 1000 |

超出边界的参数 → 拒绝配置，提示用户。

---

## 十八、文件结构

```
frontend/src/
├── core/
│   └── expression-engine/          # 表达式引擎 (核心)
│       ├── lexer.ts                # 词法分析器
│       ├── parser.ts               # 语法分析器 (tokens → AST)
│       ├── validator.ts            # 语义检查 (类型/参数/回看偏差)
│       ├── compiler.ts             # AST → DAG (共享子表达式优化)
│       ├── executor.ts             # DAG执行器 (全量+增量)
│       ├── operators/              # 操作符实现
│       │   ├── arithmetic.ts       # 算术
│       │   ├── comparison.ts       # 比较
│       │   ├── timeseries.ts       # 时序
│       │   ├── logic.ts            # 逻辑
│       │   ├── kline.ts            # K线特征
│       │   ├── indicators.ts       # 复合指标
│       │   ├── statistics.ts       # 统计因子
│       │   ├── events.ts           # 事件检测
│       │   └── backtest.ts         # 回测评估
│       └── types.ts                # AST/DAG/Operator 类型定义
├── factors/
│   ├── builtin/                    # 内置因子库 (命名表达式)
│   │   ├── price_momentum.yaml     # 价格动量 (8个)
│   │   ├── kline_pattern.yaml      # K线形态 (5个)
│   │   ├── volume.yaml             # 成交量 (5个)
│   │   ├── volatility.yaml         # 波动率 (4个)
│   │   ├── technical.yaml          # 技术指标 (5个)
│   │   ├── capital_flow.yaml       # 资金流 (2个, 仅日线)
│   │   └── extended/               # 扩展因子 (表达式引擎上线后)
│   │       ├── ma_crossover.yaml   # 均线交叉扩展
│   │       ├── momentum.yaml       # 动量/趋势扩展
│   │       ├── composite.yaml      # 复合策略
│   │       └── divergence.yaml     # 背离类
│   └── factorLibrary.ts            # 因子库管理
├── stores/
│   ├── useFactorPoolStore.ts       # 因子池 (Zustand)
│   └── useTaskQueueStore.ts        # 任务队列状态
├── services/
│   ├── computationEngine.ts        # 计算引擎 (DAG调度)
│   ├── alertService.ts             # 预警服务
│   └── scanService.ts              # 扫描服务 (后端API)
├── ai/
│   ├── factorComposer.ts           # AI因子创作 (LLM接口)
│   └── prompts/
│       └── operator_catalog.md     # 操作符目录 (LLM prompt)
├── features/
│   ├── factors/
│   │   ├── FactorPanel.tsx         # 因子管理面板
│   │   ├── FactorEditor.tsx        # 因子表达式编辑器
│   │   ├── AIFactorComposer.tsx    # AI因子创作UI
│   │   └── FactorQualityReport.tsx # 因子质量报告
│   ├── alerts/
│   │   ├── AlertConfigPanel.tsx    # 预警配置面板
│   │   └── TriggerHistory.tsx      # 触发历史
│   ├── scan/
│   │   └── ScanPanel.tsx           # 扫描面板
│   └── stats/
│       └── TaskProgressPanel.tsx   # 计算任务进度
└── types/
    └── expression.ts               # 表达式相关类型
```

---

## 十九、与现有代码的整合

| 现有文件 | 整合方式 |
|---------|---------|
| `indicatorRegistry.ts` (19个指标) | 保留算法实现，包装为表达式操作符 |
| `alert_evaluator.py` (后端指标) | 后端表达式引擎复用其计算逻辑 |
| `alert_engine.py` (轮询引擎) | 改为表达式引擎驱动 |
| `useStatsOverlayStore.ts` | 扩展: 因子池驱动叠加渲染 |
| `KLineChart.tsx` | 扩展: marker/line渲染 |
| `statsCalculations.ts` | 统计函数封装为操作符 |
| `stats_algorithms.py` | 后端统计封装为后端操作符 |

---

## 二十、开发阶段

| 阶段 | 内容 | 工期估计 |
|------|------|---------|
| **P0: 后端算法层** | 29个因子的Python类实现 + 10个事件类型 + direction合并 + 评测模块 | 2-3周 |
| **P0: 订阅与预计算** | SignalSubscription + 任务调度 + 去重 + IndicatorCache | 1-2周 |
| **P0: 前端因子面板** | 因子列表 + 事件展示 + 胜率展示 + K线叠加 | 2周 |
| **P1: 表达式引擎核心** | Lexer/Parser/Compiler/Executor + 基础操作符 + DAG优化 | 3-4周 |
| **P1: 预警系统** | 表达式驱动预警 + 实时检测 + 5根cooldown + WebSocket推送 | 1-2周 |
| **P2: AI因子创作** | LLM接口 + Prompt工程 + 创作UI | 1周 |
| **P2: 事件+回测扩展** | 事件操作符扩展 + IC/IR评估 + 因子质量报告 | 2-3周 |
| **P2: 扩展因子库** | 29→66+命名表达式 + K线形态扩展(TA-Lib) | 2周 |
| **P2: 跨股扫描** | 后端批量执行 + 扫描面板UI | 1周 |
| **P3: 后端引擎对齐** | Python表达式引擎 + 批量计算 | 2-3周 |
| **P3: 分钟线扩展** | K_30M/K_15M/K_5M/K_1M + 分档降维 | 2周 |
| **P3: 社区功能** | 因子分享/导入/评分/排行 | 1-2周 |

---

## 二十一、明确不做的边界

### 21.1 永久不做

- LLM 自然语言选股（"问财"式）
- AI 预测模型（预测涨跌）
- 智能推荐系统
- 基本面分析（PE/PB/ROE/财报）
- 舆情情感分析
- LLM+DAG 自动因子挖掘（AlphaPROBE范式C）

### 21.2 暂不做（日线稳定后再决定）

- 分钟线大量数据分档降维
- 全市场智能选股
- 跨股票/跨市场的因子横截面比较
- 因子 IC 自动批量计算
- 多用户隔离

### 21.3 关于范式C (AI自动因子挖掘)

AlphaPROBE的LLM+DAG自动进化因子方案不适合我们的系统：需要跨数千只股票的截面数据、GPU集群硬件、极易过拟合。我们的替代方案是 **AI辅助创作（§7）**——AI帮用户把自然语言翻译成表达式，因子本身是人能理解的、可解释的，回测结果透明展示，用户自己决定是否采用。

---

## 附录A：CROSS_DETECT 事件详细输出

### A.1 完整事件结构

见 §6.6 中的 `CrossEvent` 接口。

### A.2 MULTI_CROSS 输出

```typescript
interface MultiCrossEvent {
  time_key: string;
  direction: +1 | -1;
  crossed_count: number;           // 穿越了几条线
  crossed_lines: { lineId: string; value: number }[];
  uncrossed_lines: { lineId: string; value: number; reason: 'above'|'below' }[];
  bar: { open; close; body_size_pct; is_bullish; volume_ratio };
  strength: 'strong' | 'moderate' | 'weak';
  // strong: crossed_count>=4 或 (>=3 且 volume_ratio>=2 且 阳线实体>2%)
}
```

---

## 附录B：因子实例化依赖图

```
表达式层                    事件层                           回测层
═══════                    ═════                            ═════

MA(CLOSE,[5,10,20,60]) ──→ CROSS_DETECT(ma5, ma10)        ─→ BACKTEST(5/10/20/60d)
                           CROSS_DETECT(ma5, ma20)        ─→ BACKTEST
                           CROSS_DETECT(ma5, ma60)        ─→ BACKTEST
                           CROSS_DETECT(ma10, ma20)       ─→ BACKTEST
                           CROSS_DETECT(ma10, ma60)       ─→ BACKTEST
                           CROSS_DETECT(ma20, ma60)       ─→ BACKTEST
                           ALIGNMENT(ma5,ma10,ma20,ma60)  ─→ BACKTEST
                           MULTI_CROSS(O,C,ma5,10,20,60)  ─→ BACKTEST

MACD_DIF / MACD_DEA ─────→ CROSS_DETECT(dif, dea)         ─→ BACKTEST
                           DIVERGENCE(CLOSE, dif, 60)      ─→ BACKTEST

KDJ_K / KDJ_D / KDJ_J ──→ CROSS_DETECT(k, d)             ─→ BACKTEST
                           EXTREME_DETECT(j, 20)           ─→ BACKTEST

BOLL_UP/MID/LOW/WIDTH ──→ CROSS_DETECT(CLOSE, boll_up)   ─→ BACKTEST
                           SQUEEZE(boll_width, 0.05)       ─→ BACKTEST

MA(VOL,[5,10,20]) ───────→ SPIKE_DETECT(VOL, vol_ma5, 1.5)─→ BACKTEST
                           SPIKE_DETECT(VOL, vol_ma5, 2.0)─→ BACKTEST
                           SPIKE_DETECT(VOL, vol_ma5, 3.0)─→ BACKTEST
                           SPIKE_DETECT(VOL, vol_ma5, 5.0)─→ BACKTEST

RSI(CLOSE,14) ───────────→ EXTREME_DETECT(rsi, 20)        ─→ BACKTEST
                           DIVERGENCE(CLOSE, rsi, 60)      ─→ BACKTEST

IS_BULLISH() ────────────→ CONSECUTIVE(is_bullish, 3)     ─→ BACKTEST
                           CONSECUTIVE(!is_bullish, 3)     ─→ BACKTEST

CDL('hammer')/('engulfing')→ 事件列表                     ─→ BACKTEST

总计: ~88条基础序列 → ~35个事件实例 → ~30个回测
```

---

## 附录C：Zustand Store 详细接口

### C.1 useFactorPoolStore

```typescript
interface FactorPoolState {
  data: Record<string, Record<string, Record<string, FactorResult>>>;
  computedAt: Record<string, Record<string, Record<string, number>>>;
  
  getResult(code, gran, factorId): FactorResult | null;
  getAllEvents(code, gran): { factorId, event }[];
  getBacktest(code, gran, factorId): FactorQualityReport | null;
  setResult(code, gran, factorId, result): void;
  appendValue(code, gran, factorId, paramKey, point): void;
  appendEvent(code, gran, factorId, event): void;
  clearStock(code, gran?): void;
}
```

### C.2 useTaskQueueStore

```typescript
interface TaskQueueState {
  currentTask: ComputationTask | null;
  pendingTasks: ComputationTask[];
  recentCompleted: ComputationTask[];
  
  updateProgress(taskId, progress, currentStep): void;
  markCompleted(taskId): void;
  markFailed(taskId, error): void;
  addTask(task): void;
  cancelTask(taskId): void;
  cancelByCode(code): void;
}
```

---

## 附录D：增量计算策略

### D.1 操作符增量方式

| 操作符 | 增量方式 | 增量复杂度 |
|--------|---------|-----------|
| MA | 滑动窗口: 减旧加新 | O(1) |
| EMA | 递推: (new - old) × k + old | O(1) |
| MACD | EMA增量 + 信号线增量 | O(1) |
| RSI | 平滑递推 | O(1) |
| KDJ | RSV + K/D平滑 | O(1) |
| BOLL | 重算窗口标准差 | O(period) |
| ATR | 平滑递推 | O(1) |
| STD | 滑动窗口方差递推 | O(1) |
| CORR | 滑动窗口递推 | O(1) |
| SLOPE/RSQ | 滑动窗口递推 | O(1) |

L0增量总计: ~0.01ms/根新K线。

### D.2 事件操作符增量方式

大部分事件操作符只需检查"最后一根K线"：CROSS_DETECT O(1)，MULTI_CROSS O(M) M=线数，CONSECUTIVE O(1)，SPIKE_DETECT O(1)。例外: DIVERGENCE需回看lookback点 → O(lookback) ≈ 0.1ms。

事件增量总计: ~0.05-0.3ms/根新K线。

---

## 附录E：IndicatorCache 结构

```python
# 内存中的实时因子值
cache[(code, kline_type, feature_id, params_hash)] = {
    "latest_value": float,         # 最新因子值
    "latest_time_key": str,        # 最新K线时间
    "rolling_window": list,        # 用于增量计算的滚动窗口
    "last_event": {                # 最近一次事件（用于去重）
        "time_key": str,
        "sub_type": str,
        "direction": int
    }
}
```

---

## 附录F：用户权限边界

**用户能做的事**：选股票、选K线周期、选算法、配置算法参数、配置事件方向、配置预警方式、查看历史胜率和事件列表、在K线上叠加markers、导出CSV、自定义公式（表达式引擎启用后）。

**用户不能做的事**：修改算法实现、修改数据库结构、修改评测规则、修改追溯规则、删除历史事件日志。

**所有用户配置必须能保存到数据库并能重新加载**。

---

**文档版本**：V5.0
**编制日期**：2026年6月14日
**核心变更**：统一三份文档为完整设计——表达式引擎架构(V4.0) + 系统边界定义(架构与边界v1.0) + 实操规则(规则手册v1.0)
**V5.0新增**：系统定位与数据边界(§1)、概念模型Factor≠Event≠Signal≠Evaluation(§3)、事件方向合并+A股涨跌停阈值(§6)、订阅与预计算规则(§11)、推送去重5根cooldown(§12)、追溯体系(§15)、统计聚合规则(§16)、错误处理(§17)、用户权限边界(附录F)、29个精选起始因子(§5.2)、分阶段实现策略(§2.3)
**调和冲突**：表达式引擎为核心但分阶段实现(§2.3)、AI辅助保留但明确边界(§7.4)、29因子为起始集66+为扩展目标(§5.2/5.3)、Python类与TS引擎双轨(§2.3)
**继承**：表达式DSL语法(§4)、40+操作符(§4.2)、DAG计算图(§4.3)、AI因子创作(§7)、因子质量IC/IR(§8)、K线叠加(§13)、跨股扫描(§14)
**依赖文档**：因子系统-架构与边界.md (v1.0)、因子系统-实操规则手册.md (v1.0)、软件统计分析功能调研报告.md (V3.0)
