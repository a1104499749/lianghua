# Debug Session: factor-panel-empty / trade-no-data / subscribe-warning

## 会话信息
- **Session ID**: factor-trade-subscribe
- **开始时间**: 2026-06-14
- **状态**: [OPEN]

## 用户报告
1. **因子显示面板无数据** — 期望：默认展示 A 股胜率高的因子组合
2. **交易记录无数据** — 怀疑之前修改导致不显示
3. **信号订阅功能异常** — 日志中有 FutureWarning（pandas fillna 行为变化），订阅 5 个全 200 但仍可能有问题

## 初始假设（待证据验证）

### Issue 1: 因子面板无数据
- **H1.1**：`event_evaluation` 表为空 → 因未预计算过任何事件评测
- **H1.2**：评测 `precompute` 仅在用户主动点击"保存订阅"后才启动，但 UI 上没有"快速体验"按钮
- **H1.3**：默认订阅配置 `enabled: false` 不会触发预计算 → 数据始终空
- **H1.4**：前端从 `currentStockInfo?.code` 取股票代码，但用户在自选股里没真正选股时是空

### Issue 2: 交易记录无数据
- **H2.1**：`tradeService` 端点路径错误（500/404）
- **H2.2**：后端 `trades` 路由未注册或路径不对
- **H2.3**：数据库表 `trades` 真实为空
- **H2.4**：前端 `TradePanel` 查询参数不匹配（limit/分页/股票代码格式）

### Issue 3: 信号订阅问题
- **H3.1**：5 个 POST /subscribe 都返回 200，但前端 `setSubscriptions` 没正确处理重复订阅
- **H3.2**：后端 create() 缺少 `code` 字段导致入库失败但返回 200
- **H3.3**：pandas FutureWarning 仅是警告，但可能影响 fillna 结果（bool 数组被 downcast 为 object）

## 调查计划
1. 静态读关键文件：event_engine.py, trade 路由/svc, subscription svc
2. 运行后端检查 API 端点真实状态
3. 修复方案确认后实施
