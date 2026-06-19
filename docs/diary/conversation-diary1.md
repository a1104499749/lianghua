# 对话历史日志

> 本文件由 AI 按 `.trae/rules/10-diary.md` 规则自动追加写入。每次满足触发条件后记录。
> 一个文档最多记录100条对话记录。
> 顺序从上往下记录（新条目追加到文件末尾）。
> 模版参考 `docs\diary\conversation-diary_模版.md`

---

### 第1条,2026-06-18-16:30:00: 修复RSI/MACD TA-Lib优先 + 配置日记规则100%触发

**用户原始需求**:
1. 验证并修复 RSI 计算未遵循 TA-Lib 优先规范的问题（rsi_strategy.py）
2. 验证并修复 MACD 计算未遵循 TA-Lib 优先规范的问题（macd_strategy.py）
3. 因子遵循"不打补丁、不做兼容、只写一份"原则，改完做对照测试确保与 TA-Lib 对齐
4. 确保 `.trae/rules/10-diary.md` 规则能 100% 触发对 `docs/diary/conversation-diary1.md` 的处理

**AI修改的文件**:
1. [新增: backend/shared/indicators.py] 技术指标共享内核（TA-Lib 优先 + 兼容 fallback），单一数据源
2. [修改: backend/domains/strategy/strategies/rsi_strategy.py] 删除本地 calc_rsi，改为 from shared.indicators import calc_rsi
3. [修改: backend/domains/strategy/strategies/macd_strategy.py] 删除本地 calc_macd，改为 from shared.indicators import calc_macd，调用方适配元组返回值
4. [新增: backend/tests/test_strategy_indicators_talib.py] 15 个对照测试（TA-Lib 路径 1e-10，fallback RSI 1e-6/MACD 1e-5）
5. [修改: .trae/rules/10-diary.md] alwaysApply 从 false 改为 true，修正 description 文件路径错误，添加强制执行指令和自检清单
6. [新增: .trae/skills/conversation-diary/SKILL.md] 对话日记写入技能，封装执行逻辑
7. [新增: .trae/skills/conversation-diary/scripts/append_diary.py] 日记追加脚本（--peek 查看编号 / --append 追加条目）
8. [修改: docs/diary/conversation-diary1.md] 修正头部说明（从下往上→末尾追加）

**修改后的结果总结**:
1. RSI/MACD 策略指标现已 TA-Lib 优先，fallback 算法与 TA-Lib 一致（Wilder 平滑 RSI / SMA-seed EMA MACD）
2. 创建 shared/indicators.py 作为单一数据源，遵循"只写一份"原则，factor/strategy/alert 三领域可共用
3. 修复 hist ×2 A股惯例不一致问题（TA-Lib 路径原未 ×2，现统一 ×2）
4. 15 个对照测试全部通过，现有 28 个因子校准测试 + 28 个 DDD/回测测试未破坏（共 71 passed）
5. 日记规则从"智能生效"（不可靠）改为"始终生效"（100% 触发），修正路径错误，配套 Skill + 脚本提供可靠执行

**修改了哪些文件**:
1. backend/shared/indicators.py
2. backend/domains/strategy/strategies/rsi_strategy.py
3. backend/domains/strategy/strategies/macd_strategy.py
4. backend/tests/test_strategy_indicators_talib.py
5. .trae/rules/10-diary.md
6. .trae/skills/conversation-diary/SKILL.md
7. .trae/skills/conversation-diary/scripts/append_diary.py
8. docs/diary/conversation-diary1.md

**备注**:
1. alert/evaluator.py 也有 calc_rsi/calc_macd 重复实现，属于 Phase F3c 后端清理范围，本轮未触碰以避免 scope 膨胀
2. MACD fallback 的 dea（二阶 EMA）收敛较慢，跳过前 65 个有效值后误差 < 1e-5（符合 01-backend.md 规范）
3. 日记规则 100% 触发方案：Rule（alwaysApply: true，确保"必须做"）+ Skill（封装"怎么做"）+ 脚本（自动化编号和追加）

---

### 第2条,2026-06-19-09:52:27: 交易记录与快照集成

**用户原始需求**:
1. 实现成交记录与 K-line marker 集成（调用现有 /portfolio/trades/kline_markers/{code}）。
2. 修复左侧边栏持仓显示（显示名称、刷新、StockSnapshot、hover/active 状态）。
3. 新增股票快照组件 StockSnapshot。
4. 从现有 JSON 对账单导入真实成交数据（调用 /portfolio/statements/sync）。

**AI修改的文件**:
1. [修改: frontend/src/domains/portfolio/services/portfolioApi.ts] 扩展 Position/Trade 类型，新增 syncStatements 与 getTradeMarkers 方法。
2. [修改: frontend/src/domains/portfolio/hooks/usePortfolio.ts] 新增 useSyncStatements、useTradeMarkers hooks。
3. [修改: frontend/src/domains/portfolio/hooks/index.ts] 导出新增 hooks。
4. [新增: frontend/src/domains/portfolio/components/StockSnapshot.tsx] 基于 market-data snapshot 的紧凑行情卡片。
5. [新增: frontend/src/domains/portfolio/components/TradesPanel.tsx] 成交记录列表、代码筛选、刷新、对账单同步。
6. [修改: frontend/src/domains/portfolio/components/HoldingsPanel.tsx] 显示名称、刷新按钮、StockSnapshot、active 高亮。
7. [修改: frontend/src/domains/market-data/components/WatchlistPanel.tsx] 使用持仓/快照名称、显示选中股票快照。
8. [修改: frontend/src/domains/portfolio/components/FeatureContent.tsx] 新增总览/交易记录/快照标签页。
9. [修改: frontend/src/domains/portfolio/components/index.ts] 桶出口新增 StockSnapshot、TradesPanel。

**修改后的结果总结**:
1. 交易记录面板可展示、筛选、刷新，并一键同步 JSON 对账单到 portfolio.db。
2. 持仓/自选股面板均展示股票名称与快照卡片。
3. 成交 K-line markers 已可通过 portfolioApi.getTradeMarkers 获取，BFF 默认包含 portfolio 来源。
4. Portfolio FeatureContent 增加标签页，避免单面板信息过载。

**修改了哪些文件**:
1. frontend/src/domains/portfolio/services/portfolioApi.ts
2. frontend/src/domains/portfolio/hooks/usePortfolio.ts
3. frontend/src/domains/portfolio/hooks/index.ts
4. frontend/src/domains/portfolio/components/StockSnapshot.tsx
5. frontend/src/domains/portfolio/components/TradesPanel.tsx
6. frontend/src/domains/portfolio/components/HoldingsPanel.tsx
7. frontend/src/domains/market-data/components/WatchlistPanel.tsx
8. frontend/src/domains/portfolio/components/FeatureContent.tsx
9. frontend/src/domains/portfolio/components/index.ts

**备注**:
1. 未修改后端，完全复用现有 /portfolio/statements/sync 与 /portfolio/trades/kline_markers/{code} 端点。
2. 未编写测试，未运行命令。
