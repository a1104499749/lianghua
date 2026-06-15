# 项目长期记忆

## ⚠️ 项目命名规范

- **项目名**: `lianghua`（不是"梁华"）
- **全称**: lianghua 量化分析系统
- **禁止**: 在文档/代码/对话中使用"梁华"指代本项目
- **原因**: "梁华"是错误的项目名，正确名称是文件夹名/代码库名 `lianghua`

---

## 个人回测平台 (lianghua)
- 技术栈: Python Flask + flask-sock + SQLite + pandas/numpy/scipy
- 前端(旧版): 原生JS + TradingView Lightweight Charts v4 + Chart.js v4 + CSS3 Variables 深色主题
- 前端(新版): React 18 + TypeScript 5 + Vite 5 + MUI 5 + TanStack Query + Zustand (✅ 迁移完成)
- React 路由: `/react` (与旧版 `/` 并行运行)
- 入口: `run.py` → Flask Web (端口 5023)
- 数据库: `data/quant_cache.db`
- 预警引擎: `alerts/` 模块，轮询间隔 60 秒
- 蓝图架构: `web/api/indicators.py`, `web/api/alerts.py`, `web/api/data_ops.py`
- 依赖安装: 需要 `pip install apscheduler>=3.10.0`
- React版本: `web/frontend/` → 构建输出到 `web/static/react/`
- Flask路由: `/` 旧版, `/react` 新版（渐进式迁移）
- React模块: 11个功能模块 (kline/indicators/stockList/backtest/alert/stats/risk/factor/dashboard/trades/finance)
- 技术指标: 17个 (MA/EMA/BOLL/SAR/VWAP/MACD/RSI/KDJ/ATR/OBV/WR/CCI/DMI/BIAS/TRIX/DMA/ROC)
- 状态管理: Zustand(客户端) + TanStack Query(服务端)
- 股票搜索: `/api/search_stocks?q=关键词` (完全依赖富途API，不写死股票列表)
- Futu模块: `futu_api` 包，需在运行Flask的Python环境中安装 (Python 3.11)
- 搜索脚本: `scripts/search_stocks.py` - 独立Python脚本，可从命令行调用

## 技术指标体系 (2026-06-09 完成)
- **支持指标数量**: 17个
- **叠加指标**: MA, EMA, BOLL, SAR, VWAP
- **独立指标**: MACD, RSI, KDJ, ATR, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC
- **参数配置**: 在 `AppState.indicatorParams` 中统一管理
- **渲染方式**: 
  - 叠加指标: `renderOverlayIndicators()` 函数
  - 独立指标: `renderIndependentIndicators()` 函数，使用统一辅助方法
    - `renderSingleLineIndicator()`: ATR, OBV, WR, CCI, BIAS
    - `renderDualLineIndicator()`: TRIX, DMA, ROC
    - `renderDMI()`: DMI (三线)

## UI布局 (2026-06-09 重构)
- **三栏布局**: 左栏(股票列表) + 中栏(K线+详情多Tab) + 右栏(分析面板)
- **左栏宽度**: 240px，支持折叠
- **右栏宽度**: 320px，支持折叠
- **中栏**: 自适应宽度，包含多个Tab
  - K线分析、公告、基本信息、回测、预警、仪表盘、统计分析
- **右栏Tab**: 快捷操作(默认)、回测结果、策略分析、用户笔记、指标参数配置
- **快捷操作Tab**: 一键获取数据、一键回测、统计分析、策略库、数据状态显示

## 进度推送系统 (2026-06-09 完成)
- **数据获取进度**: 浮动进度条，显示当前/总数、百分比、详细信息
- **回测进度**: 内嵌进度条，显示百分比和当前操作状态
- **一键回测进度**: 支持批量回测的实时进度显示
- **WebSocket推送**: 使用 `broadcast_progress()` 函数，支持新格式数据

## 数据获取优先级 (2026-06-09 优化)
- **优先级顺序**: K_DAY → K_WEEK → K_MON → K_QUARTER → K_YEAR → K_60M → K_30M → K_15M → K_10M → K_5M → K_3M → K_1M
- **配置位置**: `config.py` 的 `KLINE_TYPE_PRIORITY` 列表
- **获取策略**: 按K线类型优先级遍历（先获取所有股票的日线，再获取周线...）
- **API返回**: `/api/kline_types` 返回 `priority_types` 字段

## 开发路线图 (2026-06-09 制定)
- **详细文档**: `docs/DEVELOPMENT_ROADMAP.md`
- **Phase 1** ✅ A股回测规则: T+1、涨跌停、复权、交易成本、基准对比 (2026-06-09 完成)
- **Phase 2** ✅ 风控模块: 止损/止盈/仓位管理/回撤熔断/集中度控制/风险指标 (2026-06-09 完成)
- **Phase 3** ✅ 因子框架: 18个技术因子+8个基本面因子(占位)/IC分析/分层回测/多因子选股 (2026-06-09 完成)
- **Phase 4** ✅ 基本面数据: 财务报表/估值指标/事件数据/数据质量 (2026-06-10 完成)
- **Phase 5** 🟢 自动报告: 每日/每周报告自动生成和推送
- **依赖关系**: Phase1→Phase2→Phase5, Phase4→Phase3(基本面因子), Phase1+Phase4可并行

## Bug修复记录 (2026-06-09)
- `/api/fetch_all` POST/GET 不匹配 → 后端改为 GET+POST
- `/api/backtest_all` 路由缺失 → 新增批量回测路由
- `indicators.py` 循环依赖 → 改为 `set_cache()` 注入模式
- `client` 变量可能未定义 → 提前初始化
- KLineManager 初始化时序 → 加入自动检查
- RSI 连续上涨返回 50 → 用 mask 修正为 100/0
- `kline.js` resize 监听器泄漏 → 实例属性存储引用
- JSON Provider 兼容性 → 正式 NumpyJSONProvider 子类

## 风控模块 (2026-06-09 Phase 2 完成)
- **模块位置**: `risk/` 目录
- **核心文件**:
  - `risk_manager.py`: RiskManager 主管理类，RiskConfig 配置类
  - `stop_loss.py`: 止损策略 (Fixed/Trailing/ATR/Time)
  - `take_profit.py`: 止盈策略 (Fixed/Trailing/Partial/Dynamic)
  - `position_sizer.py`: 仓位管理 (Fixed/Kelly/Volatility/RiskParity)
  - `drawdown_control.py`: 回撤熔断控制
  - `concentration.py`: 集中度控制
  - `metrics.py`: 风险指标计算 (VaR/CVaR/Sharpe/Sortino/Calmar等)
- **集成方式**: `strategies/base.py` 的 `backtest()` 方法中集成 RiskManager
- **API**: `web/api/risk.py` 风控配置API，支持预设方案(保守/均衡/激进/ATR自适应)
- **前端**: `web/static/js/risk.js` 风控设置面板，右栏新增"风控设置"Tab
- **测试**: `tests/test_risk.py` 全模块测试

## 因子框架 (2026-06-09 Phase 3 完成)
- **模块位置**: `factors/` 目录
- **核心文件**:
  - `base.py`: BaseFactor 抽象基类，接口: calculate/get_name/get_category
  - `technical.py`: 10个技术因子类 (Momentum/Reverse/Volatility/ATR/Turnover/Volume/RSI/MACD/KDJ/Bollinger)
  - `fundamental.py`: 8个基本面因子占位类 (PE/PB/PS/ROE/ROA/RevenueGrowth/ProfitGrowth/DividendYield)
  - `analyzer.py`: FactorAnalyzer 因子分析工具 (IC/IC_IR/分层回测/因子衰减/相关性矩阵)
  - `stock_picker.py`: MultiFactorPicker 多因子选股器 (因子合成/打分/选股/截面选股)
  - `__init__.py`: 因子注册表 FACTOR_REGISTRY (26个因子) + get_factor_by_name/list_available_factors
- **API**: `web/api/factors.py` 因子API (因子列表/计算/IC分析/分层回测/多因子选股)
- **前端**: `web/static/js/factor.js` 因子分析面板，中栏新增"因子分析"Tab
- **测试**: `tests/test_factors.py` 33个测试用例全部通过

## 数据流架构 (2026-06-09 分析)
- **三层缓存**: L1前端内存(JS变量) → L2后端SQLite(quant_cache.db) → L3富途OpenD API
- **获取模式**: Cache-Aside (先查缓存→缓存无则调外部API→写缓存→返回)
- **前端存储**: JavaScript内存变量，无localStorage/sessionStorage，页面刷新丢失
- **后端存储**: SQLite持久化，15个数据表(kline_cache/capital_flow_cache/alert_rules/factor_results/trade_records/holding_records等)
- **WebSocket推送**: 进度更新、回测结果、预警通知、异常检测
- **关键API**: /api/kline(带缓存穿透处理)、/api/indicator(基于缓存计算)、/api/fetch_all(批量获取)

## 因子系统架构 (2026-06-14 最终定版，2026-06-13 对比优化)
- **边界文档**: `docs/因子系统-架构与边界.md` — 因子≠事件≠信号≠评测、算法只写一份、数据边界
- **规则文档**: `docs/因子系统-实操规则手册.md` — 29因子清单(6类)、10事件类型、11类统计、评测规则
- **落地文档**: `docs/因子系统-项目落地实操指南.md` — 项目如何改造到因子系统(模块对照/DDL/API/实施路径)
- **UI文档**: `docs/因子系统-消费端UI设计规范.md` — 8个消费端UI模块的边界/规则/交互/验收(不写时间)
- **文档链**: 架构与边界(边界) + 实操规则手册(规则) + 项目落地实操指南(实施) + 消费端UI设计规范(前端) = 四合一
- **核心改造**: factors/strategies/detectors/stats 四模块计算归一到 factor_lib.py；新建 event_engine.py + evaluation.py；废弃 anomaly_detector.py 和 stats_algorithms.py
- **29因子**: A价格动量(8)+B K线形态(5)+C成交量(5)+D波动率(4)+E技术指标(5)+F资金流(2)
- **依赖图**: 仅3条依赖链(BIAS→MA5, MACD_DEA→MACD_DIF, KDJ_D→KDJ_K)，26个因子独立可并行
- **数据库**: 新增4张表(factor_value/event_log/event_evaluation/signal_subscription)
- **实施**: 4 Phase 约17工作日 (Phase1因子层→Phase2事件引擎→Phase3策略+实时→Phase4前端)
- **不动**: risk/、K线图表渲染、回测引擎框架、Flask-SQLite架构
- **表达式引擎策略** (2026-06-13 新增): Phase A Python类(当前29因子+10事件) → Phase B TypeScript表达式引擎(未来)，架构已预留迁移接口，上层模块零改动
- **2026-06-13 对比优化** (vs AI豆包版/Qcode版):
  - 实操规则手册: 新增§2.5事件输出规范、§4.3 IC计算规则、§12因子可视化规则
  - 落地实操指南: 新增§7.0表达式引擎分阶段策略
  - 架构与边界: §9.3增强为两阶段描述
  - UI设计规范: 无需修改（已完善）

## 交易记录模块 (2026-06-09 完成)
- **数据来源**: `data/BalanceStatement/` 目录下的PDF交割单
- **处理脚本**: `process_pdf_statement.py`，支持JSON+SQLite双写
- **同步命令**: `python data/BalanceStatement/process_pdf_statement.py --sync`
- **当前数据**: 6064条交易记录、11条持仓记录
- **业务类型**: 基金红股、普通买入/卖出、基金赎回/申购、股息个税、融券回购等30+类型
- **API端点**:
  - `GET /api/trades` — 交易记录列表
  - `GET /api/trades/summary` — 摘要统计
  - `GET /api/trades/stock/<code>` — 单股票交易
  - `GET /api/trades/holdings` — 持仓记录
  - `GET /api/trades/kline_markers/<code>` — K线标记数据
  - `POST /api/trades/sync` — JSON同步到SQLite
- **K线标记格式**: 买入(红色/belowBar/arrowUp)、卖出(绿色/aboveBar/arrowDown)
- **前端**: `web/static/js/trades.js` 交易记录面板，中栏"交易记录"Tab

## 文件结构
- `web/static/index.html`: 主页面，三栏布局
- `web/static/css/style.css`: 样式文件，包含三栏布局CSS
- `web/static/js/app.js`: 主应用逻辑，包含导航、股票选择、WebSocket管理
- `web/static/js/indicator.js`: 指标渲染逻辑
- `web/static/js/kline.js`: K线图管理
- `web/static/js/risk.js`: 风控设置面板
- `web/static/js/factor.js`: 因子分析面板
- `web/static/js/trades.js`: 交易记录面板
- `web/app.py`: Flask主应用，包含API路由
- `web/api/data_ops.py`: 数据操作API，包含一键获取和一键回测
- `web/api/indicators.py`: 指标计算API
- `web/api/risk.py`: 风控配置API
- `web/api/factors.py`: 因子API
- `web/api/trade_records.py`: 交易记录API
- `web/ws.py`: WebSocket管理，包含进度推送函数
- `data/BalanceStatement/process_pdf_statement.py`: PDF交割单处理脚本
- `docs/DATA_FLOW_ANALYSIS.md`: 数据流分析文档，包含完整架构图和缓存策略

## 信号检测与预警系统 v2.0 (2026-06-14 架构重构)
- **文档**: `docs/技术指标信号检测与预警系统设计.md` v2.0
- **核心理念**: 算法只写一份，多方消费（统计/预警/信号面板都用同一算法）
- **三层架构**:
  - L1 通用算法库: 7个算法 (MACross/VolumeAnomaly/MACD/Pattern/RSI/KDJ/SupportResist)
  - L2 信号配置层: 信号 = 算法 + 筛选条件 + 参数，每股票独立配置
  - L3 消费层: 统计模块/预警模块/信号面板
- **MACrossDetector**: 一份代码输出所有MA对(5×10, 5×20, ..., 120×250)的全部交叉事件
- **异步任务队列**: AlgorithmTaskQueue + ThreadPoolExecutor，切换股票自动取消旧任务
- **WebSocket进度**: /ws/algorithm/progress 实时推送计算进度
- **算法注册表**: ALGORITHM_REGISTRY，统一参数schema
- **信号模板**: SIGNAL_TEMPLATES + CUSTOM_SIGNALS，支持参数化
- **信号 = 算法 + filter表达式**: 不是专属类，而是算法事件的子集

## Alphalens 范式调研 (2026-06-14)
- **文档**: `docs/特征提取与规律发现——Alphalens范式调研与架构升级建议.md`
- **对标产品**: AlphaLens(因子分析)、Qlib(表达式引擎)、Feature Store(offline/online分离)、DolphinDB(流批一体)
- **核心差距**: v2.0缺少连续因子值(FactorValue)，只有离散事件，无法做IC/分层/衰减分析
- **v3.0 建议**: 表达式引擎 + FactorValue中间层 + 五维分析(IC/分层/衰减/信号触发/换手率) + 离线/在线分离
- **关键洞察**: 信号检测本质就是量化领域的 Feature Engineering + Factor Analysis
- **不照搬**: 把AlphaLens/Qlib/Feature Store的设计逻辑化入v3.0，不是直接复制代码

## 统一架构文档 v2.0 (2026-06-14 深度调研重写)
- **文件**: `docs/信号预警与统计分析统一架构设计-v2.0.md` ← **当前主干设计文档**
- **取代**: v1.0 统一架构文档 + 信号检测与预警 v2.0 + Alphalens调研建议
- **核心升级**: Python类算法池 → 表达式引擎 + Factor Pipeline + Factor Store
- **5个对标系统**: Qlib(表达式引擎)、Zipline(Factor/Filter/Event)、tsfresh(1200+特征分类)、Feature Store(四维索引)、Quant4.0(DAG)
- **五层架构**: L1 Data(离线/在线) → L2 Expression Engine(表达式→AST) → L3 Factor Pipeline(DAG调度) → L4 Event Detector(Filter命中) → L5 Consumer(统计/预警/回测/选股)
- **60个预置因子**: 6大类(价格动量16/K线形态8/成交量12/波动率10/技术指标10/事件信号10)，基于Qlib Alpha158分类
- **30个基础算子**: MA/EMA/STD/SUM/MAX/MIN/CROSS_UP/CROSS_DOWN/RANK/ZSORE/CORR/IF等
- **Factor Store四维索引**: (code, factor_id, time_key, params_hash)唯一确定一个因子值
- **分钟线分档**: 1M/5M/15M/30M/60M/DAY 6档，框选≤5000根前端即时，>20000根后端查表
- **数据追溯**: 任何数字 → factor_id → 表达式 → 依赖字段 → 原始K线
- **开发计划**: 12 Phases，约28工作日，P0优先实现表达式引擎+预置因子库(Phase 1-5, ~13天)
- **文档链**: v2.0 本文档 = 当前主干 | v1.0 旧文档 = deprecated | Alphalens调研 = v3.0远景参考
