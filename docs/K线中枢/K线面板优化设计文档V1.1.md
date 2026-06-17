# lianghua K 线面板优化设计文档 V1.1

> **基于"因子引擎 + 事件过滤 + 回测验证 + 纪律执行"的机械化排雷系统**
>
> - **版本**：V1.1（替代 V1.0，移除缠论中枢，专注因子 + 事件）
> - **日期**：2026-06-17
> - **范围**：因子引擎扩展 + 信号组合引擎（新建）+ 事件过滤引擎（新建）+ 回测验证重做 + K 线面板承接
> - **核心思想**：个人量化系统 = 因子引擎 + 事件过滤 + 回测验证 + 纪律执行
> - **目标**：构建一个正期望值的、可重复的、机械化的交易系统（不追求高胜率，追求稳定正期望值）
> - **系统定位**：一个机械化的排雷机器——技术面找机会，事件面排除 90% 的坑，只做剩下 10% 最确定的机会

---

## 目录

- [0. 文档约定与版本变更](#0-文档约定与版本变更)
- [1. 核心思想与系统定位](#1-核心思想与系统定位)
- [2. 现状基线与差距分析](#2-现状基线与差距分析)
- [3. 整体架构设计](#3-整体架构设计)
- [4. 模块一：因子引擎（核心中的核心）](#4-模块一因子引擎核心中的核心)
- [5. 模块二：信号组合引擎](#5-模块二信号组合引擎)
- [6. 模块三：事件过滤引擎](#6-模块三事件过滤引擎)
- [7. 模块四：回测与验证系统](#7-模块四回测与验证系统)
- [8. 工程化架构：离线 + 实盘](#8-工程化架构离线--实盘)
- [9. K 线面板承接设计](#9-k-线面板承接设计)
- [10. 数据库 Schema 设计](#10-数据库-schema-设计)
- [11. API 设计汇总](#11-api-设计汇总)
- [12. 实施路线图](#12-实施路线图)
- [13. 风险与注意事项](#13-风险与注意事项)
- [14. 附录](#14-附录)

---

## 0. 文档约定与版本变更

### 0.1 V1.0 → V1.1 主要变更

| 变更项 | V1.0（已废弃） | V1.1（当前） | 原因 |
|---|---|---|---|
| 核心特色 | K 线中枢定位（缠论走势级别递归） | **因子引擎 + 事件过滤 + 回测验证 + 纪律执行** | 用户明确"不做缠论，专注因子系统 + 事件/新闻" |
| 后端新建模块 | `backend/chanlun/`（缠论引擎 7 文件） | `backend/factors/divergence.py` + `zhongshu_simple.py` + `backend/core/signal_combination.py` + `event_filter.py` | 方向调整 |
| 因子引擎 | 维持现状 29 因子 | **扩展至 40+ 因子**（补 EMA/BOLL/背离/简化中枢/多周期） | 用户要求 20-30 经典 + 背离 + 简化中枢 + 多周期 |
| 信号组合引擎 | 未涉及 | **新建 4 模板 + 一票否决规则引擎** | 用户核心模块 2 |
| 事件过滤引擎 | 未涉及 | **新建 5 类过滤 + 第三方数据源接入** | 用户核心模块 3 |
| 回测验证 | 未涉及 | **重做：真实成本 + 期望值 + 防未来函数** | 用户核心模块 4 |
| K 线面板 | 中枢 Primitive 为核心 | **因子叠加 + 信号箭头 + 事件过滤状态 + 多周期副图** | 承接四大模块输出 |
| 文档输出 | `K线面板优化设计文档.md` | `K线面板优化设计文档V1.1.md` | 版本替代 |

### 0.2 用户决策汇总

| 决策项 | 选择 | 说明 |
|---|---|---|
| 系统定位 | 机械化排雷机器 | 技术面找机会，事件面排雷，只做 10% 确定机会 |
| 因子数 | 20-30 经典 + 背离 + 简化中枢 + 多周期 | 总计 40+ 因子 |
| 信号组合 | 一票否决制（AND） | 3-5 个弱相关因子同时满足，禁忌打分制/>5 因子/高相关堆砌 |
| 信号模板 | 4 个经典模板 | 趋势确认 / 有效突破 / 多周期共振 / 逃顶 |
| 事件过滤 | 5 类过滤 | 财报季 / 重大事件 / 龙虎榜 / 涨跌停 / 舆情 |
| 期望值门槛 | E > 0.5% | 低于此值的信号不交易 |
| 回测成本 | 前复权 + 手续费 + 印花税 + 滑点 | 往返成本约 0.36%~0.8% |
| 未来函数 | 绝对禁止 | 5 大陷阱全部防护 |
| 离线计算 | 盘后跑日线/周线/60分，全市场 5000 只批量 | DAG 调度 |
| 实盘计算 | 盘中只算 1分/15分/30分，实时扫描信号 | 增量计算 |

### 0.3 术语表

| 术语 | 说明 |
|---|---|
| **因子（Factor）** | 从 K 线 + 成交量 + 资金流衍生的数值特征，用于预测未来收益 |
| **背离（Divergence）** | 价格创新高/新低但指标未同步，趋势衰竭信号（顶背离/底背离） |
| **简化中枢（Box/Consolidation）** | N 日内价格在 [low, high] 区间震荡的统计区域（非缠论递归） |
| **信号（Signal）** | 多因子组合触发的事件，包含买卖方向 + 时间 + 价格 |
| **一票否决制（AND）** | 3-5 个因子必须全部满足才出信号，任一不满足即否决 |
| **弱相关因子** | 因子两两相关系数 \|ρ\| < 0.5，避免信息冗余 |
| **事件过滤（Event Filter）** | 对已触发信号做减法，排除财报季/停牌/ST 等坏信号 |
| **期望值（Expectancy, E）** | E = 胜率×平均盈利 − (1−胜率)×平均亏损 − 成本 |
| **未来函数（Look-ahead Bias）** | 回测时使用了当时不可获取的未来信息，导致回测虚高 |
| **PIT（Point-in-Time）** | 每条数据带"真实可获取时间戳"，回测时任一时刻只能看到此前数据 |
| **ASOF JOIN** | 按时间最近匹配的 JOIN，用于特征仓库的 PIT 查询 |
| **信息地雷** | K 线下方新闻/事件图标，悬停显示标题，点击展开详情 |
| **HTF Overlay** | Higher Time Frame Overlay，主图叠加更大周期 K 线（如日 K 上叠加周 K） |

---

## 1. 核心思想与系统定位

### 1.1 核心公式

```
个人量化系统 = 因子引擎 + 事件过滤 + 回测验证 + 纪律执行
```

### 1.2 系统定位（一句话）

> **一个机械化的排雷机器：技术面找出可能的机会，事件面排除 90% 的坑，只做剩下那 10% 最确定的机会。不追求高胜率，追求稳定的正期望值。没有圣杯，没有黑科技，就是老老实实排雷！**

### 1.3 设计哲学

| 原则 | 含义 | 反例（禁忌） |
|---|---|---|
| **正期望值优先** | 只追求 E > 0.5% 的信号，不追求高胜率 | ❌ 追求 80% 胜率但盈亏比 0.5（E 可能为负） |
| **机械化执行** | 规则明确无歧义，机器执行不靠人脑判断 | ❌ "感觉要涨了就买" |
| **可重复性** | 同一信号在同一历史时刻必产生同一结果 | ❌ 回测与实盘结果不一致 |
| **排雷优先** | 不找好信号，只排除坏信号 | ❌ 用打分制"选出最强信号" |
| **弱相关组合** | 3-5 个弱相关因子 AND，避免信息冗余 | ❌ 10 个高相关因子堆砌打分 |
| **真实成本** | 回测必须扣佣金/印花税/滑点 | ❌ close-to-close 收益率当真实收益 |
| **无未来函数** | 任一历史时点只能看到此前信息 | ❌ 财报用报告期而非披露日 |

### 1.4 四大模块职责划分

```
┌─────────────────────────────────────────────────────────────┐
│                     个人量化系统                              │
│                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐   │
│  │ 模块1:因子引擎│ → │ 模块2:信号组合│ → │ 模块3:事件过滤│   │
│  │  (找机会)     │    │  (组合确认)   │    │  (排除坏信号) │   │
│  └──────────────┘    └──────────────┘    └──────────────┘   │
│         ↓                    ↓                    ↓          │
│    因子值库              候选信号池            合格信号池      │
│                                                              │
│  ┌──────────────┐    ┌──────────────┐                       │
│  │ 模块4:回测验证│ ← │   纪律执行    │                       │
│  │  (保命模块)   │    │  (只做E>0.5%)│                       │
│  └──────────────┘    └──────────────┘                       │
│         ↓                                                    │
│    真实胜率/盈亏比/期望值                                      │
└─────────────────────────────────────────────────────────────┘
```

**数据流**：
1. **因子引擎**计算每只股票每个周期的全部因子值 → 存 `factor_value` 表
2. **信号组合引擎**按 4 个模板的 AND 规则扫描因子值 → 产出候选信号池
3. **事件过滤引擎**对候选信号过 5 类过滤器 → 产出合格信号池（90% 被排除）
4. **回测验证系统**对合格信号做真实成本回测 → 计算期望值 E
5. **纪律执行**：只保留 E > 0.5% 的信号模板，实盘只触发合格信号

---

## 2. 现状基线与差距分析

### 2.1 现状基线（基于代码彻底分析）

| 维度 | 现状 | 评分 |
|---|---|---|
| **因子库** | 29 个因子（6 大类），DAG 拓扑排序，TA-Lib 优先 + Python 回退 | 🟡 75% |
| **因子 API** | V1（7 端点，4 个因 dead import 不可用）+ V2（18 端点，含 portfolio/aggregation/scheduler） | 🟡 70% |
| **事件引擎** | 12 个检测器（金叉死叉/放量/涨停/跳空/布林突破等），无背离/无多周期共振 | 🟡 60% |
| **事件评测** | 胜率/盈亏比/平均收益，涨跌停过滤，无期望值/无成本扣除 | 🟡 60% |
| **回测引擎** | 双轨制：`BaseStrategy.backtest()`（精确成本）vs `backtest_engine.py`（硬编码 *1.0003/*0.9987） | 🔴 50% |
| **策略系统** | 4 策略（ma_cross/volume_breakout/macd/rsi），单因子信号，无组合 | 🟡 60% |
| **预警系统** | 17 指标计算，与因子库算法重复且不一致，已部分被事件系统替代 | 🟡 50% |
| **数据源** | 仅富途单一数据源，无 tushare/akshare，缺财报日历/龙虎榜/解禁/停牌 | 🔴 30% |
| **信号组合引擎** | **彻底缺失**（6 个 PRESETS 只是订阅组合，非 AND 组合） | 🔴 0% |
| **事件过滤引擎** | **彻底缺失**（AnomalyDetector 是事件产生器，非过滤器） | 🔴 0% |
| **前端 K 线** | 1058 行单体，markers 不可点击，无因子叠加，无信号详情，无过滤状态展示 | 🟡 50% |

### 2.2 差距清单（对照用户 4 大核心模块）

#### 模块 1：因子引擎差距

| 用户要求 | 现状 | 差距 | 严重度 |
|---|---|---|---|
| MA 系列 | MA5/10/20/60 ✅ | 完整 | ✅ |
| EMA 系列 | ❌ 缺失（仅 multi_period.py 内联用） | 需注册 EMA5/12/20/26/60 | 🔴 |
| MACD | MACD_DIF + MACD_DEA ✅（histogram 未独立） | 补 MACD_HIST | 🟡 |
| RSI | RSI_14 ✅ | 完整 | ✅ |
| KDJ | KDJ_K + KDJ_D ✅（无 KDJ_J） | 补 KDJ_J = 3K - 2D | 🟡 |
| ATR | ATR_14 ✅ | 完整 | ✅ |
| BOLL | ❌ 缺失（仅 event_engine 内联算） | 需注册 BOLL_UP/MID/LOW | 🔴 |
| 成交量类 | VOL_MA5/20, VOL_RATIO_5/20, VOL_TREND ✅ | 完整 | ✅ |
| 波动率类 | ATR/STD/HL_RATIO/MAX_DD ✅ | 完整 | ✅ |
| 资金流类 | MAIN_INFLOW_5/RATIO ✅ | 完整 | ✅ |
| **背离因子（顶/底）** | **彻底缺失** | 需新建 MACD/RSI/KDJ 背离 6 个因子 | 🔴 |
| **简化中枢因子** | **彻底缺失** | 需新建震荡区间统计因子 | 🔴 |
| **多周期因子** | 架构支持（kline_type 列），但未集成到因子系统 | 需扩展 factor_lib 按 kline_type 参数化 | 🟡 |
| IC/IR 评价 | 前端 UI 完整，后端 `FactorAnalyzer` 被删除，4 端点全挂 | 需重建 analyzer.py 或删除端点 | 🔴 |

#### 模块 2：信号组合引擎差距

| 用户要求 | 现状 | 差距 | 严重度 |
|---|---|---|---|
| 一票否决（AND） | ❌ 无 | 需新建规则引擎 | 🔴 |
| 4 个信号模板 | ❌ 无（6 PRESETS 是订阅组合） | 需实现 4 模板 | 🔴 |
| 弱相关因子筛选 | ❌ 无 | 需实现相关性矩阵 + \|ρ\|<0.5 筛选 | 🔴 |
| 信号去重/冷却期 | ❌ 无 | 需实现同股同日多信号去重 | 🟡 |

#### 模块 3：事件过滤引擎差距

| 用户要求 | 现状 | 差距 | 严重度 |
|---|---|---|---|
| 财报季过滤 | ❌ 无（富途无财报日历） | 需接 akshare 财报日历 | 🔴 |
| 停牌过滤 | ❌ 无 | 需接 akshare 停牌公告 | 🔴 |
| 重组/解禁过滤 | ❌ 无 | 需接 akshare 解禁数据 | 🔴 |
| ST 股过滤 | ⚠️ MarketRules 能识别 ST，仅回测时用 | 需前置到事件检测时 | 🟡 |
| 龙虎榜过滤 | ❌ 无 | 需接 akshare 龙虎榜 + 游资席位库 | 🔴 |
| 涨跌停过滤 | ✅ 评测时已排除 | 已有 | ✅ |
| 舆情过滤 | ❌ 无 | 需接新闻 API + 关键词/LLM | 🔴 |
| 第三方数据源 | ❌ 无 tushare/akshare | 需接入 akshare（免费） | 🔴 |

#### 模块 4：回测验证差距

| 用户要求 | 现状 | 差距 | 严重度 |
|---|---|---|---|
| 真实交易成本 | `BaseStrategy.backtest()` ✅ 走 MarketRules；`backtest_engine.py` ❌ 硬编码 | 废弃 backtest_engine.py 4 方法，统一走 BaseStrategy | 🔴 |
| 基准对比 | ❌ 完全未实现 | 需新增 benchmark df + alpha/beta | 🟡 |
| 期望值计算 | ❌ 完全未实现 | 需新增 E = 胜率×盈利 - (1-胜率)×亏损 - 成本 | 🔴 |
| 防未来函数 | ✅ evaluation.py 严格用未来 K 线；base.py 用 df.iloc[:i+1] | 已有 | ✅ |
| T+1 规则 | ✅ TPlus1Tracker | 已有 | ✅ |
| 涨跌停限制 | ✅ MarketRules.can_buy/can_sell | 已有 | ✅ |
| Walk-forward | ❌ 无 | 需实现滚动回测防过拟合 | 🟡 |

### 2.3 关键 Bug 清单（P0，必须修复）

| # | Bug | 文件:行号 | 影响 |
|---|---|---|---|
| B1 | `factors/__init__.py` 3 处 dead import（fundamental/analyzer/stock_picker 文件不存在） | `backend/factors/__init__.py:39-55` | IC/分层/衰减/选股 4 端点运行时必失败 |
| B2 | `backtest_engine.py` 硬编码成本 *1.0003/*0.9987，未走 MarketRules | `backend/core/backtest_engine.py:95,103,174,181` | 回测收益高估 |
| B3 | `alert_evaluator.py` 17 指标与 `factor_lib.py` 算法不一致（RSI 用 rolling vs Wilder，KDJ 用 ewm vs SMA） | `backend/alerts/alert_evaluator.py:150-376` | 预警与事件系统结果不一致 |
| B4 | 前端 `FactorPanel.tsx:38-68` 多因子选股用 mock 数据 | `features/factor/components/FactorPanel.tsx:38-68` | 多因子选股功能不可用 |
| B5 | 前端 `FactorList.tsx:37-38` 按 technical/fundamental 分类，与后端中文 category 不匹配 | `features/factor/components/FactorList.tsx:37` | 因子分类显示错乱 |
| B6 | LWC v5 `series.setMarkers()` 已废弃，应改用 `createSeriesMarkers` | `KLineChart.tsx:619` | 未来 v6 升级会 break |
| B7 | `key={independentResults...}` 强刷 chart | `KLineView.tsx:444` | 增删指标时 chart 完全重建，丢失缩放状态 |
| B8 | `currentKlineType` 全项目无调用者，事件永远按 K_DAY 查询 | `useStockStore.ts:80` | 切周期后事件 markers 不变 |
| B9 | `onLocateKLine` 回调仅 console.log | `KLineView.tsx:127` | 事件追溯"定位K线"按钮无效 |
| B10 | markers 不可点击（无 `chart.subscribeClick`） | `KLineChart.tsx` | 交易/事件/笔记 marker 无法查看详情 |

---

## 3. 整体架构设计

### 3.1 系统分层架构

```
┌─────────────────────────────────────────────────────────────────┐
│  K 线面板层 (K Line Panel Layer)                                │
│  因子叠加 | 信号箭头 | 事件图标 | 过滤状态 | 多周期副图 | 回测模式│
├─────────────────────────────────────────────────────────────────┤
│  纪律执行层 (Discipline Layer)                                  │
│  E>0.5% 门槛 | 实盘信号扫描 | 信号提醒(WS) | 信号冷却期          │
├─────────────────────────────────────────────────────────────────┤
│  回测验证层 (Backtest Layer)                                    │
│  真实成本(佣金+印花税+滑点) | 期望值E | 基准对比 | Walk-forward  │
├─────────────────────────────────────────────────────────────────┤
│  事件过滤层 (Event Filter Layer)                                │
│  财报季 | 重大事件(停牌/重组/解禁/ST) | 龙虎榜 | 涨跌停 | 舆情  │
├─────────────────────────────────────────────────────────────────┤
│  信号组合层 (Signal Combination Layer)                          │
│  4 模板(趋势确认/有效突破/多周期共振/逃顶) | 一票否决AND | 去重  │
├─────────────────────────────────────────────────────────────────┤
│  因子引擎层 (Factor Engine Layer)                               │
│  经典因子(40+) | 背离因子(6) | 简化中枢(2) | 多周期(7周期)      │
│  DAG 拓扑排序 | TA-Lib 优先 | IC/IR 评价 | 离线批量+实盘增量    │
├─────────────────────────────────────────────────────────────────┤
│  数据层 (Data Layer)                                            │
│  富途 OpenAPI(K线/资金流/财报) + akshare(财报日历/龙虎榜/解禁)  │
│  SQLite(事务) + DuckDB(OLAP) + diskcache(因子缓存)             │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 数据流（端到端）

```
【离线阶段 - 盘后】
  富途 API → K线(日/周/60分/30分) → 因子引擎(DAG批量) → factor_value表
                                                          ↓
                                            信号组合引擎(4模板AND) → 候选信号池
                                                          ↓
                                            事件过滤引擎(5类过滤) → 合格信号池
                                                          ↓
                                            回测验证(真实成本+E) → 信号模板评估报告
                                                          ↓
                                            E>0.5% 的模板入库 → 实盘可用模板

【实盘阶段 - 盘中】
  富途 API → K线(1分/15分/30分) → 因子引擎(增量) → realtime_factor表
                                                          ↓
                                            信号组合引擎(仅E>0.5%模板) → 候选信号
                                                          ↓
                                            事件过滤引擎(实时检查) → 合格信号
                                                          ↓
                                            WebSocket 推送 → K线面板信号箭头 + 信号提醒面板
```

### 3.3 模块依赖关系

```
factor_lib.py (因子库)
   ↓
divergence.py (背离因子) ← 依赖 MACD/RSI/KDJ
zhongshu_simple.py (简化中枢) ← 依赖 close/high/low
   ↓
signal_combination.py (信号组合) ← 依赖因子值
   ↓
event_filter.py (事件过滤) ← 依赖 akshare 数据源
   ↓
backtest (回测验证) ← 依赖合格信号 + MarketRules
   ↓
K线面板 ← 承接所有模块输出
```

### 3.4 KLineChart.tsx 拆分（沿用 V1.0 架构重构方案）

`KLineChart.tsx`（1058 行）拆分为 8 个职责单一的 Manager（详见 V1.0 §3.2，此处不重复），新增：
- `FactorOverlayManager` —— 因子曲线叠加（overlay 指标）
- `SignalMarkerManager` —— 信号箭头 + 过滤状态
- `EventIconManager` —— 事件信息地雷图标
- `MultiPeriodPaneManager` —— 多周期副图（HTF Overlay）

---

## 4. 模块一：因子引擎（核心中的核心）

### 4.1 设计目标

> **每个股票、每个周期的因子值**

- 经典技术因子：40+（MA/EMA/MACD/RSI/KDJ/ATR/BOLL/成交量/波动率/资金流）
- 背离因子：6（MACD 顶/底背离 + RSI 顶/底背离 + KDJ 顶/底背离）
- 简化中枢因子：2（震荡区间强度 + 突破方向）
- 多周期因子：7 个周期独立计算（1分/5分/15分/30分/60分/日/周）
- DAG 拓扑排序，TA-Lib 优先 + 纯 Python 回退
- IC/IR 评价体系重建

### 4.2 因子库扩展清单

#### 4.2.1 现有 29 因子（保留，算法不变）

| 类别 | 因子 | 数量 |
|---|---|---|
| 价格动量 | MA5/10/20/60, ROC_5/20, BIAS_5, CLOSE_POS_60 | 8 |
| K线形态 | KLEN, KMID, KUP, KLOW, DOJI | 5 |
| 成交量 | VOL_MA5/20, VOL_RATIO_5/20, VOL_TREND_5_20 | 5 |
| 波动率 | ATR_14, STD_20, HL_RATIO, MAX_DD_20 | 4 |
| 技术指标 | RSI_14, MACD_DIF, MACD_DEA, KDJ_K, KDJ_D | 5 |
| 资金流 | MAIN_INFLOW_5, MAIN_INFLOW_RATIO_5 | 2 |
| **合计** | | **29** |

#### 4.2.2 新增经典因子（11 个）

| # | factor_id | 类别 | 公式 | depends_on | default_params |
|---|---|---|---|---|---|
| 30 | EMA5 | 均线 | close.ewm(span=5).mean() | [] | span=5 |
| 31 | EMA12 | 均线 | close.ewm(span=12).mean() | [] | span=12 |
| 32 | EMA20 | 均线 | close.ewm(span=20).mean() | [] | span=20 |
| 33 | EMA26 | 均线 | close.ewm(span=26).mean() | [] | span=26 |
| 34 | EMA60 | 均线 | close.ewm(span=60).mean() | [] | span=60 |
| 35 | MACD_HIST | 技术指标 | (MACD_DIF - MACD_DEA) * 2 | ["MACD_DIF","MACD_DEA"] | {} |
| 36 | KDJ_J | 技术指标 | 3 * KDJ_K - 2 * KDJ_D | ["KDJ_K","KDJ_D"] | {} |
| 37 | BOLL_UP | 布林带 | MA20 + 2 * STD20 | ["MA20","STD_20"] | period=20, mult=2 |
| 38 | BOLL_MID | 布林带 | MA20 | ["MA20"] | period=20 |
| 39 | BOLL_LOW | 布林带 | MA20 - 2 * STD20 | ["MA20","STD_20"] | period=20, mult=2 |
| 40 | BOLL_WIDTH | 布林带 | (BOLL_UP - BOLL_LOW) / BOLL_MID * 100 | ["BOLL_UP","BOLL_MID","BOLL_LOW"] | {} |

#### 4.2.3 新增背离因子（6 个，用户强调"最有价值"）

**背离的量化定义**（参考邢不行的实证研究，4 条件）：

**顶背离（Top Divergence）**：
1. 价格创局部高点（`scipy.signal.argrelextrema(close, np.greater, order=5)`）
2. 当前高点是 30 日内新高
3. 当前高点 > 前一个局部高点
4. 指标（MACD.DIF / RSI / KDJ.K）当前值 < 前一个局部高点时的指标值

**底背离（Bottom Divergence）**：对称定义（局部低点 + 30 日新低 + 当前 < 前低 + 指标当前 > 前低时指标值）

| # | factor_id | 类别 | 算法 | depends_on | output_type |
|---|---|---|---|---|---|
| 41 | MACD_TOP_DIV | 背离 | MACD 顶背离（1=触发，0=未触发，-1=失效） | ["MACD_DIF"] | -1/0/1 |
| 42 | MACD_BOTTOM_DIV | 背离 | MACD 底背离 | ["MACD_DIF"] | -1/0/1 |
| 43 | RSI_TOP_DIV | 背离 | RSI 顶背离 | ["RSI_14"] | -1/0/1 |
| 44 | RSI_BOTTOM_DIV | 背离 | RSI 底背离 | ["RSI_14"] | -1/0/1 |
| 45 | KDJ_TOP_DIV | 背离 | KDJ 顶背离 | ["KDJ_K"] | -1/0/1 |
| 46 | KDJ_BOTTOM_DIV | 背离 | KDJ 底背离 | ["KDJ_K"] | -1/0/1 |

**实现伪代码**（`backend/factors/divergence.py`）：

```python
import numpy as np
from scipy.signal import argrelextrema

def detect_top_divergence(close: np.ndarray, indicator: np.ndarray, 
                          order: int = 5, lookback: int = 30) -> np.ndarray:
    """
    顶背离检测（天然防未来函数：argrelextrema 只用 order 窗口内的数据）
    
    Args:
        close: 收盘价序列
        indicator: 指标值序列（如 MACD.DIF / RSI / KDJ.K）
        order: 局部极值窗口（默认 5，即前后各 5 根 K 线）
        lookback: 新高判定窗口（默认 30 日）
    
    Returns:
        np.ndarray: 1=触发顶背离, 0=未触发, -1=失效
    """
    n = len(close)
    result = np.zeros(n)
    
    # 1. 找局部高点（order 窗口内最大值）
    local_max_idx = argrelextrema(close, np.greater, order=order)[0]
    
    for i, idx in enumerate(local_max_idx):
        if idx < lookback:
            continue
        # 2. 当前高点是否 30 日新高
        if close[idx] != close[idx-lookback:idx+1].max():
            continue
        # 3. 是否有前一个局部高点
        if i == 0:
            continue
        prev_idx = local_max_idx[i-1]
        # 4. 价格创新高但指标未创新高 → 顶背离
        if close[idx] > close[prev_idx] and indicator[idx] < indicator[prev_idx]:
            result[idx] = 1  # 触发
            # 标记后续 K 线为"已触发"直到失效
            for j in range(idx+1, n):
                if close[j] < close[idx]:  # 价格跌破高点 → 失效
                    result[j] = -1
                    break
                result[j] = 1
    return result


def detect_bottom_divergence(close: np.ndarray, indicator: np.ndarray,
                              order: int = 5, lookback: int = 30) -> np.ndarray:
    """底背离检测：对称实现"""
    # 同上，argrelextrema(close, np.less, order=order) + 价格新低 + 指标未新低
    ...


# 注册到 FACTOR_REGISTRY
FACTOR_REGISTRY["MACD_TOP_DIV"] = {
    "compute": lambda df: detect_top_divergence(df["close"].values, df["MACD_DIF"].values),
    "depends_on": ["MACD_DIF"],
    "category": "背离",
    "output_type": "categorical",  # -1/0/1
    "default_params": {"order": 5, "lookback": 30},
    "description": "MACD 顶背离：价格新高但 DIF 未新高，趋势衰竭信号",
}
# ... 其余 5 个背离因子同理
```

**关键工程细节**：
- `scipy.signal.argrelextrema` 的 `order=5` 表示"前后各 5 根 K 线内最大/最小"，**天然避免未来函数**（只用历史窗口）
- 背离因子输出三态：1=触发 / 0=未触发 / -1=失效，便于信号组合引擎判断
- 实证参考：邢不行全 A 股 12 万次回测，**底背离 5 日后 54% 上涨概率，顶背离有效性差**

#### 4.2.4 新增简化中枢因子（2 个，震荡区间统计）

**简化中枢定义**（非缠论递归）：N 日内价格在 [low, high] 区间震荡的统计区域，用 DBSCAN 聚类识别箱体。

| # | factor_id | 类别 | 算法 | depends_on | output_type |
|---|---|---|---|---|---|
| 47 | BOX_STRENGTH | 简化中枢 | 震荡区间强度（DBSCAN 聚类后箱体高度/整体波动比） | [] | 0~1 |
| 48 | BOX_BREAKOUT | 简化中枢 | 突破方向（1=向上突破, -1=向下突破, 0=区间内） | [] | -1/0/1 |

**实现伪代码**（`backend/factors/zhongshu_simple.py`）：

```python
from sklearn.cluster import DBSCAN
import numpy as np

def compute_box_strength(close: np.ndarray, high: np.ndarray, low: np.ndarray,
                         period: int = 20, eps: float = 0.05, 
                         min_samples: int = 5) -> float:
    """
    震荡区间强度（简化中枢）
    
    Args:
        close: 收盘价序列
        high/low: 最高/最低价序列
        period: 回看窗口
        eps: DBSCAN 聚类半径（价格相对偏离，默认 5%）
        min_samples: DBSCAN 最小样本数
    
    Returns:
        float: 0~1，值越大表示震荡越密集（中枢越强）
    """
    if len(close) < period:
        return 0.0
    
    # 取最近 period 根 K 线的 [low, high] 价格对
    recent_low = low[-period:]
    recent_high = high[-period:]
    
    # 构造价格区间样本：(mid_price, range)
    mid_prices = (recent_low + recent_high) / 2
    ranges = recent_high - recent_low
    
    # 标准化（用当前 close 做基准）
    current_close = close[-1]
    normalized_mid = mid_prices / current_close
    normalized_range = ranges / current_close
    
    # DBSCAN 聚类（按 mid_price 聚类）
    X = normalized_mid.reshape(-1, 1)
    clustering = DBSCAN(eps=eps, min_samples=min_samples).fit(X)
    
    # 找最大簇
    labels = clustering.labels_
    unique_labels, counts = np.unique(labels[labels >= 0], return_counts=True)
    if len(unique_labels) == 0:
        return 0.0
    
    largest_cluster_size = counts.max()
    cluster_strength = largest_cluster_size / period  # 0~1
    
    # 箱体高度过滤（太窄的箱体不算中枢）
    largest_label = unique_labels[counts.argmax()]
    cluster_mids = normalized_mid[labels == largest_label]
    box_height = cluster_mids.max() - cluster_mids.min()
    
    if box_height < 0.02:  # 箱体高度 < 2% 不算
        return 0.0
    
    return float(cluster_strength)


def compute_box_breakout(close: np.ndarray, high: np.ndarray, low: np.ndarray,
                         period: int = 20, eps: float = 0.05,
                         min_samples: int = 5) -> int:
    """
    突破方向：1=向上突破, -1=向下突破, 0=区间内
    """
    # 1. 同上找最大簇
    # 2. 计算箱体上下沿 box_high, box_low
    # 3. 当前 close vs box_high/box_low
    current_close = close[-1]
    box_high = ...  # 最大簇的 high.max()
    box_low = ...   # 最大簇的 low.min()
    
    if current_close > box_high * 1.01:  # 突破 1%
        return 1
    elif current_close < box_low * 0.99:
        return -1
    return 0
```

**关键工程细节**：
- DBSCAN 参数：`eps=0.05~0.2`（价格偏离 5%-20%），`min_samples=5~10`（至少 5-10 根 K 线聚集）
- 过滤条件：`min_span=5`（至少 5 根 K 线）、`min_height=0.02`（箱体高度至少 2%）
- 输出三态便于信号组合

#### 4.2.5 多周期因子架构

**设计**：因子本身不绑定周期，由调用方传 `kline_type` 参数决定用哪个周期的 K 线计算。

```python
# backend/factors/factor_lib.py 扩展
class FactorScheduler:
    def compute(self, df: pd.DataFrame, factor_ids: list[str], 
                kline_type: str = "K_DAY") -> pd.DataFrame:
        """
        按指定 K 线周期计算因子
        :param df: 该周期的 K 线数据
        :param factor_ids: 要计算的因子 ID 列表
        :param kline_type: K_DAY/K_WEEK/K_60M/K_30M/K_15M/K_5M/K_1M
        """
        # DAG 拓扑排序后逐个计算（逻辑不变，只是入参 df 不同）
        ...
```

**前端多周期切换**：
- `useFactorStore` 新增 `currentFactorPeriod: KlineType`
- FactorPanel 暴露周期切换器（1分/5分/15分/30分/60分/日/周）
- 切换时重新调 `/api/factor_v2/realtime_factor/{code}?kline_type=xxx`

### 4.3 因子总数汇总

| 类别 | 现有 | 新增 | 合计 |
|---|---|---|---|
| 价格动量 | 8 | 0 | 8 |
| 均线 | 0 | 5（EMA5/12/20/26/60） | 5 |
| K线形态 | 5 | 0 | 5 |
| 成交量 | 5 | 0 | 5 |
| 波动率 | 4 | 0 | 4 |
| 技术指标 | 5 | 2（MACD_HIST, KDJ_J） | 7 |
| 布林带 | 0 | 4（BOLL_UP/MID/LOW/WIDTH） | 4 |
| 背离 | 0 | 6（MACD/RSI/KDJ 顶底） | 6 |
| 简化中枢 | 0 | 2（BOX_STRENGTH, BOX_BREAKOUT） | 2 |
| 资金流 | 2 | 0 | 2 |
| **合计** | **29** | **19** | **48** |

✅ **满足用户"20-30 经典 + 背离 + 简化中枢 + 多周期"要求**

### 4.4 IC/IR 评价体系重建

**现状**：`backend/factors/analyzer.py` 被删除，4 个端点全挂。需重建。

**新建 `backend/factors/analyzer.py`**：

```python
import numpy as np
import pandas as pd
from dataclasses import dataclass

@dataclass
class ICResult:
    factor: str
    ic_series: list[dict]  # [{time, ic}]
    ic_mean: float
    ic_std: float
    ic_ir: float           # IC Information Ratio = ic_mean / ic_std
    ic_positive_pct: float # IC > 0 的比例
    rank_ic_mean: float    # Spearman 秩相关 IC
    rank_ic_ir: float
    sample_size: int

class FactorAnalyzer:
    """因子评价分析器"""
    
    def calculate_ic(self, factor_values: pd.Series, forward_returns: pd.Series,
                     method: str = "pearson") -> ICResult:
        """
        计算 IC（Information Coefficient）
        
        Args:
            factor_values: 因子值序列（按时间排序）
            forward_returns: 未来 N 天收益率序列
            method: pearson | spearman（秩相关）
        
        Returns:
            ICResult: IC 均值/标准差/IR/正比例
        """
        # 按时间对齐
        aligned = pd.DataFrame({"factor": factor_values, "ret": forward_returns}).dropna()
        if len(aligned) < 5:
            return ICResult(..., sample_size=len(aligned))
        
        # 滚动计算 IC（按月或按季滚动）
        ic_series = aligned.resample("M").apply(
            lambda x: x["factor"].corr(x["ret"], method=method) if len(x) > 1 else np.nan
        ).dropna()
        
        return ICResult(
            factor=factor_values.name,
            ic_series=[{"time": t.isoformat(), "ic": v} for t, v in ic_series.items()],
            ic_mean=float(ic_series.mean()),
            ic_std=float(ic_series.std()),
            ic_ir=float(ic_series.mean() / ic_series.std()) if ic_series.std() > 0 else 0,
            ic_positive_pct=float((ic_series > 0).mean()),
            rank_ic_mean=...,  # spearman
            rank_ic_ir=...,
            sample_size=len(aligned),
        )
    
    def layer_backtest(self, factor_values: pd.Series, forward_returns: pd.Series,
                       n_layers: int = 5) -> dict:
        """
        分层回测：按因子值分 N 层，计算各层未来收益
        :return: {layer_1: {avg_return, win_rate}, ..., top_minus_bottom: 多空收益}
        """
        ...
    
    def factor_decay(self, factor_values: pd.Series, price: pd.Series,
                     max_days: int = 30) -> dict:
        """
        因子衰减分析：因子触发后 1/3/5/10/20/30 天的收益变化
        :return: {decay_curve: [{day, avg_return}], half_life: 衰减半周期}
        """
        ...
```

**修复 B1**：重建 `analyzer.py` + `stock_picker.py`（多因子选股）+ 删除 `fundamental.py` 引用（基本面因子不在本期范围）。

### 4.5 因子库统一原则（修复 B3）

**问题**：`alert_evaluator.py` 17 指标 vs `factor_lib.py` 29 因子 vs `multi_period.py` EMA vs `strategies/ma_strategy.py` calc_ema —— 4 处独立 EMA 实现，算法不一致。

**解决方案**：

```python
# backend/alerts/alert_evaluator.py 改造
from backend.factors.factor_lib import FactorScheduler, FACTOR_REGISTRY

# V2 §2.4 的 INDICATOR_TO_FACTOR_ID_MAP 已有，强化为强制走 factor_lib
INDICATOR_TO_FACTOR_ID_MAP = {
    "SMA": "MA", "EMA": "EMA20", "MACD": "MACD_DIF", "RSI": "RSI_14",
    "KDJ": "KDJ_K", "BOLL": "BOLL_MID", "ATR": "ATR_14", "OBV": None,  # OBV 待补
    "WR": None, "CCI": None, "DMI": None, "SAR": None, "VWAP": None,
    "BIAS": "BIAS_5", "TRIX": None, "DMA": None, "ROC": "ROC_5",
}

def evaluate_rule(self, df, conditions, logic):
    # 1. 收集所有 conditions 用到的 indicator
    needed_factors = [INDICATOR_TO_FACTOR_ID_MAP[c["indicator"]] for c in conditions]
    needed_factors = [f for f in needed_factors if f]  # 过滤 None
    
    # 2. 统一调 factor_lib 计算（算法唯一来源）
    factor_df = FactorScheduler().compute(df, needed_factors)
    
    # 3. 评估条件
    for cond in conditions:
        factor_id = INDICATOR_TO_FACTOR_ID_MAP[cond["indicator"]]
        value = factor_df[factor_id].iloc[-1]
        # ... operator 比较
```

**缺失因子补全**：OBV / WR / CCI / DMI / SAR / VWAP / TRIX / DMA（8 个）注册到 FACTOR_REGISTRY，总计因子数达 56 个。

---

## 5. 模块二：信号组合引擎

### 5.1 设计目标

> **一票否决制（AND）：3-5 个弱相关因子同时满足才出信号，有一个不满足就否决**

**禁忌**：
- ❌ 打分制（强因子掩盖弱因子）
- ❌ 超过 5 个因子（信息冗余）
- ❌ 高相关因子堆砌（ρ > 0.5）

### 5.2 规则引擎设计

#### 5.2.1 规则数据结构

```python
# backend/core/signal_combination.py
from pydantic import BaseModel
from typing import Literal

class FactorCondition(BaseModel):
    """单个因子条件"""
    factor_id: str                    # 如 "MA5", "MACD_DIF", "RSI_BOTTOM_DIV"
    operator: Literal[">", "<", ">=", "<=", "==", "cross_above", "cross_below"]
    value: float | str                # 数值或另一个因子 ID（如 "MA20"）
    params: dict = {}                 # 因子参数覆盖

class SignalRule(BaseModel):
    """信号规则（一票否决）"""
    id: str
    name: str                         # 如 "趋势确认信号"
    template: Literal["trend_confirm", "breakout_effective", "multi_period_resonance", "escape_top", "custom"]
    conditions: list[FactorCondition] # 3-5 个条件（AND）
    direction: Literal["buy", "sell"] # 买入信号 / 卖出信号
    cooldown_days: int = 3            # 冷却期：同股 N 天内不重复触发
    enabled: bool = True

class SignalResult(BaseModel):
    """信号触发结果"""
    rule_id: str
    rule_name: str
    code: str
    kline_type: str
    time_key: str                     # 触发时间
    trigger_price: float
    direction: Literal["buy", "sell"]
    factor_values: dict               # 触发时各因子值 {factor_id: value}
    filtered: bool = False            # 是否被事件过滤引擎否决
    filter_reasons: list[str] = []    # 否决原因
```

#### 5.2.2 规则引擎实现

```python
# backend/core/signal_combination.py
import pandas as pd
from datetime import datetime, timedelta

class SignalCombinationEngine:
    """信号组合引擎（一票否决制）"""
    
    def __init__(self, factor_scheduler, db):
        self.factor_scheduler = factor_scheduler
        self.db = db
    
    def scan(self, code: str, kline_type: str, rules: list[SignalRule]) -> list[SignalResult]:
        """
        扫描某股票某周期的所有规则
        :return: 触发的信号列表
        """
        # 1. 拉 K 线
        df = self._get_kline(code, kline_type)
        if df is None or len(df) < 60:
            return []
        
        # 2. 收集所有规则用到的因子（去重）
        all_factor_ids = set()
        for rule in rules:
            for cond in rule.conditions:
                all_factor_ids.add(cond.factor_id)
        
        # 3. 统一计算因子（DAG 拓扑）
        factor_df = self.factor_scheduler.compute(df, list(all_factor_ids), kline_type)
        
        # 4. 逐规则评估
        results = []
        for rule in rules:
            if not rule.enabled:
                continue
            signals = self._evaluate_rule(rule, factor_df, code, kline_type)
            results.extend(signals)
        
        # 5. 信号去重 + 冷却期
        results = self._apply_cooldown(results, code)
        
        return results
    
    def _evaluate_rule(self, rule: SignalRule, factor_df: pd.DataFrame,
                       code: str, kline_type: str) -> list[SignalResult]:
        """评估单条规则（一票否决）"""
        signals = []
        last_signal_time = self._get_last_signal_time(rule.id, code)
        
        for i in range(len(factor_df)):
            # 一票否决：任一条件不满足则跳过
            all_met = True
            factor_values = {}
            
            for cond in rule.conditions:
                value = factor_df[cond.factor_id].iloc[i]
                target = cond.value if isinstance(cond.value, (int, float)) \
                         else factor_df[cond.value].iloc[i]
                factor_values[cond.factor_id] = float(value) if pd.notna(value) else None
                
                if not self._check_condition(value, cond.operator, target, factor_df, i):
                    all_met = False
                    break  # 一票否决，跳出
            
            if all_met:
                time_key = str(factor_df.iloc[i]["time_key"])
                # 冷却期检查
                if last_signal_time and self._within_cooldown(time_key, last_signal_time, rule.cooldown_days):
                    continue
                
                signals.append(SignalResult(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    code=code,
                    kline_type=kline_type,
                    time_key=time_key,
                    trigger_price=float(factor_df.iloc[i]["close"]),
                    direction=rule.direction,
                    factor_values=factor_values,
                ))
                last_signal_time = time_key
        
        return signals
    
    def _check_condition(self, value, operator, target, df, idx) -> bool:
        """单条件检查（含 cross_above/cross_below）"""
        if pd.isna(value) or pd.isna(target):
            return False
        
        if operator == ">": return value > target
        if operator == "<": return value < target
        if operator == ">=": return value >= target
        if operator == "<=": return value <= target
        if operator == "==": return abs(value - target) < 1e-6
        if operator == "cross_above":
            if idx == 0: return False
            prev_value = df.iloc[idx-1][...]  # 前一根的因子值
            return prev_value <= target and value > target
        if operator == "cross_below":
            if idx == 0: return False
            prev_value = df.iloc[idx-1][...]
            return prev_value >= target and value < target
        return False
```

### 5.3 四个经典信号模板

#### 5.3.1 模板 1：趋势确认信号（买入）

**业务逻辑**：MA20 向上 + MACD 金叉 + 放量

```python
TREND_CONFIRM_BUY = SignalRule(
    id="tmpl_trend_confirm_buy",
    name="趋势确认信号",
    template="trend_confirm",
    direction="buy",
    cooldown_days=3,
    conditions=[
        # 1. MA20 向上（今日 MA20 > 5 日前 MA20）
        FactorCondition(
            factor_id="MA20",
            operator=">",
            value="MA20",  # 特殊：与自己 5 日前比，引擎内特殊处理
            params={"_lookback": 5},
        ),
        # 2. MACD 金叉（DIF 上穿 DEA）
        FactorCondition(
            factor_id="MACD_DIF",
            operator="cross_above",
            value="MACD_DEA",
        ),
        # 3. 放量（VOL_RATIO_20 >= 1.5）
        FactorCondition(
            factor_id="VOL_RATIO_20",
            operator=">=",
            value=1.5,
        ),
    ],
)
```

**弱相关性检验**：MA20（趋势）/ MACD（动量）/ VOL_RATIO（量能）—— 三类不同业务含义，|ρ| < 0.5。

#### 5.3.2 模板 2：有效突破信号（买入）

**业务逻辑**：价格新高 + ATR 过滤 + 主力流入

```python
BREAKOUT_EFFECTIVE_BUY = SignalRule(
    id="tmpl_breakout_effective_buy",
    name="有效突破信号",
    template="breakout_effective",
    direction="buy",
    cooldown_days=5,
    conditions=[
        # 1. 价格创 60 日新高
        FactorCondition(
            factor_id="CLOSE_POS_60",
            operator="==",
            value=1.0,  # 在 60 日 [low, high] 的 100% 位置
        ),
        # 2. ATR 过滤（当日振幅 > 0.5 * ATR，确认有效突破非窄幅）
        FactorCondition(
            factor_id="HL_RATIO",
            operator=">=",
            value=0.5,  # 当日振幅 >= 0.5%（需引擎内换算为 ATR 比例）
        ),
        # 3. 主力资金净流入（MAIN_INFLOW_RATIO_5 > 0）
        FactorCondition(
            factor_id="MAIN_INFLOW_RATIO_5",
            operator=">",
            value=0,
        ),
    ],
)
```

#### 5.3.3 模板 3：多周期共振信号（买入）

**业务逻辑**：日线向上 + 60 分背离 + 15 分止跌

```python
MULTI_PERIOD_RESONANCE_BUY = SignalRule(
    id="tmpl_multi_period_resonance_buy",
    name="多周期共振信号",
    template="multi_period_resonance",
    direction="buy",
    cooldown_days=5,
    conditions=[
        # 1. 日线 MA20 向上（大周期趋势）
        FactorCondition(
            factor_id="MA20",
            operator=">",
            value="MA20",
            params={"_kline_type": "K_DAY", "_lookback": 5},
        ),
        # 2. 60 分钟 RSI 底背离（中周期反转信号）
        FactorCondition(
            factor_id="RSI_BOTTOM_DIV",
            operator="==",
            value=1,
            params={"_kline_type": "K_60M"},
        ),
        # 3. 15 分钟 MACD 金叉（小周期入场）
        FactorCondition(
            factor_id="MACD_DIF",
            operator="cross_above",
            value="MACD_DEA",
            params={"_kline_type": "K_15M"},
        ),
    ],
)
```

**关键工程点**：多周期共振需要引擎支持"跨周期条件"——`_kline_type` 参数指定该条件用哪个周期的因子值。引擎内部：
1. 对每个 `_kline_type` 分别拉 K 线 + 算因子
2. 按时间对齐到主周期（如日线触发时，查同一时刻的 60 分/15 分因子值）

#### 5.3.4 模板 4：逃顶信号（卖出）

**业务逻辑**：价格新高 + MACD 不新高 + 缩量

```python
ESCAPE_TOP_SELL = SignalRule(
    id="tmpl_escape_top_sell",
    name="逃顶信号",
    template="escape_top",
    direction="sell",
    cooldown_days=3,
    conditions=[
        # 1. 价格创 60 日新高
        FactorCondition(
            factor_id="CLOSE_POS_60",
            operator="==",
            value=1.0,
        ),
        # 2. MACD 顶背离（DIF 未新高）
        FactorCondition(
            factor_id="MACD_TOP_DIV",
            operator="==",
            value=1,
        ),
        # 3. 缩量（VOL_RATIO_20 < 0.8）
        FactorCondition(
            factor_id="VOL_RATIO_20",
            operator="<",
            value=0.8,
        ),
    ],
)
```

### 5.4 弱相关性筛选

**新建 `backend/factors/correlation.py`**：

```python
class FactorCorrelationAnalyzer:
    """因子相关性分析"""
    
    def compute_correlation_matrix(self, factor_df: pd.DataFrame) -> pd.DataFrame:
        """计算因子两两相关系数矩阵（Pearson）"""
        return factor_df.corr(method="pearson")
    
    def filter_weak_correlation(self, factor_ids: list[str], 
                                 threshold: float = 0.5) -> list[list[str]]:
        """
        筛选弱相关因子组
        :return: 分组列表，每组内因子两两 |ρ| < threshold
        """
        corr = self.compute_correlation_matrix(...)
        groups = []
        for fid in factor_ids:
            placed = False
            for group in groups:
                if all(abs(corr.loc[fid, g]) < threshold for g in group):
                    group.append(fid)
                    placed = True
                    break
            if not placed:
                groups.append([fid])
        return groups
    
    def suggest_combination(self, factor_ids: list[str], n: int = 3) -> list[list[str]]:
        """推荐 n 个弱相关因子组合（用于信号模板编辑）"""
        groups = self.filter_weak_correlation(factor_ids, threshold=0.5)
        # 从不同组各取 1 个，组合数 C(组1,1) × C(组2,1) × ...
        ...
```

**前端 UI**：信号模板编辑器内置"因子相关性热力图"，用户选因子时实时显示 |ρ|，超阈值标红警告。

### 5.5 信号去重与冷却期

```python
def _apply_cooldown(self, signals: list[SignalResult], code: str) -> list[SignalResult]:
    """同股同规则 N 天内不重复触发"""
    deduped = []
    last_trigger = {}  # {rule_id: last_time_key}
    
    for sig in signals:
        last = last_trigger.get(sig.rule_id)
        if last and self._within_cooldown(sig.time_key, last, 
                                           self._get_cooldown(sig.rule_id)):
            continue
        deduped.append(sig)
        last_trigger[sig.rule_id] = sig.time_key
    
    return deduped
```

### 5.6 信号模板 API

```
POST /api/signals/scan              # 扫描某股票的信号（传入 rule_ids 或 template）
POST /api/signals/rules             # 创建自定义规则
GET  /api/signals/rules             # 列出所有规则
GET  /api/signals/templates         # 列出 4 个内置模板
PUT  /api/signals/rules/{id}        # 更新规则
DELETE /api/signals/rules/{id}      # 删除规则
POST /api/signals/correlation       # 计算因子相关性矩阵
GET  /api/signals/history           # 查询历史信号（含过滤状态）
```

---

## 6. 模块三：事件过滤引擎

### 6.1 设计目标

> **核心逻辑：不找好信号，只排除坏信号！**
> 技术信号出来后，过 5 个过滤器，有一个不满足就否决。

### 6.2 五类过滤器设计

#### 6.2.1 过滤器 1：财报季过滤

**规则**：财报披露日前后 N 天不交易（N=3 保守，N=5 更保守）

**数据源**：akshare `stock_report_disclosure`（财报披露时间表）

```python
# backend/core/event_filter.py
from datetime import datetime, timedelta
import akshare as ak

class EarningsFilter:
    """财报季过滤器"""
    
    REPORT_TYPES = {
        "year": "年报",       # 4 月 30 日前披露
        "q1": "一季报",       # 4 月 30 日前
        "half": "中报",       # 8 月 31 日前
        "q3": "三季报",       # 10 月 31 日前
    }
    
    def __init__(self, db, buffer_days: int = 3):
        self.db = db
        self.buffer_days = buffer_days
        self._cache = {}  # {code: [disclosure_dates]}
    
    def load_disclosure_calendar(self, year: int, report_type: str):
        """从 akshare 加载财报披露日历"""
        df = ak.stock_report_disclosure(date=year, period=report_type)
        # 写入数据库 event_calendar 表
        for _, row in df.iterrows():
            self.db.save_event_calendar({
                "code": row["code"],
                "event_type": "earnings",
                "report_type": report_type,
                "disclosure_date": row["disclosure_date"],
            })
    
    def filter(self, code: str, signal_date: str) -> tuple[bool, str]:
        """
        :return: (passed, reason)
        """
        dates = self._get_disclosure_dates(code)
        signal_dt = datetime.strptime(signal_date, "%Y-%m-%d")
        
        for d in dates:
            disclosure_dt = datetime.strptime(d, "%Y-%m-%d")
            delta = abs((signal_dt - disclosure_dt).days)
            if delta <= self.buffer_days:
                return False, f"财报季过滤：{d} 披露{self.REPORT_TYPES.get(...)}，前后 {self.buffer_days} 天不交易"
        
        return True, ""
```

#### 6.2.2 过滤器 2：重大事件过滤

**规则**：停牌 / 重组 / 解禁 / ST，信号作废

**数据源**：
- 停牌：akshare `stock_suspend` / 富途 K 线无数据判定
- 重组：akshare `stock_major_announcement`（重大事项公告）
- 解禁：akshare `stock_restricted_release`（限售股解禁）
- ST：股票名称含 "ST"/"*ST"（富途 `get_stock_basicinfo`）

```python
class MajorEventFilter:
    """重大事件过滤器"""
    
    def filter(self, code: str, signal_date: str) -> tuple[bool, str]:
        # 1. 停牌检查（信号日是否在停牌期）
        if self._is_suspended(code, signal_date):
            return False, "停牌过滤：信号日处于停牌期"
        
        # 2. 重组公告检查（信号日前后 30 天内有重组公告）
        if self._has_reorg_announcement(code, signal_date, window=30):
            return False, "重组过滤：30 天内有重组公告"
        
        # 3. 解禁检查（信号日前后 30 天内有解禁）
        if self._has_restricted_release(code, signal_date, window=30):
            return False, "解禁过滤：30 天内有限售股解禁"
        
        # 4. ST 检查
        if self._is_st_stock(code, signal_date):
            return False, "ST 过滤：股票被 ST/*ST"
        
        return True, ""
    
    def _is_suspended(self, code, date) -> bool:
        # 从 event_calendar 表查停牌记录
        return self.db.has_suspend_record(code, date)
    
    def _is_st_stock(self, code, date) -> bool:
        # 从 stock_basic 表查股票名称
        name = self.db.get_stock_name(code, date)
        return "ST" in name or "*ST" in name
```

#### 6.2.3 过滤器 3：龙虎榜过滤

**规则**：游资一日游的突破直接过滤

**数据源**：akshare `stock_lhb_detail_em`（龙虎榜明细）

**游资席位名单库**（一线游资，公开名单）：
- 中信证券股份有限公司上海溧阳路证券营业部
- 中国银河证券股份有限公司绍兴营业部
- 华泰证券股份有限公司深圳益田路荣超商务中心证券营业部
- 国泰君安证券股份有限公司上海江苏路证券营业部
- 中信证券股份有限公司上海环球金融中心证券营业部
- ...（完整名单维护在 `data/dragon_tiger_seats.json`）

```python
class DragonTigerFilter:
    """龙虎榜过滤器"""
    
    def __init__(self, db, hot_money_seats: list[str]):
        self.db = db
        self.hot_money_seats = set(hot_money_seats)
    
    def filter(self, code: str, signal_date: str) -> tuple[bool, str]:
        """信号日 + 前 1 日有龙虎榜记录，且买入方为一线游资 → 过滤"""
        lhb_records = self.db.get_lhb_records(code, signal_date, lookback=2)
        
        for record in lhb_records:
            buyers = record["buy_seats"]
            hot_money_buyers = [s for s in buyers if s["seat"] in self.hot_money_seats]
            
            if hot_money_buyers:
                # 判定是否"一日游"：买入金额 > 卖出金额 3 倍 + 次日有卖出记录
                is_one_day_tour = self._is_one_day_tour(code, signal_date, hot_money_buyers)
                if is_one_day_tour:
                    return False, f"龙虎榜过滤：一线游资 {hot_money_buyers[0]['seat']} 一日游"
        
        return True, ""
```

#### 6.2.4 过滤器 4：涨跌停过滤

**规则**：连续涨跌停，技术面失效

**现状**：`evaluation.py:120-123` 评测时已排除涨跌停信号，但**事件检测时未过滤**。需前置到事件检测/信号组合阶段。

```python
class LimitMoveFilter:
    """涨跌停过滤器"""
    
    def filter(self, code: str, signal_date: str, 
               kline_df: pd.DataFrame) -> tuple[bool, str]:
        """
        :param kline_df: 含 signal_date 当日及前 3 日 K 线
        """
        # 1. 买入信号：信号日已涨停 → 无法买入
        # 2. 买入信号：前 2 日连续涨停 → 技术面失效
        # 3. 卖出信号：信号日已跌停 → 无法卖出
        
        limit_pct = self._get_limit_pct(code)  # 主板 10%, 创业板/科创板 20%
        
        recent = kline_df.tail(3)
        for _, row in recent.iterrows():
            change_rate = row["change_rate"]
            if change_rate >= limit_pct * 0.95:  # 涨停
                if row["time_key"] == signal_date:
                    return False, "涨停过滤：信号日已涨停，无法买入"
                # 连续 2 日涨停
                ...
        
        return True, ""
```

#### 6.2.5 过滤器 5：舆情过滤

**规则**：重大利空过滤买入信号

**数据源**：
- akshare `stock_news_em`（个股新闻）
- 关键词库（`data/negative_keywords.json`）：立案调查/退市/违规/暴雷/亏损/减持/质押爆仓...
- 可选：LLM 二次判定（调用 z-ai-web-dev-sdk）

```python
class SentimentFilter:
    """舆情过滤器"""
    
    NEGATIVE_KEYWORDS = [
        "立案调查", "退市", "违规", "暴雷", "亏损", "减持",
        "质押爆仓", "证监会处罚", "暂停上市", "重大诉讼",
    ]
    
    def filter(self, code: str, signal_date: str, 
               lookback_days: int = 3) -> tuple[bool, str]:
        """信号日前 N 天内有重大利空新闻 → 过滤买入信号"""
        news = self.db.get_news(code, signal_date, lookback_days)
        
        for n in news:
            # 1. 关键词匹配（快速过滤）
            if any(kw in n["title"] for kw in self.NEGATIVE_KEYWORDS):
                return False, f"舆情过滤：{n['published_at']} 含利空关键词「{kw}」"
            
            # 2. 可选 LLM 判定（成本高，仅对候选新闻）
            if self._is_negative_by_llm(n["title"] + n["summary"]):
                return False, f"舆情过滤：{n['published_at']} LLM 判定为重大利空"
        
        return True, ""
    
    def _is_negative_by_llm(self, text: str) -> bool:
        # 调用 z-ai-web-dev-sdk LLM
        # prompt: "判断以下新闻是否为重大利空（影响股价下跌 > 5%）：{text}。只回答 是/否"
        ...
```

### 6.3 过滤引擎统一接口

```python
# backend/core/event_filter.py
class EventFilterEngine:
    """事件过滤引擎（5 类过滤器串联）"""
    
    def __init__(self, db):
        self.filters = [
            EarningsFilter(db, buffer_days=3),
            MajorEventFilter(db),
            DragonTigerFilter(db, hot_money_seats=load_seats()),
            LimitMoveFilter(db),
            SentimentFilter(db),
        ]
    
    def filter_signal(self, signal: SignalResult) -> SignalResult:
        """
        对信号过 5 类过滤器，任一不满足即否决
        :return: 更新后的 SignalResult（含 filtered / filter_reasons）
        """
        signal.filtered = False
        signal.filter_reasons = []
        
        for f in self.filters:
            passed, reason = f.filter(signal.code, signal.time_key)
            if not passed:
                signal.filtered = True
                signal.filter_reasons.append(reason)
                # 一票否决，但继续跑其他过滤器收集所有原因（便于 UI 展示）
        
        return signal
    
    def batch_filter(self, signals: list[SignalResult]) -> list[SignalResult]:
        """批量过滤（用于离线扫描）"""
        return [self.filter_signal(s) for s in signals]
```

### 6.4 第三方数据源接入（akshare）

**新建 `backend/data_sources/akshare_client.py`**：

```python
import akshare as ak
import pandas as pd
from datetime import datetime

class AkShareClient:
    """akshare 数据源客户端（免费，无需 token）"""
    
    def get_earnings_calendar(self, year: int, period: str = "year") -> pd.DataFrame:
        """财报披露日历"""
        return ak.stock_report_disclosure(date=year, period=period)
    
    def get_suspend_list(self, date: str) -> pd.DataFrame:
        """停牌股票列表"""
        return ak.stock_suspend(date=date)
    
    def get_lhb_detail(self, start_date: str, end_date: str) -> pd.DataFrame:
        """龙虎榜明细"""
        return ak.stock_lhb_detail_em(start_date=start_date, end_date=end_date)
    
    def get_restricted_release(self, start_date: str, end_date: str) -> pd.DataFrame:
        """限售股解禁"""
        return ak.stock_restricted_release_detail_sina(start_date=start_date, end_date=end_date)
    
    def get_stock_news(self, code: str) -> pd.DataFrame:
        """个股新闻"""
        return ak.stock_news_em(symbol=code)
    
    def get_major_announcement(self, code: str, date: str) -> pd.DataFrame:
        """重大事项公告"""
        return ak.stock_major_announcement(symbol=code, start_date=date, end_date=date)
```

**定时任务**：每日盘前（08:00）拉取当日事件数据写入 `event_calendar` 表。

### 6.5 事件过滤 API

```
GET  /api/event_filter/check?code=&date=          # 检查某股某日是否通过 5 类过滤
GET  /api/event_filter/earnings/{code}            # 查询财报披露日历
GET  /api/event_filter/lhb/{code}                 # 查询龙虎榜记录
GET  /api/event_filter/news/{code}                # 查询个股新闻
GET  /api/event_filter/suspend/{code}             # 查询停牌记录
POST /api/event_filter/refresh                    # 手动刷新事件数据
GET  /api/event_filter/stats                      # 过滤统计（各类过滤触发次数）
```

---

## 7. 模块四：回测与验证系统

### 7.1 设计目标

> **保命的模块：数据真实 + 计算真实期望值 + 绝对禁止未来函数**

### 7.2 真实交易成本（修复 B2）

**A 股真实往返成本**：

| 项目 | 买入侧 | 卖出侧 | 说明 |
|---|---|---|---|
| 佣金 | 0.025%~0.3% | 0.025%~0.3% | 券商收费，最低 5 元 |
| 印花税 | 0 | 0.1% | 仅卖出收 |
| 过户费 | 0.001% | 0.001% | 仅上海 |
| 经手费 | 0.00345% | 0.00345% | 交易所收 |
| 证管费 | 0.002% | 0.002% | 证监会收 |
| 滑点 | 0.1%~0.3% | 0.1%~0.3% | 买卖价差 + 冲击成本 |
| **单边合计** | **0.13%~0.6%** | **0.23%~0.7%** | |
| **往返合计** | — | — | **0.36%~1.3%** |

**用户公式中的 `0.005`（0.5%）是合理近似**。

**修复方案**：废弃 `backtest_engine.py` 的 4 个硬编码方法，统一走 `BaseStrategy.backtest() + MarketRules`：

```python
# backend/strategies/base.py 已有精确成本（无需改）
# market_rules.py:182-254 已实现 calc_buy_cost / calc_sell_cost

# 废弃 backtest_engine.py 的 run_volume_backtest / run_capital_flow_backtest
# 改造为 BaseStrategy 子类：

class VolumeBreakoutStrategy(BaseStrategy):  # 已存在，增强
    def backtest(self, df, initial_capital=1e5, ...):
        # 继承 BaseStrategy.backtest，自动走 MarketRules 精确成本
        return super().backtest(df, initial_capital, ...)
```

### 7.3 期望值计算（新增）

**公式**：`E = 胜率 × 平均盈利 − (1−胜率) × 平均亏损 − 成本`

```python
# backend/core/evaluation.py 扩展
@dataclass
class ExpectancyResult:
    win_rate: float           # 胜率 0~1
    avg_win: float            # 平均盈利（%）
    avg_loss: float           # 平均亏损（%，正数）
    cost: float               # 往返成本（%，默认 0.5%）
    expected_value: float     # 期望值 E（%）
    sample_size: int
    profit_loss_ratio: float  # 盈亏比 = avg_win / avg_loss
    passes_threshold: bool    # E > 0.5%

def calculate_expectancy(trades: list[dict], cost_pct: float = 0.5) -> ExpectancyResult:
    """
    计算期望值
    :param trades: [{pnl_pct: ...}, ...] 每笔交易的盈亏百分比
    :param cost_pct: 往返成本百分比（默认 0.5%）
    """
    if not trades:
        return ExpectancyResult(...)
    
    wins = [t for t in trades if t["pnl_pct"] > 0]
    losses = [t for t in trades if t["pnl_pct"] <= 0]
    
    win_rate = len(wins) / len(trades)
    avg_win = sum(t["pnl_pct"] for t in wins) / len(wins) if wins else 0
    avg_loss = abs(sum(t["pnl_pct"] for t in losses) / len(losses)) if losses else 0
    
    expected_value = win_rate * avg_win - (1 - win_rate) * avg_loss - cost_pct
    profit_loss_ratio = avg_win / avg_loss if avg_loss > 0 else float('inf')
    
    return ExpectancyResult(
        win_rate=win_rate,
        avg_win=avg_win,
        avg_loss=avg_loss,
        cost=cost_pct,
        expected_value=expected_value,
        sample_size=len(trades),
        profit_loss_ratio=profit_loss_ratio,
        passes_threshold=expected_value > 0.5,
    )
```

**集成到 `evaluate_events`**：每个 `sub_type` + `hold_period` 组合都计算期望值，前端展示 E 是否 > 0.5%。

### 7.4 基准对比（新增）

```python
# backend/strategies/base.py 扩展 backtest()
def backtest(self, df, initial_capital=1e5, benchmark_code: str = "SH.000300", ...):
    """
    :param benchmark_code: 基准指数代码（默认沪深 300）
    """
    # 1. 策略净值曲线
    strategy_equity = self._run_backtest(df, initial_capital, ...)
    
    # 2. 基准净值曲线
    benchmark_df = self._get_benchmark_data(benchmark_code, df["time_key"].min(), df["time_key"].max())
    benchmark_equity = benchmark_df["close"] / benchmark_df["close"].iloc[0] * initial_capital
    
    # 3. 计算 alpha / beta
    strategy_returns = strategy_equity.pct_change().dropna()
    benchmark_returns = benchmark_equity.pct_change().dropna()
    
    beta = strategy_returns.cov(benchmark_returns) / benchmark_returns.var()
    alpha = strategy_returns.mean() - beta * benchmark_returns.mean()
    
    # 4. 相对收益
    relative_return = (strategy_equity.iloc[-1] / initial_capital - 1) - \
                      (benchmark_equity.iloc[-1] / initial_capital - 1)
    
    return {
        ...,
        "benchmark": {
            "code": benchmark_code,
            "equity_curve": benchmark_equity.tolist(),
            "total_return": float(benchmark_equity.iloc[-1] / initial_capital - 1),
        },
        "alpha": float(alpha * 252),  # 年化
        "beta": float(beta),
        "relative_return": float(relative_return),
    }
```

**前端**：`EquityCurve.tsx` 已有 `benchmark` 字段渲染逻辑（L42-50），后端补齐后即可展示策略 vs 基准对比图。

### 7.5 未来函数防护（5 大陷阱）

| # | 陷阱 | 防护措施 | 现状 |
|---|---|---|---|
| 1 | **财报用报告期而非披露日** | 所有财报数据带 `disclosure_date`，回测时只能用 `disclosure_date <= 当前回测日` 的数据 | ❌ 需新建 |
| 2 | **涨跌停板默认能成交** | 回测引擎检查 `change_rate >= limit_pct`，涨停日买单不成交，跌停日卖单不成交 | ✅ `MarketRules.can_buy/can_sell` 已实现 |
| 3 | **停牌期间可交易** | 信号日 K 线不存在（停牌无数据）→ 跳过信号 | ⚠️ 需在事件过滤阶段前置 |
| 4 | **复权方向反了 / 包含未来分红** | 统一用前复权（`qfq`），`get_history_kline` 默认 `autype="qfq"` | ✅ `futu_client.py:94` 已实现 |
| 5 | **全样本 z-score 用了未来均值** | 标准化只能用滚动窗口（`rolling(60).apply(zscore)`），禁止全样本 `df.std()` | ❌ 需审计因子库 |

**诊断症状**（回测有未来函数的典型表现）：
- 年化收益 > 100%
- 夏普比率 > 3
- 净值曲线近乎直线
- 回测与实盘严重不符

**新建 `backend/core/future_function_guard.py`**：
```python
class FutureFunctionGuard:
    """未来函数检测器"""
    
    def audit_factor(self, factor_func) -> list[str]:
        """审计因子函数是否有未来函数"""
        # 用随机数据测试，检查 i 位置的输出是否依赖 i 之后的数据
        warnings = []
        test_df = self._generate_test_data(100)
        result1 = factor_func(test_df)
        # 修改第 50 行之后的 data，看 i<50 的结果是否变化
        test_df_modified = test_df.copy()
        test_df_modified.iloc[50:] = ...  # 改变未来
        result2 = factor_func(test_df_modified)
        if not result1.iloc[:50].equals(result2.iloc[:50]):
            warnings.append("因子使用了未来数据")
        return warnings
```

### 7.6 回测引擎统一入口

**统一原则**：`BaseStrategy.backtest()` 成为**唯一回测入口**。

```python
# 废弃 backend/core/backtest_engine.py 的 4 个方法
# （run_ma_backtest / run_multi_config_backtest / run_volume_backtest / run_capital_flow_backtest）
# 改为调用 BaseStrategy 子类的 backtest()

# backend/web/api/backtest.py（新建第 17 个 Router）
@router.post("/run")
async def run_backtest(req: BacktestRequest = Body(...)):
    """统一回测入口"""
    strategy = StrategyRegistry().create(req.strategy_name, req.params)
    df = cache.get_cached_kline(req.code, req.kline_type)
    
    result = strategy.backtest(
        df, 
        initial_capital=req.initial_capital,
        benchmark_code=req.benchmark_code or "SH.000300",
        apply_market_rules=True,
        enable_risk_management=req.enable_risk,
    )
    
    # 计算期望值
    expectancy = calculate_expectancy(result["trades"], cost_pct=0.5)
    result["expectancy"] = asdict(expectancy)
    
    return api_success(result)
```

### 7.7 Walk-forward 验证（防过拟合）

```python
# backend/core/walk_forward.py
class WalkForwardValidator:
    """滚动回测验证"""
    
    def validate(self, strategy, df: pd.DataFrame, 
                 train_size: int = 252,  # 1 年训练
                 test_size: int = 63,    # 3 个月测试
                 step: int = 63) -> dict:
        """
        滚动窗口：train 优化参数 → test 验证 → 滑动
        :return: {windows: [{train_period, test_period, train_metric, test_metric, decay_pct}]}
        """
        results = []
        for start in range(0, len(df) - train_size - test_size, step):
            train_df = df.iloc[start : start + train_size]
            test_df = df.iloc[start + train_size : start + train_size + test_size]
            
            # 训练阶段：网格搜索最优参数
            best_params = self._optimize(strategy, train_df)
            train_metric = self._evaluate(strategy, train_df, best_params)
            
            # 测试阶段：用训练参数跑测试集
            test_metric = self._evaluate(strategy, test_df, best_params)
            
            decay_pct = (train_metric - test_metric) / train_metric * 100
            
            results.append({
                "train_period": f"{train_df.iloc[0]['time_key']} ~ {train_df.iloc[-1]['time_key']}",
                "test_period": f"{test_df.iloc[0]['time_key']} ~ {test_df.iloc[-1]['time_key']}",
                "best_params": best_params,
                "train_sharpe": train_metric,
                "test_sharpe": test_metric,
                "decay_pct": decay_pct,  # 衰减比例，> 50% 说明过拟合
            })
        
        return {"windows": results, "avg_decay": sum(r["decay_pct"] for r in results) / len(results)}
```

---

## 8. 工程化架构：离线 + 实盘

### 8.1 职责划分

| 维度 | 离线计算（盘后） | 实盘计算（盘中） |
|---|---|---|
| **触发时机** | 每日 16:00 收盘后 | 盘中 9:30-15:00 实时 |
| **计算范围** | 全市场 5000 只股票 | 自选 100-500 只 |
| **周期** | 日线/周线/60分/30分 | 1分/15分/30分 |
| **因子数** | 全部 56 个 | 关键 15-20 个（趋势+背离+量能） |
| **任务类型** | 全量重算 + 历史回填 | 增量计算（最新 K 线） |
| **延迟要求** | 分钟级（可跑数小时） | 15 秒级 |
| **输出** | factor_value 表 + 候选信号池 | realtime_factor 表 + 实时信号 |
| **调度** | DAG 依赖 + 并行 | 事件触发（新 K 线到达） |

### 8.2 离线计算流水线

```
每日 16:00 触发
    ↓
1. 拉取全市场 5000 只股票清单（富途 get_stock_basicinfo）
    ↓
2. 并行拉 K 线（日/周/60分/30分，ThreadPoolExecutor 20 线程）
    ↓
3. 因子批量计算（FactorScheduler.compute_batch，DAG 拓扑）
   - 每只股票 56 因子 × 4 周期 = 224 因子值
   - 写入 factor_value 表
    ↓
4. 信号组合扫描（SignalCombinationEngine.scan）
   - 4 模板 × 5000 只 × 4 周期 = 8 万次扫描
   - 产出候选信号池
    ↓
5. 事件过滤（EventFilterEngine.batch_filter）
   - 5 类过滤器串联
   - 产出合格信号池（约 10% 通过）
    ↓
6. 回测验证（每日跑昨日信号的未来 5/10/20 日收益）
   - 累积样本，计算 E
   - 更新信号模板的 E 评估报告
    ↓
7. WS 推送：今日扫描完成，合格信号数 N
```

**DAG 调度器**（复用 `backend/core/scheduler.py` 的 TaskScheduler）：
```python
# 每日 16:30 触发
scheduler.add_daily_task("offline_pipeline", hour=16, minute=30, 
                         func=run_offline_pipeline)
```

### 8.3 实盘计算流水线

```
盘中 9:30-15:00，每 15 秒触发
    ↓
1. 拉取自选股（100-500 只）最新 K 线（富途 get_cur_kline）
    ↓
2. 增量因子计算（只算最新 2 根 K 线的因子，复用历史因子值）
   - 写入 realtime_factor 表
    ↓
3. 信号组合扫描（仅 E > 0.5% 的模板）
   - 产出实时候选信号
    ↓
4. 事件过滤（实时检查）
   - 财报季/停牌/ST/涨跌停 实时查 event_calendar 表
   - 龙虎榜/舆情 盘后数据（盘中不实时拉）
    ↓
5. 合格信号 → WebSocket 推送
   - broadcast_signal_alert(code, rule_name, direction, factor_values)
    ↓
6. 前端 SignalAlertPanel + K 线面板信号箭头
```

**增量因子计算**（性能关键）：
```python
class IncrementalFactorCalculator:
    def compute_incremental(self, code: str, kline_type: str, 
                            new_bar: pd.Series) -> dict:
        """
        增量计算最新 K 线的因子值
        :param new_bar: 最新 K 线（1 根）
        :return: {factor_id: value}
        """
        # 1. 从 realtime_factor 表读最近 60 根 K 线的因子值
        history = self.db.get_realtime_factor(code, kline_type, lookback=60)
        
        # 2. 用新 bar 更新滚动窗口
        # - MA/EMA：用上一根 + 新值递推
        # - MACD：用 EMA12/EMA26 递推
        # - RSI：用 Wilder 平滑递推
        # - KDJ：用前一根 RSV 递推
        # - 背离：检查新 bar 是否触发背离
        ...
```

### 8.4 存储选型

| 数据 | 存储 | 说明 |
|---|---|---|
| K 线（日/周） | SQLite `kline_cache` | 现有 |
| K 线（分钟） | SQLite `kline_cache` + diskcache | 现有，分钟线访问频繁 |
| 因子值（历史） | SQLite `factor_value` | 现有 V2 |
| 因子值（实时） | SQLite `realtime_factor` | 现有 V2，带 TTL |
| 事件数据（财报/停牌/龙虎榜） | SQLite `event_calendar` | **新建** |
| 信号（候选/合格） | SQLite `signal_log` | **新建** |
| 信号模板/规则 | SQLite `signal_rule` | **新建** |
| 回测结果 | SQLite `backtest_results` | 现有 |
| OLAP 分析（跨股聚合） | DuckDB ATTACH SQLite | 现有 |

**关键设计**：所有数据走 SQLite（嵌入式、零部署），DuckDB 做跨股聚合分析。个人量化系统不需要 ClickHouse/DolphinDB。

---

## 9. K 线面板承接设计

### 9.1 因子叠加到 K 线

#### 9.1.1 Overlay 指标（主图叠加）

| 因子类型 | 叠加方式 | 示例 |
|---|---|---|
| 均线类（MA/EMA/BOLL） | LineSeries + 主 pane | MA5/10/20/60, BOLL_UP/MID/LOW |
| 价格线类 | createPriceLine | 涨停价/支撑位/压力位 |
| 简化中枢 | Series Primitive（矩形框） | DBSCAN 聚类的箱体 [box_low, box_high] |

**简化中枢矩形 Primitive**（替代 V1.0 的缠论中枢）：
```typescript
// primitives/BoxPrimitive.ts（简化版，非缠论）
class BoxPrimitive implements ISeriesPrimitive {
  constructor(private series, private boxes: Box[], private theme) {}
  // boxes: [{begin_time, end_time, box_low, box_high, strength}]
  // 画法：半透明矩形 + 边框，强度越高颜色越深
}
```

#### 9.1.2 副图因子（独立 pane）

| 因子类型 | 副图位置 | 展示 |
|---|---|---|
| MACD（DIF/DEA/HIST） | pane 1 | 双线 + 柱状 |
| RSI | pane 2 | 单线 + 30/70 参考线 |
| KDJ（K/D/J） | pane 3 | 三线 |
| 成交量类 | pane 1（与 MACD 同 pane 或独立） | 柱状 |
| 资金流类 | 独立 pane | 柱状（红绿） |
| 背离因子标记 | 主图 marker | ▲ 顶背离 / ▼ 底背离 |

**背离因子标记**（重点，用户强调最有价值）：
```typescript
// 背离 marker 与普通事件 marker 区分（更显眼）
const divergenceMarkers = [
  { time, position: 'aboveBar', color: '#ff6b6b', shape: 'arrowDown', 
    text: 'MACD顶背离' },  // 顶背离：红色向下箭头
  { time, position: 'belowBar', color: '#4ecdc4', shape: 'arrowUp',
    text: 'RSI底背离' },   // 底背离：绿色向上箭头
];
```

### 9.2 信号箭头叠加

#### 9.2.1 信号 marker 设计

```
          ▲ 趋势确认 ✅  ← 合格信号（绿色▲ + 模板名 + ✅）
    ╔════════════════╗
    ║   K K K K K    ║
    ╚════════════════╝
          ▲ 有效突破 ⚠️  ← 被过滤信号（灰色▲ + ⚠️ + 过滤原因 tooltip）
```

- **合格信号**：实色箭头（绿买红卖）+ 模板名 + ✅
- **被过滤信号**：灰色箭头 + ⚠️ + tooltip 显示过滤原因
- **冷却期内信号**：半透明箭头（已触发，不重复）

#### 9.2.2 信号点击下钻

```typescript
chart.subscribeClick((param) => {
  const hit = signalMarkerManager.hitTest(param.point.x, param.point.y);
  if (hit) {
    showSignalDetailDialog(hit.signal);
  }
});
```

**信号详情浮窗**：
```
┌──────────────────────────────────────────┐
│  📈 趋势确认信号 · 买入 ✅                │
│  ──────────────────────────────────────  │
│  股票: SH.600519 贵州茅台                 │
│  时间: 2026-06-15                        │
│  价格: 1685.00                           │
│  ──────────────────────────────────────  │
│  触发条件（3 因子 AND）:                  │
│    ✅ MA20 向上（1680 → 1685）            │
│    ✅ MACD 金叉（DIF 12.5 上穿 DEA 11.8） │
│    ✅ 放量（VOL_RATIO_20 = 1.8）          │
│  ──────────────────────────────────────  │
│  事件过滤:                                │
│    ✅ 财报季: 通过（距中报披露 45 天）     │
│    ✅ 重大事件: 通过                       │
│    ✅ 龙虎榜: 通过                         │
│    ✅ 涨跌停: 通过                         │
│    ✅ 舆情: 通过                           │
│  ──────────────────────────────────────  │
│  回测验证（历史 120 次）:                  │
│    胜率: 58%  盈亏比: 1.8  期望值E: 1.2%  │
│    ✅ E > 0.5% 门槛                       │
│  ──────────────────────────────────────  │
│  [查看完整回测]  [定位K线]  [关闭]         │
└──────────────────────────────────────────┘
```

**被过滤信号的浮窗**（显示过滤原因）：
```
┌──────────────────────────────────────────┐
│  ⚠️ 有效突破信号 · 买入（已过滤）         │
│  ──────────────────────────────────────  │
│  股票: SH.600519 贵州茅台                 │
│  时间: 2026-06-15                        │
│  ──────────────────────────────────────  │
│  触发条件: ✅ 全部满足                     │
│  ──────────────────────────────────────  │
│  事件过滤（被否决）:                       │
│    ✅ 财报季: 通过                         │
│    ❌ 重大事件: 30 天内有重组公告           │
│    ✅ 龙虎榜: 通过                         │
│    ✅ 涨跌停: 通过                         │
│    ✅ 舆情: 通过                           │
│  ──────────────────────────────────────  │
│  ❌ 信号被过滤，不进入实盘                  │
│  [关闭]                                   │
└──────────────────────────────────────────┘
```

### 9.3 事件过滤状态展示

#### 9.3.1 信号面板（右侧栏）

```
┌─────────────────────────────────────────┐
│  信号中心                                │
│  ─────────────────────────────────────  │
│  今日信号（6 月 17 日）                   │
│                                          │
│  ✅ 趋势确认 · SH.600519 · 买入 (3/6 满足)│
│     E = 1.2%  胜率 58%  盈亏比 1.8       │
│                                          │
│  ⚠️ 有效突破 · SZ.000001 · 买入（已过滤）│
│     过滤原因: 30 天内有重组公告           │
│                                          │
│  ✅ 多周期共振 · SH.601318 · 买入         │
│     E = 0.8%  胜率 62%  盈亏比 1.5       │
│                                          │
│  ⚠️ 逃顶 · SH.600036 · 卖出（已过滤）    │
│     过滤原因: 财报季前后 3 天             │
│                                          │
│  ─────────────────────────────────────  │
│  过滤统计（本周）:                        │
│    财报季: 12 次  重大事件: 8 次          │
│    龙虎榜: 5 次   涨跌停: 23 次           │
│    舆情: 3 次     合计过滤: 51 次         │
│    合格率: 32/83 = 38.6%                 │
└─────────────────────────────────────────┘
```

#### 9.3.2 K 线上过滤状态标记

- 合格信号：实色箭头 ✅
- 被过滤信号：灰色虚线箭头 ⚠️（hover 显示原因）
- 用户可切换"显示被过滤信号"开关

### 9.4 多周期联动

#### 9.4.1 HTF Overlay（大周期叠加到小周期主图）

```
日 K 主图 + 周K 灰色虚线叠加（HTF Overlay）

    ╱╲    ╱╲   ← 周K（灰色虚线，只显 OHLC 框）
   ╱  ╲  ╱  ╲
  ╱    ╲╱    ╲
  ──────────────  ← 日K（实色蜡烛）
   ▲▲  ▼   ▲▲
```

**实现**：日 K 主 series + 周K 用 CandlestickSeries 虚线渲染（透明度 0.3）。

#### 9.4.2 多周期因子副图

**模板 3（多周期共振）的因子值展示**：
```
主图: 日 K + 日 MA20
副图1: 60 分 RSI + 底背离标记
副图2: 15 分 MACD + 金叉标记
```

用户切换"多周期共振视图"时，自动展示这 3 个 pane。

### 9.5 回测模式切换

K 线面板顶部增加"回测模式"开关：
- **实盘模式**（默认）：显示当日信号 + 实时因子
- **回测模式**：选择历史时间段 + 信号模板，展示该时段所有信号 + 净值曲线 + 持仓色块

**回测模式 UI**：
```
┌──────────────────────────────────────────────────────────┐
│  [实盘模式] [回测模式]  时间: 2025-01-01 ~ 2025-12-31   │
│  模板: [趋势确认 ▼]  初始资金: 10万  基准: 沪深300      │
├──────────────────────────────────────────────────────────┤
│  主图: K 线 + 信号箭头（▲买 ▼卖）+ 持仓色块              │
│  副图: 策略净值 vs 基准净值（独立 pane）                  │
├──────────────────────────────────────────────────────────┤
│  回测结果:                                                │
│    总收益: +25.3% (基准 +12.1%)  超额: +13.2%            │
│    胜率: 58%  盈亏比: 1.8  期望值E: 1.2% ✅              │
│    最大回撤: 8.5%  夏普: 1.8  卡玛比: 2.1                │
│    交易次数: 23 (12 胜 11 负)                            │
└──────────────────────────────────────────────────────────┘
```

### 9.6 K 线面板 P0 Bug 修复（沿用 V1.0）

| Bug | 修复方案 | 详见 V1.0 |
|---|---|---|
| B6 setMarkers 废弃 | 迁移到 createSeriesMarkers + MarkerManager | V1.0 §3.3 |
| B7 key 强刷 chart | 移除 key，改用 IndicatorPaneManager 增量更新 | V1.0 §3.2 |
| B8 currentKlineType 不同步 | setCurrentPeriod 内同步 setCurrentKlineType | V1.0 §7.3 |
| B9 onLocateKLine 仅 console.log | 实现 setVisibleLogicalRange 滚动 + 高亮 | V1.0 §6.2.4 |
| B10 markers 不可点击 | chart.subscribeClick + hitTest | V1.0 §5.4.2 |

---

## 10. 数据库 Schema 设计

### 10.1 新建表

#### 10.1.1 event_calendar（事件日历）

```sql
CREATE TABLE IF NOT EXISTS event_calendar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,                    -- 股票代码
    event_type TEXT NOT NULL,              -- earnings/suspend/reorg/restricted_release/st/lhb/news
    event_date TEXT NOT NULL,              -- 事件日期
    disclosure_date TEXT,                  -- 披露日期（财报用）
    end_date TEXT,                         -- 结束日期（停牌用）
    title TEXT,                            -- 事件标题
    detail TEXT,                           -- 详情 JSON
    source TEXT,                           -- futu/akshare/manual
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(code, event_type, event_date)
);
CREATE INDEX idx_event_calendar_code_type ON event_calendar(code, event_type);
CREATE INDEX idx_event_calendar_date ON event_calendar(event_date);
```

#### 10.1.2 signal_rule（信号规则）

```sql
CREATE TABLE IF NOT EXISTS signal_rule (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    template TEXT,                         -- trend_confirm/breakout_effective/multi_period_resonance/escape_top/custom
    conditions TEXT NOT NULL,              -- JSON: [{factor_id, operator, value, params}]
    direction TEXT NOT NULL,               -- buy/sell
    cooldown_days INTEGER DEFAULT 3,
    enabled INTEGER DEFAULT 1,
    is_builtin INTEGER DEFAULT 0,          -- 1=内置模板，0=用户自定义
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### 10.1.3 signal_log（信号日志）

```sql
CREATE TABLE IF NOT EXISTS signal_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    rule_name TEXT NOT NULL,
    code TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    time_key TEXT NOT NULL,
    trigger_price REAL NOT NULL,
    direction TEXT NOT NULL,               -- buy/sell
    factor_values TEXT,                    -- JSON: {factor_id: value}
    filtered INTEGER DEFAULT 0,            -- 0=合格, 1=被过滤
    filter_reasons TEXT,                   -- JSON: ["财报季过滤", ...]
    expectancy REAL,                       -- 历史期望值（触发时计算）
    win_rate REAL,
    profit_loss_ratio REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (rule_id) REFERENCES signal_rule(id)
);
CREATE INDEX idx_signal_log_code_time ON signal_log(code, time_key);
CREATE INDEX idx_signal_log_rule ON signal_log(rule_id);
CREATE INDEX idx_signal_log_filtered ON signal_log(filtered);
```

#### 10.1.4 backtest_expectancy（期望值评估）

```sql
CREATE TABLE IF NOT EXISTS backtest_expectancy (
    rule_id TEXT NOT NULL,
    kline_type TEXT NOT NULL,
    hold_period INTEGER NOT NULL,          -- 持有期（天）
    win_rate REAL NOT NULL,
    avg_win REAL NOT NULL,
    avg_loss REAL NOT NULL,
    cost REAL DEFAULT 0.5,
    expected_value REAL NOT NULL,
    profit_loss_ratio REAL,
    sample_size INTEGER NOT NULL,
    passes_threshold INTEGER NOT NULL,     -- 1=E>0.5%, 0=否
    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (rule_id, kline_type, hold_period)
);
```

### 10.2 现有表扩展

- `factor_value` 表：新增 19 个因子（EMA/BOLL/背离/简化中枢）的记录，无需改 schema
- `realtime_factor` 表：同上
- `event_log` 表：新增 `signal_rule_id` 列（关联 signal_rule），`filtered` 列

---

## 11. API 设计汇总

### 11.1 新增 Router

#### 11.1.1 signals.py（信号组合引擎，第 16 个 Router）

```
POST /api/signals/scan              # 扫描某股票的信号
POST /api/signals/rules             # 创建规则
GET  /api/signals/rules             # 列出所有规则
GET  /api/signals/templates         # 列出 4 个内置模板
PUT  /api/signals/rules/{id}        # 更新规则
DELETE /api/signals/rules/{id}      # 删除规则
POST /api/signals/correlation       # 计算因子相关性矩阵
GET  /api/signals/history           # 查询历史信号（含过滤状态）
GET  /api/signals/stats             # 信号统计（合格率/各类过滤次数）
```

#### 11.1.2 event_filter.py（事件过滤引擎，第 17 个 Router）

```
GET  /api/event_filter/check?code=&date=          # 检查某股某日是否通过 5 类过滤
GET  /api/event_filter/earnings/{code}            # 查询财报披露日历
GET  /api/event_filter/lhb/{code}                 # 查询龙虎榜记录
GET  /api/event_filter/news/{code}                # 查询个股新闻
GET  /api/event_filter/suspend/{code}             # 查询停牌记录
GET  /api/event_filter/restricted/{code}          # 查询解禁记录
POST /api/event_filter/refresh                    # 手动刷新事件数据
GET  /api/event_filter/stats                      # 过滤统计
```

#### 11.1.3 backtest_v2.py（回测验证，第 18 个 Router）

```
POST /api/backtest/run              # 统一回测入口（含期望值 + 基准对比）
POST /api/backtest/walk_forward     # Walk-forward 验证
GET  /api/backtest/expectancy/{rule_id}  # 查询某规则的期望值评估
POST /api/backtest/future_function_audit  # 未来函数审计
```

### 11.2 修改现有 Router

- `factors.py`：重建 `analyzer.py`，修复 IC/分层/衰减/选股 4 端点（B1）
- `events.py`：事件检测前置涨跌停过滤 + ST 过滤
- `alerts.py`：废弃 5 端点（前端已不使用），或改为信号订阅管理

### 11.3 API 总数变化

| Router | 现有端点 | 新增端点 | 合计 |
|---|---|---|---|
| factors.py | 7 | 0（修复 4 个） | 7 |
| factor_v2.py | 18 | 0 | 18 |
| events.py | 12 | 0（改造） | 12 |
| alerts.py | 5 | 0（废弃或改造） | 5 |
| **signals.py（新）** | 0 | 9 | 9 |
| **event_filter.py（新）** | 0 | 8 | 8 |
| **backtest_v2.py（新）** | 0 | 4 | 4 |
| 其他 14 个 Router | 64 | 0 | 64 |
| **合计** | 106 | 21 | **127** |

---

## 12. 实施路线图

### Phase 1：基础修复 + 因子引擎扩展（2-3 周）

**目标**：稳固地基 + 因子库达 56 个

- [ ] 修复 B1：重建 `analyzer.py` + `stock_picker.py`，删除 fundamental 引用
- [ ] 修复 B3：统一 `alert_evaluator.py` 与 `factor_lib.py` 算法
- [ ] 新增 11 个经典因子（EMA×5 + MACD_HIST + KDJ_J + BOLL×4 + BOLL_WIDTH）
- [ ] 新增 6 个背离因子（`divergence.py`）
- [ ] 新增 2 个简化中枢因子（`zhongshu_simple.py`）
- [ ] 补全 8 个预警指标因子（OBV/WR/CCI/DMI/SAR/VWAP/TRIX/DMA）
- [ ] 因子库支持 `kline_type` 参数化（多周期）
- [ ] 前端 FactorPanel 修复 mock（B4）+ 分类映射（B5）

**交付物**：56 因子的统一因子库，IC/IR 评价可用，多周期切换可用。

### Phase 2：信号组合引擎（2 周）

**目标**：4 模板 + 一票否决规则引擎

- [ ] 新建 `backend/core/signal_combination.py`
- [ ] 实现 SignalRule + SignalCombinationEngine
- [ ] 实现 4 个内置模板（趋势确认/有效突破/多周期共振/逃顶）
- [ ] 实现因子相关性分析（`correlation.py`）
- [ ] 实现信号去重 + 冷却期
- [ ] 新建 `signals.py` Router（9 端点）
- [ ] 前端信号模板编辑器（含相关性热力图）

**交付物**：可扫描 4 模板信号，支持自定义规则。

### Phase 3：事件过滤引擎（2-3 周）

**目标**：5 类过滤器 + akshare 数据源

- [ ] 接入 akshare（`akshare_client.py`）
- [ ] 实现 5 类过滤器（财报季/重大事件/龙虎榜/涨跌停/舆情）
- [ ] 新建 `event_calendar` 表 + 定时任务（每日 08:00 拉事件数据）
- [ ] 新建 `event_filter.py` Router（8 端点）
- [ ] 集成到信号组合引擎（扫描后自动过滤）
- [ ] 前端过滤状态展示（合格/被过滤 + 原因）

**交付物**：信号自动过 5 类过滤，合格率约 10-40%。

### Phase 4：回测验证重做（2 周）

**目标**：真实成本 + 期望值 + 防未来函数

- [ ] 废弃 `backtest_engine.py` 4 方法（B2），统一走 BaseStrategy
- [ ] 实现期望值计算（`calculate_expectancy`）
- [ ] 实现基准对比（alpha/beta/relative_return）
- [ ] 实现未来函数防护（5 大陷阱）
- [ ] 实现 Walk-forward 验证
- [ ] 新建 `backtest_v2.py` Router（4 端点）
- [ ] 前端回测模式切换 + 净值对比图

**交付物**：回测含真实成本 + 期望值 E，E > 0.5% 门槛生效。

### Phase 5：离线 + 实盘流水线（2 周）

**目标**：盘后批量 + 盘中实时

- [ ] 离线流水线（每日 16:30 触发，全市场 5000 只 × 4 周期）
- [ ] 实盘流水线（15 秒级扫描，自选 100-500 只 × 3 周期）
- [ ] 增量因子计算（`IncrementalFactorCalculator`）
- [ ] WebSocket 推送合格信号
- [ ] 前端 SignalAlertPanel 实时展示

**交付物**：盘后批量 + 盘中实时双流水线运行。

### Phase 6：K 线面板承接（2-3 周）

**目标**：因子 + 信号 + 事件 + 回测 全部叠加到 K 线

- [ ] 修复 B6/B7/B8/B9/B10（沿用 V1.0 方案）
- [ ] 因子叠加（Overlay + 副图 + 简化中枢矩形）
- [ ] 信号箭头 + 点击下钻（合格/被过滤区分）
- [ ] 事件过滤状态展示
- [ ] 多周期联动（HTF Overlay + 多周期副图）
- [ ] 回测模式切换（净值曲线 + 持仓色块）
- [ ] KLineChart.tsx 拆分（8 Manager，沿用 V1.0 §3.2）

**交付物**：K 线面板承接四大模块全部输出。

### 总工期：12-15 周（可并行压缩到 10 周）

---

## 13. 风险与注意事项

### 13.1 因子引擎风险

| 风险 | 应对 |
|---|---|
| **TA-Lib 安装失败** | 纯 Python 回退已实现，算法数学等价 |
| **背离因子参数敏感** | `order=5, lookback=30` 为默认，提供参数调优 UI + 历史回测验证 |
| **DBSCAN 聚类性能** | 单股 60 根 K 线聚类 < 10ms，5000 只全市场 < 1 分钟 |
| **因子相关性动态变化** | 定期（每月）重算相关性矩阵，UI 提示用户当前组合的 \|ρ\| |
| **多周期数据对齐** | 跨周期条件用时间戳对齐，避免未来函数（只用已收盘的更大周期 K 线） |

### 13.2 信号组合风险

| 风险 | 应对 |
|---|---|
| **过拟合** | Walk-forward 验证 + 限制因子数 ≤ 5 + 弱相关筛选 |
| **跨周期条件的未来函数** | 日线信号触发时，只能用"已收盘的"60 分/15 分因子值（不能用当日未收盘的 60 分 K 线） |
| **冷却期过长漏信号** | 冷却期可配置（默认 3 天），用户可按模板调整 |
| **规则引擎性能** | 单股 4 模板 × 250 日 K 线 < 100ms，5000 只全市场 < 10 分钟 |

### 13.3 事件过滤风险

| 风险 | 应对 |
|---|---|
| **akshare 接口不稳定** | 定时任务每日 08:00 拉取，失败重试 3 次 + 降级（用缓存数据） |
| **财报日历延迟** | akshare 财报日历可能有 1-2 天延迟，用户可手动刷新 |
| **龙虎榜数据 T+1** | 龙虎榜盘后才公布，盘中无法实时过滤（只能用昨日数据） |
| **舆情 LLM 成本** | 关键词快速过滤 + 仅对候选新闻调 LLM（成本可控） |
| **ST 标记时效** | 股票名称变更可能延迟，每日同步 `get_stock_basicinfo` |

### 13.4 回测验证风险

| 风险 | 应对 |
|---|---|
| **未来函数隐蔽** | 5 大陷阱全部防护 + `FutureFunctionGuard` 审计 + 诊断症状检查 |
| **涨跌停成交假设** | `MarketRules.can_buy/can_sell` 严格检查，涨停日买单不成交 |
| **停牌期间交易** | 事件过滤阶段前置停牌检查 |
| **复权价格未来分红** | 统一前复权 `qfq`，`get_history_kline` 默认参数 |
| **滑点估计不准** | 提供 0.1%/0.2%/0.3% 三档可配置，默认 0.2% |
| **基准对比缺失** | 新增 benchmark_code 参数，默认沪深 300 |

### 13.5 工程化风险

| 风险 | 应对 |
|---|---|
| **全市场 5000 只 × 4 周期离线计算耗时** | ThreadPoolExecutor 20 线程并行，预计 30-60 分钟完成 |
| **实时因子计算延迟** | 增量计算（只算最新 2 根 K 线）+ diskcache 缓存历史 |
| **SQLite 写入瓶颈** | 批量写（`executemany`）+ WAL 模式 + 事务批提交 |
| **WebSocket 推送频率** | 合格信号才推送，预计每日 < 50 条，无压力 |
| **akshare 限频** | 请求间隔 0.5s + 重试机制 |

### 13.6 数据源风险

| 风险 | 应对 |
|---|---|
| **富途 OpenD 断连** | `futu_retry` 装饰器（tenacity 指数退避） |
| **akshare 接口变更** | 抽象 `AkShareClient` 封装层，接口变更只改一处 |
| **数据源缺失事件** | 多源冗余（富途 + akshare + 手动维护） |

---

## 14. 附录

### 14.1 调研来源

**因子引擎**：
- Microsoft Qlib Alpha158: https://qlib.readthedocs.io/en/latest/component/data.html#dataset
- 邢不行 MACD 背离实证: https://zhuanlan.zhihu.com (12 万次回测)
- 龙哥量化背离三状态: https://zhuanlan.zhihu.com
- 聚宽 PIT 数据: https://www.joinquant.com/data/dict/technicalanalysis

**信号组合**：
- 一票否决制 + 弱相关因子: 信息论 + 过拟合理论
- amCharts Comparison Mode: https://www.amcharts.com/docs/v5/concepts/stock-chart/percent-scale/

**事件过滤**：
- 新闻标注专利 CN104732567A: https://patents.google.com/patent/CN104732567A/zh
- 财联社龙虎榜解析: https://www.cls.cn
- akshare 文档: https://akshare.akfamily.xyz

**回测验证**：
- Backtrader 涨跌停坑: https://www.backtrader.com/blog/posts/2016-12-27-filler/filler.php
- quant67 数据陷阱系列: https://zhuanlan.zhihu.com
- A 股交易成本: https://www.sse.com.cn (上交所收费明细)

**工程化**：
- DolphinDB 因子存储: https://dolphindb.cn
- DuckDB 量化应用: https://duckdb.org

### 14.2 因子总数清单（56 个）

| 类别 | 因子 | 数量 |
|---|---|---|
| 价格动量 | MA5/10/20/60, ROC_5/20, BIAS_5, CLOSE_POS_60 | 8 |
| 均线（新） | EMA5/12/20/26/60 | 5 |
| K线形态 | KLEN, KMID, KUP, KLOW, DOJI | 5 |
| 成交量 | VOL_MA5/20, VOL_RATIO_5/20, VOL_TREND_5_20 | 5 |
| 波动率 | ATR_14, STD_20, HL_RATIO, MAX_DD_20 | 4 |
| 技术指标 | RSI_14, MACD_DIF/DEA/HIST, KDJ_K/D/J | 7 |
| 布林带（新） | BOLL_UP/MID/LOW/WIDTH | 4 |
| 背离（新） | MACD/RSI/KDJ 顶底背离 | 6 |
| 简化中枢（新） | BOX_STRENGTH, BOX_BREAKOUT | 2 |
| 资金流 | MAIN_INFLOW_5, MAIN_INFLOW_RATIO_5 | 2 |
| 预警指标补全（新） | OBV/WR/CCI/DMI/SAR/VWAP/TRIX/DMA | 8 |
| **合计** | | **56** |

### 14.3 4 个信号模板速查

| 模板 | 方向 | 3 个条件（AND） | 适用周期 |
|---|---|---|---|
| 趋势确认 | 买入 | MA20 向上 + MACD 金叉 + 放量 | 日线 |
| 有效突破 | 买入 | 价格 60 日新高 + ATR 过滤 + 主力流入 | 日线 |
| 多周期共振 | 买入 | 日线 MA20 向上 + 60分 RSI 底背离 + 15分 MACD 金叉 | 跨周期 |
| 逃顶 | 卖出 | 价格 60 日新高 + MACD 顶背离 + 缩量 | 日线 |

### 14.4 5 类事件过滤速查

| 过滤器 | 规则 | 数据源 | 触发频率（估） |
|---|---|---|---|
| 财报季 | 披露日 ±3 天不交易 | akshare stock_report_disclosure | 每股每年 4 次 |
| 重大事件 | 停牌/重组/解禁/ST 作废 | akshare + 富途 | 低频但高影响 |
| 龙虎榜 | 一线游资一日游过滤 | akshare stock_lhb_detail_em | 每日 50-100 只 |
| 涨跌停 | 连续涨跌停技术失效 | K 线 change_rate 计算 | 每日数十次 |
| 舆情 | 重大利空过滤买入 | akshare stock_news_em + LLM | 每日 10-30 次 |

### 14.5 期望值公式速查

```
E = 胜率 × 平均盈利 − (1−胜率) × 平均亏损 − 成本

门槛：E > 0.5%

示例：
  胜率 58%，平均盈利 2.5%，平均亏损 1.4%，成本 0.5%
  E = 0.58 × 2.5 − 0.42 × 1.4 − 0.5
    = 1.45 − 0.588 − 0.5
    = 0.362%  ❌ 不达标

  胜率 58%，平均盈利 3.0%，平均亏损 1.4%，成本 0.5%
  E = 0.58 × 3.0 − 0.42 × 1.4 − 0.5
    = 1.74 − 0.588 − 0.5
    = 0.652%  ✅ 达标
```

### 14.6 未来函数 5 大陷阱速查

| # | 陷阱 | 症状 | 防护 |
|---|---|---|---|
| 1 | 财报用报告期 | 年化 > 100% | 用 disclosure_date |
| 2 | 涨跌停默认成交 | 买在涨停板 | can_buy/can_sell 检查 |
| 3 | 停牌期间可交易 | 净值近直线 | 事件过滤前置 |
| 4 | 复权方向反 | 未来分红计入 | 统一 qfq |
| 5 | 全样本 z-score | 夏普 > 3 | 滚动窗口标准化 |

### 14.7 文件清单（新增/修改）

**新增文件**：
```
backend/
├── factors/
│   ├── divergence.py              # 背离因子（6 个）
│   ├── zhongshu_simple.py         # 简化中枢因子（2 个）
│   ├── correlation.py             # 因子相关性分析
│   ├── analyzer.py                # 重建：IC/IR/分层/衰减
│   └── stock_picker.py            # 重建：多因子选股
├── core/
│   ├── signal_combination.py      # 信号组合引擎
│   ├── event_filter.py            # 事件过滤引擎
│   ├── walk_forward.py            # Walk-forward 验证
│   ├── future_function_guard.py   # 未来函数审计
│   └── increment_calculator.py    # 实盘增量因子计算
├── data_sources/
│   └── akshare_client.py          # akshare 数据源
├── web/api/
│   ├── signals.py                 # 第 16 Router：信号组合
│   ├── event_filter.py            # 第 17 Router：事件过滤
│   └── backtest_v2.py             # 第 18 Router：回测验证

frontend/src/
├── types/
│   ├── signal.ts                  # 信号类型
│   ├── eventFilter.ts             # 事件过滤类型
│   └── backtest.ts                # 回测类型（扩展）
├── features/
│   ├── signal/                    # 信号模板编辑器 + 信号中心面板
│   │   ├── SignalTemplateEditor.tsx
│   │   ├── SignalCenter.tsx
│   │   └── hooks/useSignals.ts
│   ├── event/                     # 扩展：事件过滤状态
│   │   └── components/FilterStatusPanel.tsx
│   └── kline/
│       ├── primitives/
│       │   ├── BoxPrimitive.ts    # 简化中枢矩形
│       │   └── SignalArrowPrimitive.ts  # 信号箭头
│       └── components/
│           ├── SignalDetailDialog.tsx   # 信号详情浮窗
│           └── BacktestModeToggle.tsx   # 回测模式切换
```

**修改文件**：
```
backend/
├── factors/
│   ├── factor_lib.py              # 新增 19 因子注册
│   └── __init__.py                # 删除 3 处 dead import（B1）
├── alerts/alert_evaluator.py      # 统一算法到 factor_lib（B3）
├── core/
│   ├── backtest_engine.py         # 废弃 4 方法（B2），改为委托 BaseStrategy
│   ├── evaluation.py              # 新增期望值计算
│   └── scheduler.py               # 新增离线/实盘定时任务
├── strategies/base.py             # 新增 benchmark + alpha/beta
├── core/data_cache.py             # 新增 4 张表（event_calendar/signal_rule/signal_log/backtest_expectancy）
└── web/main.py                    # 注册 3 个新 Router + 注入依赖

frontend/src/
├── features/kline/
│   ├── KLineChart.tsx             # 1058 行 → ~200 行（拆分，沿用 V1.0）
│   ├── KLineView.tsx              # 移除 key 强刷（B7）+ 接入新 Manager
│   └── core/                      # 8 个 Manager（沿用 V1.0）
├── features/factor/
│   ├── FactorPanel.tsx            # 移除 mock（B4）
│   └── FactorList.tsx             # 修复分类映射（B5）
└── stores/
    ├── useStockStore.ts           # 修复 currentKlineType 同步（B8）
    └── useSignalStore.ts          # 新增：信号状态管理
```

**删除文件**：
```
backend/core/backtest_engine.py    # 废弃后删除（4 方法已迁移到 BaseStrategy 子类）
backend/factors/technical.py       # 旧版因子类，与 factor_lib 重复（评估后删除）
```

---

> **文档结束**
>
> 本文档 V1.1 基于"个人量化系统 = 因子引擎 + 事件过滤 + 回测验证 + 纪律执行"核心思想，移除 V1.0 的缠论中枢，专注因子系统 + 事件/新闻。
>
> **核心定位**：一个机械化的排雷机器——技术面找机会，事件面排除 90% 的坑，只做剩下 10% 最确定的机会。不追求高胜率，追求稳定的正期望值（E > 0.5%）。
>
> **4 大模块**：
> 1. 因子引擎（56 因子，含背离 + 简化中枢 + 多周期）
> 2. 信号组合引擎（4 模板 + 一票否决 + 弱相关筛选）
> 3. 事件过滤引擎（5 类过滤 + akshare 数据源）
> 4. 回测验证（真实成本 + 期望值 + 防未来函数 + Walk-forward）
>
> **实施建议**：按 Phase 1-6 分阶段推进，Phase 1（因子引擎扩展）是核心基础，Phase 2-3（信号组合 + 事件过滤）是排雷机器的主体，Phase 4（回测验证）是保命模块，Phase 5-6 是工程化落地与 K 线承接。
>
> **下一步**：用户确认文档后，可按 Phase 顺序开始实施。建议每个 Phase 完成后做端到端验证（Agent Browser 自测 + 用户验收）。
