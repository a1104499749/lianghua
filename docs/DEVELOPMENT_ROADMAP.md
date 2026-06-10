# 量化系统开发路线图

> 本文档记录从当前状态（约27%完成度）到目标系统的完整开发计划。
> 最后更新: 2026-06-09 (Phase 1 已完成)

---

## 一、当前状态总结

### 已完成模块 ✅
| 模块 | 完成度 | 核心文件 |
|------|--------|---------|
| 技术指标库 | 100% | `alerts/alert_evaluator.py` (17个指标) |
| 指标API | 100% | `web/api/indicators.py` |
| K线可视化 | 100% | `web/static/js/kline.js` + `indicator.js` |
| 三栏UI布局 | 100% | `web/static/index.html` + `style.css` |
| WebSocket进度推送 | 100% | `web/ws.py` |
| 预警引擎 | 80% | `alerts/` 模块 |
| 数据缓存 | 60% | `core/data_cache.py` (SQLite) |
| 策略框架 | 50% | `strategies/base.py` + `registry.py` |
| 均线策略 | 100% | `strategies/ma_strategy.py` |
| Futu数据采集 | 60% | `core/futu_client.py` |

### 缺失模块 ❌
| 模块 | 影响 |
|------|------|
| A股回测规则 | 回测结果不可信 |
| 风控模块 | 无法控制风险 |
| 因子框架 | 无法做多因子选股 |
| 基本面数据 | 选股维度缺失 |
| 自动报告 | 需手动分析 |

---

## 二、开发阶段规划

### 总体策略
- **5个阶段**，按优先级排序
- 每个阶段可独立验收
- 总预估工时: 15-20 天

---

## Phase 1: A股回测规则 🔴 (优先级最高)

**目标**: 让回测结果可信，符合A股实际交易规则

### 1.1 T+1 规则
- **文件**: `core/backtest_engine.py` (改造), `strategies/base.py` (增强)
- **规则**: 今日买入，次日才能卖出
- **实现**:
  - 在 `BaseStrategy.backtest()` 中加入 `t_plus_1` 检查
  - 买入当日标记为 `frozen`，下一交易日才允许卖出
  - 新增 `trade_date` 追踪，确保买卖在不同交易日

### 1.2 涨跌停规则
- **文件**: `core/market_rules.py` (新建)
- **规则**:
  - 主板/中小板: ±10%
  - 创业板(300xxx): ±20%
  - 科创板(688xxx): ±20%
  - ST股: ±5%
  - 新股上市首日: ±44%
- **实现**:
  - `is_limit_up()` / `is_limit_down()` 判断函数
  - 涨停时无法买入（模拟真实挂单不成交）
  - 跌停时无法卖出（模拟真实挂单不成交）
  - 根据股票代码自动判断板块和涨跌幅限制

### 1.3 手数规则 (已部分实现)
- **确认**: 买入必须100股整数倍 ✅ (已有)
- **新增**: 卖出可以零股（持仓尾数不足100股时）

### 1.4 复权处理
- **文件**: `core/adjustment.py` (新建)
- **功能**:
  - 前复权: 以最新价格为基准，向前调整历史价格
  - 后复权: 以上市价格为基准，向后调整
  - 从 Futu API 获取除权除息数据
  - `adjust_forward(df, adj_df)` / `adjust_backward(df, adj_df)` 函数

### 1.5 交易成本完善
- **文件**: `config.py` (已有), `core/market_rules.py`
- **确认已有**: 佣金 0.03%, 印花税 0.1%, 滑点 0.1%
- **新增**:
  - 过户费: 0.001% (上海股票)
  - 佣金最低5元
  - 根据股票代码判断是否收取过户费

### 1.6 基准对比
- **文件**: `core/benchmark.py` (新建)
- **功能**:
  - 获取沪深300/中证500基准数据
  - 计算超额收益 = 策略收益 - 基准收益
  - 计算信息比率 (Information Ratio)
  - 基准数据缓存到 SQLite

### 任务清单
```
[x] 1.1 新建 core/market_rules.py — 涨跌停判断 + T+1 + 交易成本 ✅
[x] 1.2 改造 strategies/base.py.backtest() — 加入A股规则 ✅
[x] 1.3 新建 core/adjustment.py — 复权处理 ✅
[x] 1.4 新建 core/benchmark.py — 基准对比 ✅
[~] 1.5 改造 core/backtest_engine.py — 集成A股规则 (策略基类已集成，引擎待集成)
[~] 1.6 更新 config.py — 补充过户费等配置 (已在 market_rules.py 中配置)
[x] 1.7 测试: 对比修改前后的回测结果差异 ✅ (with_rules: 2笔/-1.68%, without: 4笔/-15.66%)
```

---

## Phase 2: 基础风控模块 🔴

**目标**: 建立保命机制，控制最大亏损

### 2.1 风控模块框架
- **文件**: `risk/__init__.py`, `risk/risk_manager.py` (新建)
- **类**: `RiskManager`
- **职责**: 在交易信号发出前进行风险检查，拒绝不符合风控条件的交易

### 2.2 止损机制
- **文件**: `risk/stop_loss.py` (新建)
- **策略**:
  - 固定比例止损: 亏损达 X% 强制卖出 (默认 8%)
  - 移动止损: 从最高点回落 X% 卖出 (默认 5%)
  - ATR止损: 以 N 倍 ATR 作为止损距离
  - 时间止损: 持有超过 N 天无盈利则卖出
- **集成**: 在 `BaseStrategy.backtest()` 的每Bar循环中检查止损条件

### 2.3 止盈机制
- **文件**: `risk/take_profit.py` (新建)
- **策略**:
  - 固定比例止盈: 盈利达 X% 卖出 (默认 20%)
  - 移动止盈: 盈利超过 X% 后，从最高点回落 Y% 卖出
  - 分批止盈: 盈利 10% 卖 1/3, 20% 卖 1/3, 30% 清仓
- **优先级**: 止盈优先于止损（同时触发时先执行止盈）

### 2.4 仓位管理
- **文件**: `risk/position_sizer.py` (新建)
- **策略**:
  - 固定比例: 每次投入总资金的 X% (当前已有，50%)
  - 凯利公式: f* = (bp - q) / b，基于历史胜率和盈亏比
  - 波动率倒数: 波动大仓位小，波动小仓位大
  - 最大单股仓位: 不超过总资金的 X% (默认 30%)
  - 最大总仓位: 不超过总资金的 X% (默认 80%)

### 2.5 回撤控制
- **文件**: `risk/drawdown_control.py` (新建)
- **规则**:
  - 最大回撤熔断: 回撤达 X% 暂停交易 (默认 15%)
  - 日亏损限额: 单日亏损超过 X% 停止交易 (默认 3%)
  - 连续亏损限额: 连续 N 笔亏损后暂停 (默认 5 笔)
  - 冷静期: 触发熔断后暂停 M 天再恢复 (默认 3 天)

### 2.6 持仓集中度控制
- **文件**: `risk/concentration.py` (新建)
- **规则**:
  - 单股最大持仓占比: 不超过总资金 X% (默认 30%)
  - 单行业最大持仓占比: 不超过总资金 X% (默认 40%)
  - 总持仓数量限制: 最多同时持有 N 只 (默认 10 只)

### 2.7 风险指标计算
- **文件**: `risk/metrics.py` (新建)
- **指标**:
  - VaR (Value at Risk): 历史模拟法/参数法
  - CVaR (Conditional VaR): 超过VaR的期望损失
  - 最大回撤 + 回撤持续天数
  - 夏普比率 (Sharpe Ratio)
  - 索提诺比率 (Sortino Ratio)
  - 卡尔马比率 (Calmar Ratio)
  - Beta / Alpha (相对基准)

### 2.8 风控API + 前端
- **后端**: `web/api/risk.py` (新建) — 风控规则CRUD + 风险指标查询
- **前端**: 右栏增加"风控设置"Tab
  - 止损/止盈参数配置
  - 仓位管理策略选择
  - 回撤熔断阈值
  - 实时风险指标仪表盘

### 任务清单
```
[x] 2.1 新建 risk/ 模块框架 + risk_manager.py ✅
[x] 2.2 新建 risk/stop_loss.py — 止损策略(固定/移动/ATR/时间) ✅
[x] 2.3 新建 risk/take_profit.py — 止盈策略(固定/移动/分批) ✅
[x] 2.4 新建 risk/position_sizer.py — 仓位管理(固定/凯利/波动率) ✅
[x] 2.5 新建 risk/drawdown_control.py — 回撤熔断 ✅
[x] 2.6 新建 risk/concentration.py — 集中度控制 ✅
[x] 2.7 新建 risk/metrics.py — 风险指标计算 ✅
[x] 2.8 集成 RiskManager 到 BaseStrategy.backtest() ✅
[x] 2.9 新建 web/api/risk.py — 风控API ✅
[x] 2.10 前端: 右栏增加风控设置面板 ✅
[x] 2.11 测试: 验证止损/止盈/熔断功能 ✅
```

---

## Phase 3: 因子计算框架 🟡

**目标**: 支持多因子选股，为量化策略提供基础

### 3.1 因子框架
- **文件**: `factors/__init__.py`, `factors/base.py` (新建)
- **类**: `BaseFactor` (抽象基类)
- **接口**:
  - `calculate(df) -> pd.Series`: 计算因子值
  - `get_name() -> str`: 因子名称
  - `get_category() -> str`: 因子分类

### 3.2 技术因子
- **文件**: `factors/technical.py` (新建)
- **因子**:
  - 动量因子: N日收益率 (5/10/20/60日)
  - 反转因子: 近期涨幅过大 → 回调概率
  - 波动率因子: N日收益率标准差
  - 换手率因子: 平均换手率
  - 成交量因子: 量比、量能变化率
  - 技术指标因子: RSI、MACD、KDJ 等指标值作为因子

### 3.3 基本面因子 (依赖Phase 4数据)
- **文件**: `factors/fundamental.py` (新建)
- **因子**:
  - 估值因子: PE、PB、PS、EV/EBITDA
  - 盈利因子: ROE、ROA、净利润增长率
  - 成长因子: 营收增长率、利润增长率
  - 质量因子: 资产负债率、现金流比率
  - 股息因子: 股息率

### 3.4 因子分析工具
- **文件**: `factors/analyzer.py` (新建)
- **功能**:
  - IC分析: 因子值与未来收益的相关系数
  - IC_IR: IC的均值/标准差，衡量因子稳定性
  - 分层回测: 按因子值分N组，比较各组收益
  - 因子衰减分析: 因子IC随持有期变化
  - 因子相关性矩阵: 检测因子间共线性

### 3.5 多因子选股
- **文件**: `factors/stock_picker.py` (新建)
- **功能**:
  - 因子合成: 等权/IC加权/最优化加权
  - 多因子打分: 综合多个因子对股票排序
  - 选股池: 按打分筛选 Top N 股票
  - 定期调仓: 每月/每周重新选股

### 3.6 因子API + 前端
- **后端**: `web/api/factors.py` (新建) — 因子计算 + IC分析 + 选股
- **前端**: 中栏增加"因子分析"Tab
  - 因子列表 + 参数配置
  - IC时序图
  - 分层收益对比图
  - 选股结果展示

### 任务清单
```
[x] 3.1 新建 factors/ 模块框架 + base.py ✅
[x] 3.2 新建 factors/technical.py — 技术因子(动量/反转/波动/换手/量能) ✅
[x] 3.3 新建 factors/fundamental.py — 基本面因子(估值/盈利/成长/质量) ✅
[x] 3.4 新建 factors/analyzer.py — IC分析 + 分层回测 ✅
[x] 3.5 新建 factors/stock_picker.py — 多因子选股 ✅
[x] 3.6 新建 web/api/factors.py — 因子API ✅
[x] 3.7 前端: 因子分析面板 ✅
[x] 3.8 测试: 33个测试用例全部通过 ✅
```

---

## Phase 4: 基本面数据接入 🟡

**目标**: 补全数据维度，支持基本面分析和选股

### 4.1 财务数据采集
- **文件**: `core/fundamental.py` (新建)
- **数据源**: Futu API (`get_stock_basicinfo`, `request_history_kline` 已有) + 东方财富爬虫补充
- **数据**:
  - 资产负债表: 总资产、总负债、净资产
  - 利润表: 营收、净利润、毛利、净利率
  - 现金流量表: 经营/投资/筹资现金流
  - 估值指标: PE、PB、PS、PEG
  - 股本结构: 总股本、流通股本、股东人数

### 4.2 数据存储扩展
- **文件**: `core/data_cache.py` (扩展)
- **新增表**:
  - `financial_report`: 财务报表数据 (按季度)
  - `valuation`: 估值指标历史
  - `dividend`: 分红除权数据
  - `shareholder`: 股东结构数据
- **更新策略**: 财报发布后自动更新 (每年4/8/10月)

### 4.3 事件数据
- **文件**: `core/events.py` (新建)
- **事件类型**:
  - 分红除权: 除权日、分红金额
  - 增减持: 大股东/高管增减持公告
  - 股东大会: 重要决议
  - 业绩预告: 业绩大幅变动预告
  - 停复牌: 停牌原因和时间

### 4.4 数据质量监控
- **文件**: `core/data_quality.py` (新建)
- **检查项**:
  - 数据完整性: 必填字段是否有空值
  - 数据连续性: 是否有异常跳空
  - 数据时效性: 最新数据距今是否超过阈值
  - 数据一致性: 不同来源同一数据是否一致
  - 异常值检测: 价格/成交量是否超出合理范围

### 4.5 基本面API
- **后端**: `web/api/fundamental.py` (新建)
- **接口**:
  - `GET /api/fundamental/<code>` — 股票基本面概览
  - `GET /api/fundamental/<code>/financial` — 财务报表
  - `GET /api/fundamental/<code>/valuation` — 估值指标历史
  - `GET /api/fundamental/<code>/events` — 事件公告

### 任务清单
```
[ ] 4.1 新建 core/fundamental.py — 财务数据采集
[ ] 4.2 扩展 core/data_cache.py — 新增财务/估值/分红表
[ ] 4.3 新建 core/events.py — 事件数据采集
[ ] 4.4 新建 core/data_quality.py — 数据质量监控
[ ] 4.5 新建 web/api/fundamental.py — 基本面API
[ ] 4.6 前端: 基本面Tab内容完善
[ ] 4.7 测试: 数据采集 + 存储 + 查询
```

---

## Phase 5: 自动报告生成 🟢

**目标**: 自动生成每日/每周策略表现报告

### 5.1 报告引擎
- **文件**: `reports/__init__.py`, `reports/engine.py` (新建)
- **类**: `ReportEngine`
- **功能**: 接收回测/实盘数据，生成结构化报告

### 5.2 每日报告
- **文件**: `reports/daily_report.py` (新建)
- **内容**:
  - 市场概览: 大盘指数涨跌、成交量
  - 持仓表现: 每只股票当日涨跌、累计盈亏
  - 策略信号: 今日触发的买入/卖出信号
  - 风险指标: 当前回撤、持仓集中度
  - 预警汇总: 今日触发的预警规则

### 5.3 每周报告
- **文件**: `reports/weekly_report.py` (新建)
- **内容**:
  - 周度收益: 策略收益 vs 基准收益
  - 交易统计: 本周交易次数、胜率、盈亏比
  - 因子表现: 各因子本周IC值
  - 行业轮动: 本周行业板块强弱
  - 下周展望: 关键事件日历

### 5.4 报告输出
- **格式**: Markdown (可选HTML渲染)
- **存储**: `data/reports/` 目录
- **推送**: WebSocket 实时推送到前端
- **前端**: 中栏增加"报告"Tab，历史报告列表 + 报告内容查看

### 5.5 自动调度
- **集成**: 利用已有的 `core/scheduler.py`
- **计划**:
  - 每日报告: 每天 15:30 (收盘后) 自动生成
  - 每周报告: 每周五 16:00 自动生成
  - 月度报告: 每月最后一个交易日

### 任务清单
```
[ ] 5.1 新建 reports/ 模块框架 + engine.py
[ ] 5.2 新建 reports/daily_report.py — 每日报告
[ ] 5.3 新建 reports/weekly_report.py — 每周报告
[ ] 5.4 前端: 报告Tab + 历史报告列表
[ ] 5.5 集成调度器 — 自动生成 + 推送
[ ] 5.6 测试: 验证报告生成和推送
```

---

## 三、文件结构总览 (目标)

```
lianghua/
├── config.py                    # 配置文件 (扩展)
├── run.py                       # 入口
│
├── core/
│   ├── __init__.py
│   ├── futu_client.py           # Futu API 客户端
│   ├── data_cache.py            # SQLite 缓存 (扩展)
│   ├── backtest_engine.py       # 回测引擎 (改造)
│   ├── scheduler.py             # 任务调度
│   ├── models.py                # 数据模型
│   ├── multi_period.py          # 多周期分析
│   ├── market_rules.py          # [Phase1] A股交易规则
│   ├── adjustment.py            # [Phase1] 复权处理
│   ├── benchmark.py             # [Phase1] 基准对比
│   ├── fundamental.py           # [Phase4] 基本面数据
│   ├── events.py                # [Phase4] 事件数据
│   └── data_quality.py          # [Phase4] 数据质量
│
├── strategies/
│   ├── __init__.py
│   ├── base.py                  # 策略基类 (增强)
│   ├── registry.py              # 策略注册中心
│   ├── ma_strategy.py           # 均线策略
│   ├── macd_strategy.py         # MACD策略
│   ├── rsi_strategy.py          # RSI策略
│   └── strategy_optimizer.py    # 参数优化
│
├── risk/                        # [Phase2] 风控模块
│   ├── __init__.py
│   ├── risk_manager.py          # 风控管理器
│   ├── stop_loss.py             # 止损策略
│   ├── take_profit.py           # 止盈策略
│   ├── position_sizer.py        # 仓位管理
│   ├── drawdown_control.py      # 回撤熔断
│   ├── concentration.py         # 集中度控制
│   └── metrics.py               # 风险指标
│
├── factors/                     # [Phase3] 因子框架
│   ├── __init__.py
│   ├── base.py                  # 因子基类
│   ├── technical.py             # 技术因子
│   ├── fundamental.py           # 基本面因子
│   ├── analyzer.py              # 因子分析
│   └── stock_picker.py          # 多因子选股
│
├── reports/                     # [Phase5] 报告模块
│   ├── __init__.py
│   ├── engine.py                # 报告引擎
│   ├── daily_report.py          # 每日报告
│   └── weekly_report.py         # 每周报告
│
├── alerts/                      # 预警系统 (已有)
│   ├── __init__.py
│   ├── alert_evaluator.py       # 指标计算 + 条件评估
│   ├── alert_engine.py          # 预警引擎
│   └── alert_notifier.py        # WebSocket 通知
│
├── detectors/                   # 异常检测 (已有)
│   └── anomaly_detector.py
│
├── web/
│   ├── app.py                   # Flask 主应用 (扩展)
│   ├── ws.py                    # WebSocket
│   ├── api/
│   │   ├── indicators.py        # 指标API
│   │   ├── alerts.py            # 预警API
│   │   ├── data_ops.py          # 数据操作API
│   │   ├── risk.py              # [Phase2] 风控API
│   │   ├── factors.py           # [Phase3] 因子API
│   │   └── fundamental.py       # [Phase4] 基本面API
│   └── static/
│       ├── index.html
│       ├── css/style.css
│       └── js/
│           ├── app.js
│           ├── kline.js
│           ├── indicator.js
│           ├── backtest.js
│           ├── alert.js
│           ├── dashboard.js
│           └── stats.js
│
├── data/
│   └── quant_cache.db           # SQLite 数据库
│
├── docs/
│   ├── DEVELOPMENT_ROADMAP.md   # 本文档
│   ├── QUANT_SYSTEM_RESEARCH.md
│   └── ...
│
└── .workbuddy/
    └── memory/
        ├── MEMORY.md            # 项目长期记忆
        └── YYYY-MM-DD.md        # 每日工作日志
```

---

## 四、开发依赖关系图

```
Phase 1 (A股规则)  ──┐
                      ├──→ Phase 2 (风控) ──→ Phase 5 (报告)
Phase 3 (因子框架) ──┘         │
    ↑                           │
    │                           ↓
Phase 4 (基本面数据) ────→ Phase 3 (基本面因子)
```

- Phase 1 和 Phase 4 可以并行开发
- Phase 2 依赖 Phase 1 (风控需要在回测引擎中集成)
- Phase 3 的技术因子部分可独立开发，基本面因子依赖 Phase 4
- Phase 5 依赖 Phase 2 (需要风控指标生成报告)

---

## 五、每日开发记录

### 2026-06-09 (今日)
- ✅ 完成代码审查，修复10个Bug (3严重/4中等/3轻微)
- ✅ 扩展 `get_indicator_value()` 支持21个指标
- ✅ 新增 `/api/backtest_all` 批量回测路由
- ✅ 修复循环依赖、RSI边界、resize泄漏等问题
- ✅ 创建本文档 (DEVELOPMENT_ROADMAP.md)

---

## 六、验收标准

### Phase 1 验收
- [ ] 回测结果中，涨停股票不会被买入，跌停股票不会被卖出
- [ ] 买入当日不会触发卖出信号
- [ ] 复权后的回测结果与东方财富/同花顺一致 (误差<1%)
- [ ] 交易成本包含佣金(最低5元)+印花税+过户费
- [ ] 有基准对比 (策略收益 vs 沪深300)

### Phase 2 验收
- [ ] 止损触发后强制卖出，亏损不超过设定阈值
- [ ] 止盈触发后锁定利润
- [ ] 回撤超过15%自动暂停交易
- [ ] 单股仓位不超过30%
- [ ] 风险指标面板实时显示 VaR/夏普/最大回撤

### Phase 3 验收
- [ ] 动量/反转/波动率等技术因子可正常计算
- [ ] IC分析结果与学术文献一致 (动量因子IC通常>0.03)
- [ ] 多因子选股结果可回测验证
- [ ] 因子面板可展示IC时序和分层收益

### Phase 4 验收
- [ ] 财务数据可正常采集和存储
- [ ] PE/PB等估值指标可查询
- [ ] 分红除权数据正确
- [ ] 数据质量监控报告正常运行

### Phase 5 验收
- [ ] 每日报告在15:30自动生成
- [ ] 报告包含持仓/信号/风险/预警四大模块
- [ ] 前端可查看历史报告
- [ ] WebSocket推送新报告通知
