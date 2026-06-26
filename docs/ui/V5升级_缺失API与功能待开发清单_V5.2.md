# V5 UI 升级 — 缺失 API / 功能待开发清单

> **版本**: v1.0 | **日期**: 2026-06-25
> **说明**: 本文档列出 V5 UI 已实现但后端 API 尚未提供、或功能逻辑待完善的部分，供后续后端开发参考。前端 UI 已全部画出并使用 Mock 数据，API 接入后只需替换数据源即可。

---

## 一、实时行情类 API

| # | API 路径 | 功能 | 优先级 | 前端组件 | 当前状态 |
|---|---------|------|--------|---------|---------|
| 1.1 | `/api/v1/market-data/realtime/ticker/{code}` | **逐笔成交（分时成交明细）**<br>返回最近 N 笔逐笔成交：时间/价格/成交量/方向(B/S/中性) | P0 | `OrderBookPanel.TradeListPanel` | Mock 数据（30笔随机生成），需接入真实 tick 数据 |
| 1.2 | `/api/v1/market-data/realtime/orderbook/{code}` | **五档盘口增强**<br>当前已有API，但需确认：<br>- 买卖档位数量（5档/10档可配置）<br>- 委比/委差统计<br>- 量比数据 | P0 | `OrderBookPanel`（盘口Tab+统计Tab） | 五档盘口已接入API；统计Tab（委比/委差/量比/内外盘）Mock待接入 |
| 1.3 | `/api/v1/market-data/intraday/snapshot/{code}` | **当日分时快照（3秒粒度）**<br>分时图数据：<br>- 时间序列（9:30-11:30, 13:00-15:00）<br>- 价格/均价/成交量<br>- 昨收基准价<br>**盘内订阅 WebSocket，盘外拉取当日3秒快照** | P0 | K线分时图（chartType='time' 时使用） | 未实现分时图，当前分时图复用K线容器渲染 |
| 1.4 | WebSocket `/ws/ticker` | **实时逐笔推送**<br>盘口+逐笔成交的 WebSocket 实时推送 | P0 | OrderBookPanel | 已有 KLine 实时订阅框架，需扩展 ticker 类型 |

---

## 二、K线/图表类 API

| # | API 路径 | 功能 | 优先级 | 前端组件 | 当前状态 |
|---|---------|------|--------|---------|---------|
| 2.1 | K线数据增加分时周期 | **3秒快照分时周期**<br>在现有 KlinePeriod 枚举中增加 `TIME_3S`（分时）周期<br>分时与K线共用一套底层图表容器，只是数据源不同 | P0 | `KLineChartContainer` | 分时按钮已在Toolbar？需确认；当前只有1分~年周期 |
| 2.2 | `/api/v1/market-data/kline/avg-line/{code}` | **分时均价线数据**<br>分时图需叠加均价线（VWAP），可以后端计算返回也可前端累计计算 | P1 | K线分时图 | 未实现均价线 |
| 2.3 | Lightweight Charts 主题同步 | **图表颜色随主题切换**<br>监听 `lianghua:theme-change` CustomEvent，动态更新图表配色（背景/网格/文字/蜡烛色） | P1 | `KLineChartContainer` | 指标颜色硬编码，未响应主题切换事件 |

---

## 三、市场数据类 API

| # | API 路径 | 功能 | 优先级 | 前端组件 | 当前状态 |
|---|---------|------|--------|---------|---------|
| 3.1 | `/api/v1/market-data/capital-flow/{code}` | **资金流向**<br>主力净流入/北向资金/融资余额/大单/中单/小单 | P1 | `FeatureContent`（资金面区块） | Mock 硬编码数据 |
| 3.2 | `/api/v1/market-data/sector/{code}` | **板块/同行**<br>所属板块/板块涨幅/板块排名/同行股票列表 | P1 | `FeatureContent`（板块/同行区块） | Mock 硬编码数据 |
| 3.3 | `/api/v1/indicator/signals/{code}` | **技术面信号**<br>MA/MACD/RSI/KDJ/BOLL 等指标状态（金叉/死叉/超买/超卖/多空排列） | P1 | `FeatureContent`（技术面信号区块） | Mock 硬编码5条信号 |
| 3.4 | `/api/v1/market-data/snapshot` | **快照增强**<br>当前 snapshot-fallback 缺少字段：<br>- 换手率<br>- 市盈率(TTM)<br>- 总市值/流通市值<br>- 量比<br>- 委比/委差 | P2 | `FeatureContent`（实时行情区块） | 现有字段可用，增强字段显示为 `--` |

---

## 四、顶部通知系统 API/WebSocket

| # | 功能 | 说明 | 优先级 | 当前状态 |
|---|------|------|--------|---------|
| 4.1 | **系统通知滚动条**<br>TopBar 中间 marquee 区域 | 实时滚动展示系统事件：<br>- 因子计算进度/完成<br>- K线数据拉取完成<br>- WebSocket连接状态<br>- 风控预警<br>- 策略信号触发<br>需 WebSocket 推送 + 前端环形队列 | P1 | TopBar 当前只有静态行情状态/WS状态，无滚动通知 |
| 4.2 | **通知下拉面板**<br>TopBar 右侧通知按钮 | 三Tab：进度/健康度/通知<br>需后端提供任务进度/系统健康/通知列表 API | P2 | 通知按钮已有（无下拉面板） |
| 4.3 | **系统健康度 API**<br>`/api/v1/meta/health/detailed` | 返回：<br>- 数据健康度评分<br>- WebSocket延迟<br>- API响应时间<br>- 缓存命中率<br>- 富途OpenD状态<br>- SQLite/DuckDB状态 | P2 | 健康度Tab需要数据；当前只有简单health端点 |

---

## 五、K线图功能增强（前端内部待实现）

| # | 功能 | 说明 | 优先级 |
|---|------|------|--------|
| 5.1 | **分时图模式**<br>（昨收基准线 + 均价线 + 成交量副图） | chartType='time' 时：<br>- 主图显示分时走势（折线+面积填充）<br>- 昨收价水平虚线（多空分界）<br>- 均价线（黄色/琥珀色叠加）<br>- 成交量副图（按涨跌分色） | P0 |
| 5.2 | **指标颜色主题化** | registry.ts 注册的19个指标颜色硬编码为 Tailwind 默认色（#f59e0b/#3b82f6等），需改为从 CSS 变量读取，响应主题切换 | P1 |
| 5.3 | **盘口折叠状态持久化** | OrderBookPanel 折叠/展开状态保存到 localStorage | P2 |
| 5.4 | **盘口量能背景条动态缩放** | 当前用首屏最大量计算，新数据到来时应动态更新 maxVol | P2 |

---

## 六、其他领域 FeatureContent（当前非 market-data 域）

其他7个领域（factor/strategy/backtest/portfolio/monitor/report/risk）的 FeatureContent 已有或按注册表加载，本次 V5 升级主要聚焦 market-data 域的 K线+盘口布局，其他领域保持现有功能即可。

---

## 七、数据接入优先级建议

**第一批（P0，核心看盘体验）**：
1. 分时3秒快照 API + WebSocket 订阅
2. 逐笔成交 ticker API + WebSocket 推送
3. 盘口统计数据（委比/委差/量比/内外盘）
4. 分时图模式（昨收线+均价线）前端实现

**第二批（P1，信息完整性）**：
5. 资金流向 API
6. 板块/同行 API
7. 技术指标信号 API
8. 系统通知 WebSocket 推送
9. Lightweight Charts 主题同步

**第三批（P2，体验优化）**：
10. 通知下拉面板（进度/健康度/通知三Tab）
11. 快照增强字段（换手率/市盈率/市值）
12. 盘口折叠持久化
13. 系统健康度详情 API

---

## 附：前端已完成的 V5 UI 改造清单

- ✅ 5列 CSS Grid 布局（220+48+300+1fr+280）
- ✅ TopBar 44px（Logo+状态+通知）
- ✅ DomainRail 48px 垂直图标导航
- ✅ DomainPanel 300px 领域信息面板
- ✅ CenterPanel K线区水平布局：
  - ✅ OrderBookPanel 独立200px盘口面板（Tab切换+折叠+五档盘口+量能背景条+分时成交列表）
  - ✅ KLineChartArea flex-1（无边框圆角，占满右侧空间）
  - ✅ FeatureContent 下方领域功能区
- ✅ RightPanel 280px（主题切换+笔记）
- ✅ StatusBar 32px 底部状态栏
- ✅ 双主题系统（dark/light）：
  - ✅ CSS变量完整定义（:root/.dark/.light）
  - ✅ ThemeProvider + localStorage持久化
  - ✅ useTheme() hook + toggleTheme
  - ✅ RightPanel 主题切换按钮
- ✅ Tailwind 配置V5化（琥珀单色系统，移除彩色发光）
- ✅ 滚动条V5扁平窄条样式
- ✅ 盘口五档量能背景条
- ✅ 分时成交列表（Mock数据，B/S方向色标）
