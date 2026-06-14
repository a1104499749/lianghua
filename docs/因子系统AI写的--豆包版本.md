# 量化分析系统设计文档

---

## 目录

1. \[L1 数据边界与设计原则\]\(\#1\-l1数据边界与设计原则\)

2. \[三层架构总体设计\]\(\#2\-三层架构总体设计\)

3. \[核心运行架构：按需懒加载 \+ 盘中增量更新\]\(\#3\-核心运行架构按需懒加载\-\-盘中增量更新\)

4. \[第一层：通用特征提取层（L1 数据）\]\(\#4\-第一层通用特征提取层l1数据\)

5. \[第二层：统计分析层（因子系统消费层）\]\(\#5\-第二层统计分析层因子系统消费层\)

6. \[第三层：信号预警层（60\+L1 信号完整清单）\]\(\#6\-第三层信号预警层60l1信号完整清单\)

7. \[性能优化策略\]\(\#7\-性能优化策略\)

8. \[异步并行计算模型\]\(\#8\-异步并行计算模型\)

9. \[数据库设计\]\(\#9\-数据库设计\)

10. \[第三层：技术指标预警系统（因子系统规则匹配层）\]\(\#10\-第三层技术指标预警系统因子系统规则匹配层\)

11. \[开发里程碑与验收标准\]\(\#11\-开发里程碑与验收标准\)

12. \[因子系统规范对齐总结\]\(\#12\-因子系统规范对齐总结\)

---

## 1\. L1 数据边界与设计原则

### 1\.1 严格的 L1 数据边界（我们拥有的全部数据）

**✅ 可用 L1 数据字段：**

|数据类型|字段名|说明|
|---|---|---|
|**K 线基础字段**|open, high, low, close|OHLC 四价|
||volume|成交量|
||turnover|成交额|
||change\_rate|涨跌幅|
||turnover\_rate|换手率|
|**资金流字段**|super\_in\_flow|超大单净流入|
||big\_in\_flow|大单净流入|
||mid\_in\_flow|中单净流入|
||sml\_in\_flow|小单净流入|
|**时间粒度**|日线、1 分钟线|仅支持这两个粒度|

**❌ 绝对不可用数据：**

- 没有 L2 盘口数据（买卖盘、挂单队列）

- 没有逐笔成交数据

- 没有 Level2 任何高级数据

### 1\.2 设计约束原则

1. **所有特征、因子、信号必须 100% 基于上述 L1 字段计算**

2. **禁止引入任何外部数据或假设数据**

3. **盘中绝对不重算历史**，只做增量更新

4. **历史胜率静态预计算**，盘中直接查表

---

## 2\. 三层架构总体设计

### 2\.1 三层架构全景图

```Plain Text
┌─────────────────────────────────────────────────────────────────────────┐
│                        【第三层：信号预警层】                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  信号检测引擎  │  │  胜率查表引擎  │  │  分级预警模块  │  │  降噪过滤模块  │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
└─────────┼─────────────────┼─────────────────┼─────────────────┼─────────┘
          │                 │                 │                 │
┌─────────▼─────────────────▼─────────────────▼─────────────────▼─────────┐
│                        【第二层：统计分析层】                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  分布统计模块  │  │  相关性分析  │  │  重要性排序  │  │  胜率预计算  │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
└─────────┼─────────────────┼─────────────────┼─────────────────┼─────────┘
          │                 │                 │                 │
┌─────────▼─────────────────▼─────────────────▼─────────────────▼─────────┐
│                        【第一层：特征提取层】                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  K线形态特征  │  │  价格行为特征  │  │  成交量特征   │  │  资金流特征   │ │
│  ├──────────────┤  ├──────────────┤  ├──────────────┤  ├──────────────┤ │
│  │  技术指标特征  │  │  量价关系特征  │  │  向量化计算  │  │  预计算缓存  │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                              ↑
                    ┌───────────────────┐
                    │   L1原始K线数据    │
                    │  (富途OpenD API)   │
                    └───────────────────┘
```

### 2\.2 三层职责边界

|层级|核心职责|输入|输出|计算时机|
|---|---|---|---|---|
|**特征提取层**|L1 字段衍生计算、向量化|L1 原始字段|特征矩阵|用户触发懒加载 \+ 盘中增量|
|**统计分析层**|统计分析、胜率计算|特征矩阵|统计结果、胜率表|懒加载时同步计算|
|**信号预警层**|信号检测、查表、预警|特征 \+ 预计算胜率|预警信号|盘中实时消费|

---

## 3\. 核心运行架构：按需懒加载 \+ 盘中增量更新

### 3\.1 计算状态机（每只股票独立维护）

```Plain Text
未计算 → 计算中 → 已计算（缓存）
                     ↓
                盘中增量更新（自动，用户无感知）
```

**状态详细说明：**

- **未计算**：用户第一次点开这只股票，从未计算过

- **计算中**：后台正在异步计算该股票所有历史信号

- **已计算**：结果已缓存，盘中新 K 线到达时自动增量更新

### 3\.2 触发时机设计

- **用户点击 / 搜索股票** → 检查状态，未计算则触发后台计算任务

- **切换到已计算股票** → 直接读缓存，秒开，无等待

- **盘中新 K 线到达** → 所有 "已计算" 状态的股票自动增量更新（静默执行）

### 3\.3 新股盘中完整计算流程

```Plain Text
用户盘中搜索/点击一只从未看过的新股
    ↓
前端：立即渲染K线图 + 右上角显示"正在计算信号..."进度条
    ↓
后台：异步任务队列开始计算该股票全部历史信号（高优先级）
    ↓
计算完成 → 写入内存缓存 + 持久化到SQLite
    ↓
前端：自动刷新，显示所有信号标记 + 统计面板 + 预警数据
    ↓
后续：该股票进入"已计算"状态，盘中自动增量更新
```

### 3\.4 关键细节设计

- **计算不中断**：用户切换到其他股票也**不取消**，后台继续算完缓存

- **计算可恢复**：刷新页面 / 第二天打开 → 直接读持久化缓存，不重复计算

- **进度可视化**：显示 "正在计算 \[MACD, KDJ, MA, VOL\]\.\.\. 4/8"

- **优先级调度**：当前正在查看的股票 \> 后台计算中的其他股票

- **并发限制**：同时最多计算 3 只股票，避免阻塞

### 3\.5 缓存持久化机制

- 计算过的股票**永久缓存**到本地 SQLite 数据库

- 下次打开任何已计算股票 → 秒开，无需等待

- 每天收盘后（15:00）自动对所有已计算股票做一次增量更新

### 3\.6 与盘中增量更新的配合

- 只有 "已计算" 状态的股票才会接收盘中增量更新

- "未计算" 股票不参与盘中计算，节省资源

- "计算中" 股票计算完成后自动加入盘中更新队列

### 3\.7 核心设计承诺

✅ **已计算股票盘中随时可以消费，无需等待计算**
✅ **盘中只做增量更新，绝对不重算任何历史数据**
✅ **信号历史胜率计算完成后静态缓存，盘中触发时直接查表**
✅ **所有计算优先使用 Pandas/Numpy 向量化，禁止 Python 循环**

---

## 4\. 第一层：通用特征提取层（L1 数据）

### 4\.1 L1 特征分类体系（全部基于 L1 字段）

#### 4\.1\.1 第一大类：K 线形态特征（12 个）

**使用字段：open, high, low, close**

|特征 ID|计算公式|
|---|---|
|F\_KMID|\(close \- open\) / open|
|F\_KLEN|\(high \- low\) / open|
|F\_KMID2|\(close \- open\) / \(high \- low \+ 1e\-8\)|
|F\_KUP|\(high \- max\(open, close\)\) / open|
|F\_KUP2|\(high \- max\(open, close\)\) / \(high \- low \+ 1e\-8\)|
|F\_KLOW|\(min\(open, close\) \- low\) / open|
|F\_KLOW2|\(min\(open, close\) \- low\) / \(high \- low \+ 1e\-8\)|
|F\_CHG|change\_rate （原生字段）|
|F\_AMP|\(high \- low\) / close\.shift\(1\)|

#### 4\.1\.2 第二大类：价格行为特征（30 个）

**使用字段：close**

|特征分类|具体特征|参数化说明|
|---|---|---|
|均线系列|MA\_5, MA\_10, MA\_20, MA\_30, MA\_60|✅ 同一算法不同窗口|
|动量系列|ROC\_5, ROC\_10, ROC\_20, ROC\_30, ROC\_60|✅ 同一算法不同窗口|
|反转系列|RSI\_6, RSI\_12, RSI\_24|✅ 同一算法不同窗口|
|乖离率|BIAS\_5, BIAS\_10, BIAS\_20|✅ 同一算法不同窗口|

#### 4\.1\.3 第三大类：成交量特征（25 个）

**使用字段：volume, turnover, turnover\_rate**

|特征分类|具体特征|参数化说明|
|---|---|---|
|成交量均线|VOL\_MA\_5, VOL\_MA\_10, VOL\_MA\_20|✅ 同一算法不同窗口|
|量比系列|VOL\_RATIO\_5, VOL\_RATIO\_10, VOL\_RATIO\_20|✅ 同一算法不同窗口|
|放量系列|VOL\_SPIKE\_1\.5X, VOL\_SPIKE\_2X, VOL\_SPIKE\_3X|✅ 同一算法不同阈值|

#### 4\.1\.4 第四大类：技术指标特征（25 个）

**使用字段：close, high, low, volume**

|特征 ID|使用字段|
|---|---|
|MACD\_DIFF/DEA/BAR|close|
|KDJ\_K/D/J|high, low, close|
|BOLL\_UPPER/MID/LOWER|close|
|CCI|high, low, close|
|WR|high, low, close|
|ATR|high, low, close|

#### 4\.1\.5 第五大类：资金流特征（15 个）

**使用字段：super\_in\_flow, big\_in\_flow, mid\_in\_flow, sml\_in\_flow**

|特征 ID|计算公式|
|---|---|
|MAIN\_INFLOW|super\_in\_flow \+ big\_in\_flow|
|RETAIL\_INFLOW|mid\_in\_flow \+ sml\_in\_flow|
|NET\_INFLOW|MAIN\_INFLOW \+ RETAIL\_INFLOW|
|INFLOW\_RATIO|MAIN\_INFLOW / \(abs\(MAIN\_INFLOW\) \+ abs\(RETAIL\_INFLOW\)\)|
|INFLOW\_MA\_5/10/20|资金流均线|

**L1 特征总计：107 个**

### 4\.2 向量化计算优先原则

```Plain Text
计算优先级：
┌─────────────────────────────────────────────────┐
│ 1. Pandas向量化运算（最高优先级）                │
│    df['ma5'] = df['close'].rolling(5).mean()    │
├─────────────────────────────────────────────────┤
│ 2. Numpy数组运算                                │
│    np.convolve(values, weights, mode='valid')   │
├─────────────────────────────────────────────────┤
│ 3. Numba JIT编译（极端热点）                    │
├─────────────────────────────────────────────────┤
│ 4. ❌ Python for循环（绝对禁止）                │
└─────────────────────────────────────────────────┘
```

---

## 5\. 第二层：统计分析层（因子系统消费层）

### 5\.1 统计模块核心定位

> **【因子系统规范】统计模块不是独立计算模块，是因子系统的纯消费层**
> 
> 

- ✅ 所有统计数据 **100% 来自预计算的因子结果表**

- ✅ 统计 = 对因子结果做 **聚合、筛选、排序、关联分析**

- ❌ **统计模块绝对不做实时计算，只做 SQL 查询聚合**

- ❌ 禁止在统计层实现任何特征 / 因子 / 信号算法

### 5\.2 统计数据完整流程

```Plain Text
【因子层】（唯一计算层）
    ↓
因子预计算（按需懒加载）→ 写入 factor_results 表
                          ↓
【统计层】（纯消费层）
    ↓
统计模块 → 纯SQL查询聚合 → 前端展示
```

**关键约束：**

- 因子层 = 唯一计算入口，所有计算在此完成

- 统计层 = 只读查询，无任何计算逻辑

- 预警层 = 规则匹配，无任何计算逻辑

### 5\.3 统计功能完整清单（全部基于预计算因子）

#### 5\.3\.1 A\. 单股票因子统计

|统计功能|实现方式|SQL 查询示例|
|---|---|---|
|**因子触发频次统计**|按日 / 周 / 月 GROUP BY|`SELECT date, COUNT(*) FROM factor_results WHERE code=? AND factor_id=? GROUP BY date`|
|**因子间关联分析**|时间窗口内共现统计|`SELECT COUNT(*) FROM factor_results A JOIN factor_results B ON A.code=B.code AND ABS(A.time_key - B.time_key) < 3`|
|**因子价格区间分布**|按价格分桶统计|`SELECT price_bin, COUNT(*) FROM factor_results WHERE code=? GROUP BY price_bin`|
|**因子时间分布**|按时间段聚合|`SELECT HOUR(time_key), COUNT(*) FROM factor_results GROUP BY HOUR(time_key)`|

#### 5\.3\.2 B\. 全市场因子统计

|统计功能|实现方式|SQL 查询示例|
|---|---|---|
|**各因子今日触发股票数排名**|今日数据 GROUP BY|`SELECT factor_id, COUNT(DISTINCT code) FROM factor_results WHERE date=today GROUP BY factor_id`|
|**因子历史触发股票数趋势**|按日期 GROUP BY|`SELECT date, factor_id, COUNT(*) FROM factor_results GROUP BY date, factor_id`|
|**板块 / 行业因子触发集中度**|关联行业表聚合|`SELECT industry, factor_id, COUNT(*) FROM factor_results JOIN stock_info GROUP BY industry, factor_id`|
|**因子全市场胜率排行榜**|胜率缓存表排序|`SELECT factor_id, win_rate FROM factor_win_rates ORDER BY win_rate DESC`|

#### 5\.3\.3 C\. 自定义统计

|统计功能|实现方式|
|---|---|
|**多因子共现股票**|`WHERE factor_id IN (?,?,?) GROUP BY code HAVING COUNT(DISTINCT factor_id) = N`|
|**时间区间因子分布**|`WHERE time_key BETWEEN ? AND ? GROUP BY factor_id`|
|**因子回测统计**|直接查询 `factor_backtest_cache` 表|

### 5\.4 胜率预计算（因子层完成，统计层查表）

> **【重要】胜率计算在因子懒加载时一次性完成，统计层只做 SELECT 查询**
> 
> 

```python
# ==============================================
# 【因子层执行】懒加载时预计算（仅此一处计算）
# ==============================================
def compute_factor_win_rates(code: str, factor_id: str):
    """
    用户点击股票触发懒加载时计算，仅此一次
    结果写入 factor_win_rates 表，永久缓存
    """
    # 1. 获取该因子所有历史触发点
    signal_points = get_all_history_factor_results(code, factor_id)
    
    # 2. 计算各持有周期胜率/收益/回撤
    for period in [3, 5, 10, 20, 30]:
        win_rate, avg_return, max_drawdown = compute_backtest_stats(signal_points, period)
        
        # 3. 写入缓存表（永久存储）
        save_factor_win_rate(code, factor_id, period, win_rate, avg_return, max_drawdown)

# ==============================================
# 【统计层执行】盘中/任何时候查询（纯查表）
# ==============================================
def get_factor_win_rate(code: str, factor_id: str, period: int):
    """
    纯SQL查询，耗时 < 1ms
    绝对不做任何计算！
    """
    return SELECT win_rate, avg_return, max_drawdown, sample_count
           FROM factor_win_rates
           WHERE code = ? AND factor_id = ? AND period = ?
```

### 5\.5 统计模块数据库表设计

#### 5\.5\.1 因子结果表（factor\_results）

```sql
CREATE TABLE factor_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    factor_id TEXT NOT NULL,           -- 关联 factor_definitions
    kline_type TEXT NOT NULL,
    time_key TEXT NOT NULL,
    
    -- 因子计算结果
    factor_value REAL,
    is_triggered INTEGER NOT NULL,     -- 是否触发信号
    trigger_direction TEXT,            -- LONG/SHORT
    
    -- 【冗余预计算】触发时的价格环境
    price_position REAL,               -- 相对N日高低位置 0-1
    price_ma20_ratio REAL,             -- 价格/MA20
    
    computed_at TEXT DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(code, factor_id, kline_type, time_key)
);
CREATE INDEX idx_factor_results_time ON factor_results(time_key);
CREATE INDEX idx_factor_results_code ON factor_results(code, factor_id);
```

#### 5\.5\.2 因子胜率缓存表（factor\_win\_rates）

```sql
CREATE TABLE factor_win_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    factor_id TEXT NOT NULL,
    period INTEGER NOT NULL,           -- 3/5/10/20/30
    
    -- 预计算回测结果
    win_rate REAL,
    avg_return REAL,
    max_drawdown REAL,
    sample_count INTEGER,
    
    last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(code, factor_id, period)
);
```

#### 5\.5\.3 因子定义表（factor\_definitions）

```sql
CREATE TABLE factor_definitions (
    factor_id TEXT PRIMARY KEY,
    factor_name TEXT NOT NULL,
    category TEXT NOT NULL,            -- 价格/成交量/形态/指标/资金流
    description TEXT,
    is_bullish INTEGER,                -- 1=看涨, 0=看跌
    default_params TEXT,               -- JSON参数
    
    -- 统计元数据（预计算）
    total_triggers INTEGER,
    avg_win_rate REAL,
    
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

---

## 6\. 第三层：信号预警层（60\+L1 信号完整清单）

### 6\.1 信号分类统计汇总

|信号大类|数量|计算使用的 L1 字段|原生 / 衍生|参数化信号|
|---|---|---|---|---|
|**价格类信号**|16 个|close|原生 \+ 衍生|✅ 均线金叉参数化|
|**成交量类信号**|12 个|volume|原生|✅ 放量阈值参数化|
|**形态类信号**|10 个|open, high, low, close|原生|❌|
|**技术指标类信号**|18 个|close, high, low|衍生|✅ RSI/CCI 参数化|
|**资金流类信号**|8 个|super/big/mid/sml\_in\_flow|原生|❌|
|**总计**|**64 个信号**||||

### 6\.2 64 个 L1 信号完整清单

#### 6\.2\.1 价格类信号（16 个）

|信号名称|使用 L1 字段|计算逻辑|类型|参数化|
|---|---|---|---|---|
|MA5 上穿 MA10|close|MA5 上穿 MA10|衍生|✅ 同算法 \(5,10\)|
|MA5 上穿 MA20|close|MA5 上穿 MA20|衍生|✅ 同算法 \(5,20\)|
|MA10 上穿 MA20|close|MA10 上穿 MA20|衍生|✅ 同算法 \(10,20\)|
|MA5 下穿 MA10|close|MA5 下穿 MA10|衍生|✅ 同算法|
|MA5 下穿 MA20|close|MA5 下穿 MA20|衍生|✅ 同算法|
|MA10 下穿 MA20|close|MA10 下穿 MA20|衍生|✅ 同算法|
|突破 MA20|close|收盘价上穿 MA20|原生|❌|
|跌破 MA20|close|收盘价下穿 MA20|原生|❌|
|突破 MA60|close|收盘价上穿 MA60|原生|❌|
|跌破 MA60|close|收盘价下穿 MA60|原生|❌|
|创 20 日新高|close|close = max\(close\[\-20:\]\)|原生|✅ 同算法 \(20\)|
|创 60 日新高|close|close = max\(close\[\-60:\]\)|原生|✅ 同算法 \(60\)|
|创 20 日新低|close|close = min\(close\[\-20:\]\)|原生|✅ 同算法|
|创 60 日新低|close|close = min\(close\[\-60:\]\)|原生|✅ 同算法|
|连续 3 日阳线|close|close \> open 连续 3 天|原生|✅ 同算法 \(3\)|
|连续 3 日阴线|close|close \< open 连续 3 天|原生|✅ 同算法 \(3\)|

#### 6\.2\.2 成交量类信号（12 个）

|信号名称|使用 L1 字段|计算逻辑|类型|参数化|
|---|---|---|---|---|
|1\.5 倍放量|volume|volume \> 1\.5 × MA5\(volume\)|原生|✅ 同算法 \(1\.5\)|
|2 倍放量|volume|volume \> 2 × MA5\(volume\)|原生|✅ 同算法 \(2\)|
|3 倍放量|volume|volume \> 3 × MA5\(volume\)|原生|✅ 同算法 \(3\)|
|5 倍放量|volume|volume \> 5 × MA5\(volume\)|原生|✅ 同算法 \(5\)|
|0\.5 倍缩量|volume|volume \< 0\.5 × MA5\(volume\)|原生|✅ 同算法 \(0\.5\)|
|0\.3 倍缩量|volume|volume \< 0\.3 × MA5\(volume\)|原生|✅ 同算法 \(0\.3\)|
|持续放量 3 天|volume|volume 连续 3 天递增|原生|✅ 同算法 \(3\)|
|持续缩量 3 天|volume|volume 连续 3 天递减|原生|✅ 同算法 \(3\)|
|天量|volume|volume = max\(volume\[\-60:\]\)|原生|❌|
|地量|volume|volume = min\(volume\[\-60:\]\)|原生|❌|
|量价背离|volume \+ close|价格创新高，量不创新高|衍生|❌|
|量价齐升|volume \+ close|价格上涨，量同步放大|衍生|❌|

#### 6\.2\.3 形态类信号（10 个）

|信号名称|使用 L1 字段|计算逻辑|类型|参数化|
|---|---|---|---|---|
|红三兵|OHLC|连续 3 日阳线，实体递增|原生|❌|
|黑三鸦|OHLC|连续 3 日阴线，实体递增|原生|❌|
|阳包阴|OHLC|今日阳线完全包住昨日阴线|原生|❌|
|阴包阳|OHLC|今日阴线完全包住昨日阳线|原生|❌|
|早晨之星|OHLC|3K 线反转形态|原生|❌|
|黄昏之星|OHLC|3K 线反转形态|原生|❌|
|锤头线|OHLC|下影线 \> 2 倍实体|原生|❌|
|倒锤头|OHLC|上影线 \> 2 倍实体|原生|❌|
|十字星|OHLC|实体极小，上下影线|原生|❌|
|一阳穿三线|OHLC|一根阳线穿 MA5/MA10/MA20|衍生|❌|

#### 6\.2\.4 技术指标类信号（18 个）

|信号名称|使用 L1 字段|计算逻辑|类型|参数化|
|---|---|---|---|---|
|MACD 金叉|close|DIFF 上穿 DEA|衍生|❌|
|MACD 死叉|close|DIFF 下穿 DEA|衍生|❌|
|MACD 顶背离|close|价格新高，MACD 不新高|衍生|❌|
|MACD 底背离|close|价格新低，MACD 不新低|衍生|❌|
|KDJ 金叉|high/low/close|K 上穿 D|衍生|❌|
|KDJ 死叉|high/low/close|K 下穿 D|衍生|❌|
|KDJ 超买|high/low/close|J \> 80|衍生|✅ 同算法 \(80\)|
|KDJ 超卖|high/low/close|J \< 20|衍生|✅ 同算法 \(20\)|
|RSI 超买|close|RSI \> 70|衍生|✅ 同算法 \(70\)|
|RSI 超卖|close|RSI \< 30|衍生|✅ 同算法 \(30\)|
|BOLL 上轨突破|close|close \> BOLL\_UPPER|衍生|❌|
|BOLL 下轨跌破|close|close \< BOLL\_LOWER|衍生|❌|
|CCI 超买|high/low/close|CCI \> 100|衍生|✅ 同算法 \(100\)|
|CCI 超卖|high/low/close|CCI \< \-100|衍生|✅ 同算法 \(\-100\)|
|WR 超买|high/low/close|WR \< 20|衍生|✅ 同算法 \(20\)|
|WR 超卖|high/low/close|WR \> 80|衍生|✅ 同算法 \(80\)|
|ATR 放大|high/low/close|ATR \> 2 × MA20\(ATR\)|衍生|❌|
|ATR 缩小|high/low/close|ATR \< 0\.5 × MA20\(ATR\)|衍生|❌|

#### 6\.2\.5 资金流类信号（8 个）

|信号名称|使用 L1 字段|计算逻辑|类型|参数化|
|---|---|---|---|---|
|主力净流入|super\+big|主力资金净流入 \> 0|原生|❌|
|主力净流出|super\+big|主力资金净流入 \< 0|原生|❌|
|主力大幅流入|super\+big|主力净流入 \> 1 亿|原生|✅ 同算法 \(1 亿\)|
|主力大幅流出|super\+big|主力净流出 \< \-1 亿|原生|✅ 同算法 \(\-1 亿\)|
|资金持续流入 3 天|super\+big|主力净流入连续 3 天 \> 0|原生|✅ 同算法 \(3\)|
|资金持续流出 3 天|super\+big|主力净流入连续 3 天 \< 0|原生|✅ 同算法 \(3\)|
|散户资金背离|四档资金流|主力流入，散户流出|衍生|❌|
|资金协同流入|四档资金流|主力 \+ 散户同步流入|衍生|❌|

---

## 7\. 性能优化策略

### 7\.1 架构优化方向

1. **向量化计算优先**：Pandas/Numpy \> Python 循环

2. **缓存命中率目标**：历史信号缓存命中率 \> 95%

3. **增量计算目标**：每根新 K 线更新所有信号 \< 50ms（相对值）

4. **并行计算**：多股票并行度 = CPU 核心数 × 并发系数

### 7\.2 分层缓存机制

```Plain Text
┌─────────────────────────────────────────────────┐
│ L1：内存LRU缓存（最近100次）                     │
│ 命中时间：< 0.1ms                                │
├─────────────────────────────────────────────────┤
│ L2：进程TTL缓存（10000条，7天过期）              │
│ 命中时间：< 1ms                                  │
├─────────────────────────────────────────────────┤
│ L3：SQLite持久化缓存（永久存储）                 │
│ 命中时间：< 10ms                                 │
└─────────────────────────────────────────────────┘
```

**缓存 Key 设计：** `指标名 + 股票代码 + 数据范围hash`

---

## 8\. 异步并行计算模型

### 8\.1 任务队列架构

```Plain Text
用户点击股票
    ↓
任务提交 → 优先级队列（高/中/低）
    ↓
线程池执行（并发数 = CPU核心数）
    ↓
计算完成 → 写入三级缓存
    ↓
前端通知刷新
```

### 8\.2 容错机制

- 失败重试：最多 3 次，指数退避

- 熔断降级：连续失败自动降级

- 超时保护：单任务超时自动取消

---

## 9\. 数据库设计

### 9\.1 核心表清单

1. **factor\_results** \- 因子结果表（核心）

2. **factor\_win\_rates** \- 因子胜率缓存表

3. **factor\_definitions** \- 因子定义表

4. **alert\_rules** \- 预警规则表

5. **alert\_history** \- 预警历史表

6. **compute\_status** \- 计算状态表

---

## 10\. 第三层：技术指标预警系统（因子系统规则匹配层）

### 10\.1 预警系统核心定位

> **【因子系统规范】预警层是因子系统的纯规则匹配层**
> 
> 

- ✅ 所有预警信号 **100% 来自预计算的 factor\_results 表**

- ✅ 预警 = 查表 \+ IF 阈值判断

- ❌ **预警层绝对不做任何计算，只做规则匹配**

- ❌ 禁止在预警层实现任何特征 / 因子 / 信号算法

### 10\.2 预警规则定义

```sql
CREATE TABLE alert_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_name TEXT NOT NULL,
    factor_id TEXT NOT NULL,           -- 关联factor_definitions
    threshold_condition TEXT,          -- JSON: {">": 0, "<": 100}
    min_win_rate REAL,                 -- 最低胜率过滤
    min_sample_count INTEGER,          -- 最少样本数过滤
    enabled INTEGER DEFAULT 1,
    notify_level TEXT DEFAULT 'WARN',  -- INFO/WARN/DANGER
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
```

### 10\.3 预警触发流程（盘中纯查表）

```python
# ==============================================
# 【预警层执行】盘中每根新K线到达
# ==============================================
def check_alert_rules(code: str, new_kline_time: str):
    """
    盘中增量预警检测，纯查表，耗时 < 10ms
    绝对不做任何计算！
    """
    # 1. 查询该时间点的所有预计算因子结果
    factor_results = SELECT factor_id, is_triggered, trigger_direction
                     FROM factor_results
                     WHERE code = ? AND time_key = ?
    
    # 2. 查询所有启用的预警规则
    rules = SELECT * FROM alert_rules WHERE enabled = 1
    
    # 3. 纯规则匹配（IF判断，无计算）
    for rule in rules:
        factor_result = factor_results.get(rule.factor_id)
        if not factor_result or not factor_result.is_triggered:
            continue
            
        # 胜率过滤（查表）
        win_rate = SELECT win_rate, sample_count 
                   FROM factor_win_rates
                   WHERE code = ? AND factor_id = ?
        if win_rate < rule.min_win_rate or sample_count < rule.min_sample_count:
            continue
            
        # 触发预警
        trigger_alert(rule, factor_result, win_rate)
```

### 10\.4 五级降噪机制（全部基于预计算属性）

1. **时间去重**：查询 alert\_history 表，N 分钟内同一信号不重复预警

2. **相关性去重**：因子相关性矩阵预计算，高相关信号只预警一次

3. **胜率过滤**：查询 factor\_win\_rates 表，低于阈值不预警

4. **样本数过滤**：查询 factor\_win\_rates 表，样本不足不预警

5. **用户白名单**：用户配置的关注股票优先预警

---

## 11\. 开发里程碑与验收标准

### 11\.1 开发里程碑

|里程碑|内容|验收标准|
|---|---|---|
|M1|L1 特征提取层（107 个特征）|100% 基于 L1 字段，向量化实现|
|M2|按需懒加载框架|计算状态机、进度可视化、不中断计算|
|M3|因子结果持久化|factor\_results 三表完整设计|
|M4|盘中增量更新|新增 K 线 \< 50ms，不重算历史|
|M5|统计分析层（纯消费层）|纯 SQL 查询，无任何计算逻辑|
|M6|技术指标预警系统（纯规则层）|纯规则匹配，无任何计算逻辑|
|M7|性能优化达标|缓存命中率 \> 95%，增量 \< 50ms|

### 11\.2 强制验收标准（因子系统三条红线）

✅ **必须 100% 通过**

* [ ] 因子层是唯一计算入口

* [ ] 统计层无任何计算逻辑

* [ ] 预警层无任何计算逻辑

---

## 12\. 因子系统规范对齐总结

### 12\.1 V2\.1 vs V3\.0 核心变更对比

|维度|V2\.1（旧设计）|V3\.0（因子系统规范）|
|---|---|---|
|统计层定位|独立计算模块|因子系统纯消费层|
|预警层定位|独立计算模块|因子系统纯规则层|
|胜率计算|盘中实时回测|懒加载时预计算，盘中查表|
|信号检测|盘中实时计算|预计算查表|
|计算入口|分散在各层|因子层唯一入口|

### 12\.2 因子系统三条红线强制执行

1. **红线一：因子层是唯一计算入口**

    - 所有特征 / 因子 / 信号计算必须在因子层完成

    - 禁止在统计层 / 预警层实现任何计算逻辑

2. **红线二：统计层只能做 SQL 查询聚合**

    - 统计 = GROUP BY \+ WHERE \+ ORDER BY

    - 禁止任何实时计算、回测、衍生计算

3. **红线三：预警层只能做规则匹配**

    - 预警 = 查表 \+ IF 判断

    - 禁止任何实时计算、回测、衍生计算

> （注：文档部分内容可能由 AI 生成）
