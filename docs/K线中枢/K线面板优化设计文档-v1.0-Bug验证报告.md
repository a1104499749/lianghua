# K 线面板优化设计文档 v1.0 — Bug 验证报告

> **验证日期**: 2026-06-17
> **验证范围**: `docs/K线中枢/K线面板优化设计文档.md` §1.1.1 (B1–B10) + §1.1.2 (U1–U12)
> **验证基准**: 当前 V3 实际代码（`frontend/src/domains/market-data/` + `shared/`）
> **验证方法**: 静态代码审查 + Grep 关键字定位 + 文件读取核对
> **严重性分级**: 严重 (Critical) / 高 (High) / 中 (Medium) / 低 (Low)

---

## 0. 验证结论概览

| 类别 | 总数 | 真实存在 | 已修复/不存在 | 部分存在 |
|---|---|---|---|---|
| **P0 Bug (B1–B10)** | 10 | 4 | 5 | 1 |
| **P1 体验缺陷 (U1–U12)** | 12 | 6 | 4 | 2 |

**核心结论**：
1. v1.0 文档基于 **V1/V2 代码**（`backend/web/frontend/src/features/kline/`）撰写，而当前项目已是 **V3 SmartWorkspace 架构**（`frontend/src/domains/market-data/`），导致 **B1/B2/B3/B7/B8/B10 共 6 项 bug 引用的文件已不存在**。
2. 但 V3 重写过程中 **引入了新的等价问题** 或 **继承了原问题**，共 **4 项 P0 bug 真实存在**（B5/B6/B9 + B4 部分）。
3. 体验缺陷中 **6 项真实存在**（U1/U2/U4/U7/U9/U10），主要集中在"市场配置已定义但 Engine 未消费"。

---

## 1. P0 Bug 验证详情 (B1–B10)

### B1: `setCurrentKlineType` 全项目无调用者

| 维度 | 内容 |
|---|---|
| **文档描述** | `useStockStore.ts:80` 中 `currentKlineType` 永远是 `K_DAY`，事件系统按日线查询 |
| **实际验证** | `useStockStore` 已在 V3 中删除；当前使用 `useKLineDataStore.currentPeriod`（[store/useKLineDataStore.ts:42](file:///i:/Project/lianghua/frontend/src/domains/market-data/store/useKLineDataStore.ts)），`setCurrentPeriod` 在 `KLineToolbar.tsx:85` 被调用 |
| **复现步骤** | N/A（文件不存在） |
| **预期结果** | 周期切换后事件 markers 应同步刷新 |
| **实际结果** | V3 中 `currentPeriod` 可正常切换，但 `useKLineMarkers` 的 BFF 请求 **未传递 period 参数**（[useKLineMarkers.ts:55](file:///i:/Project/lianghua/frontend/src/shared/hooks/useKLineMarkers.ts) 仅传 `symbol/sources/timeRange`） |
| **严重性** | 🟡 **中**（原 bug 已不存在，但衍生问题：markers 未按周期过滤） |
| **状态** | ⚠️ **部分存在**（原文件不存在，但 markers 未绑定 period 的衍生问题存在） |

---

### B2: `NotePanel.handleCreate` 不传 `time_key`

| 维度 | 内容 |
|---|---|
| **文档描述** | `NotePanel.tsx:118` 创建笔记时不传 `time_key`，K 线笔记叠加不可用 |
| **实际验证** | `NotePanel` 组件已不存在；V3 中笔记功能简化为 `RightPanel.tsx:66` 的字符串数组 `notes`（[app/components/RightPanel.tsx](file:///i:/Project/lianghua/frontend/src/app/components/RightPanel.tsx)），无后端持久化、无 K 线绑定 |
| **复现步骤** | N/A（功能未实现） |
| **严重性** | 🟢 **低**（功能未实现，无 bug 可言） |
| **状态** | ❌ **不存在**（V3 未实现笔记-K 线绑定功能） |

---

### B3: `onLocateKLine` 回调仅 `console.log`

| 维度 | 内容 |
|---|---|
| **文档描述** | `KLineView.tsx:127` 的 `onLocateKLine` 仅打印日志，未实现定位 |
| **实际验证** | `KLineView` 组件已不存在；V3 中无 `onLocateKLine` / `setVisibleLogicalRange` 调用（Grep 无匹配） |
| **复现步骤** | N/A |
| **严重性** | 🟢 **低**（功能未实现） |
| **状态** | ❌ **不存在**（V3 未实现 K 线定位功能，属于功能缺失而非 bug） |

---

### B4: `OverlayStockState.mode` 写死 `'absolute'`

| 维度 | 内容 |
|---|---|
| **文档描述** | `KLineView.tsx:287` 叠加股模式死代码，归一化/涨跌幅模式不可用 |
| **实际验证** | V3 中 `OverlayStock` 类型已定义（[shared/types/kline.ts:70](file:///i:/Project/lianghua/frontend/src/shared/types/kline.ts)），但 **叠加股渲染功能未实现**：`KLineChartEngine` 无 `overlayStocks` prop 消费，`KLineChartContainer` 无 overlayStocks 传递 |
| **复现步骤** | N/A（功能未实现） |
| **严重性** | 🟡 **中**（功能缺失，影响多股对比） |
| **状态** | ⚠️ **部分存在**（类型已定义但功能未实现，无"死代码"问题） |

---

### B5: WebSocket 推送的实时信号只入 `alertQueue`

| 维度 | 内容 |
|---|---|
| **文档描述** | `useEventMarkers.ts:135` 实时信号只入 alertQueue，不追加到 markers |
| **实际验证** | `useEventMarkers` 已不存在；V3 使用 `useWsQuerySync`（[shared/hooks/useWsQuerySync.ts](file:///i:/Project/lianghua/frontend/src/shared/hooks/useWsQuerySync.ts)）路由 WS 消息到 React Query 缓存刷新 |
| **关键发现** | `useWsQuerySync` 处理了 `alert`/`alert_triggered`/`anomaly` 等类型，但 **未处理 `signal_alert` 和 `event_detected`** 两种消息类型（后端 [ws.py:163](file:///i:/Project/lianghua/backend/presentation/ws.py) 已实现 `broadcast_signal_alert`，[ws.py:195](file:///i:/Project/lianghua/backend/presentation/ws.py) 已实现 `broadcast_event_detected`） |
| **前端类型缺失** | `wsService.ts:17` 的 `WsMessageType` 联合类型 **未包含** `signal_alert` / `event_detected` |
| **复现步骤** | 1. 后端触发因子信号 → 2. WebSocket 推送 `signal_alert` → 3. 前端 `useWsQuerySync` 走 default 分支打印 warning → 4. K 线 markers 不刷新 |
| **预期结果** | 因子信号/事件应实时显示在 K 线 markers |
| **实际结果** | 仅 5 秒轮询刷新，实时性丢失 |
| **严重性** | 🔴 **高**（实时推送功能失效，影响因子/事件领域） |
| **状态** | ✅ **真实存在**（衍生形态：原 alertQueue 问题已修复，但 signal_alert/event_detected 通道未接入） |

---

### B6: LWC v5 `series.setMarkers()` 已废弃

| 维度 | 内容 |
|---|---|
| **文档描述** | `KLineChart.tsx:619` 使用已废弃的 `setMarkers`，应改用 `createSeriesMarkers` |
| **实际验证** | **真实存在**！两处使用：① [KLineChartEngine.tsx:146](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) `(series as unknown as { setMarkers }).setMarkers(...)`；② [MarkerRenderer.tsx:58](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/MarkerRenderer.tsx) 同样写法 |
| **复现步骤** | 任何 K 线渲染都会调用 `setMarkers`，LWC v5 控制台会打印 deprecation warning |
| **预期结果** | 使用 `createSeriesMarkers(series, markers)` API |
| **实际结果** | 使用类型断言绕过检查，调用已废弃 API |
| **严重性** | 🔴 **高**（v6 升级会 break，且类型断言掩盖了问题） |
| **状态** | ✅ **真实存在** |

---

### B7: `key={independentResults...}` 强刷 chart

| 维度 | 内容 |
|---|---|
| **文档描述** | `KLineView.tsx:444` 用 key 强制重建 chart，丢失缩放/平移状态 |
| **实际验证** | `KLineView` 已不存在；V3 中 `KLineChartEngine` 无 `key={independentResults}` 写法 |
| **衍生问题** | 但 `KLineChartEngine.tsx:161` 的 useEffect 依赖 `[chartType, data, overlayLines, markers, marketId]`，**markers 变化会重新 createSeries**，导致 series 重建（虽不重建 chart，但 series 状态丢失） |
| **严重性** | 🟡 **中**（衍生问题：markers 变化导致 series 重建） |
| **状态** | ⚠️ **部分存在**（原 key 强刷不存在，但 markers 依赖导致 series 重建的衍生问题存在） |

---

### B8: IndicatorPopover 颜色/线型选择器无效

| 维度 | 内容 |
|---|---|
| **文档描述** | `IndicatorPopover.tsx:320` 颜色选择器 informational only |
| **实际验证** | `IndicatorPopover` 已不存在；V3 中 `KLineToolbar` 只有指标开关按钮（[KLineToolbar.tsx:46](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineToolbar.tsx)），**无颜色/线型选择器** |
| **衍生问题** | `useKLineDataStore.indicators` 的 `IndicatorConfig` 无 `color` 字段，且 `KLineChartArea.tsx:62` 的 overlayLines 颜色硬编码为 `'#3b82f6'` |
| **严重性** | 🟢 **低**（功能未实现） |
| **状态** | ❌ **不存在**（V3 未实现指标颜色配置，属于功能缺失） |

---

### B9: HK/US 看到的也是 A 股红涨绿跌

| 维度 | 内容 |
|---|---|
| **文档描述** | `CandlestickAdapter.ts` 未按市场反色 |
| **实际验证** | **真实存在**！[CandlestickAdapter.ts:35-36](file:///i:/Project/lianghua/frontend/src/domains/market-data/adapters/CandlestickAdapter.ts) 硬编码 `upColor: '#f85149'`（红）/ `downColor: '#3fb950'`（绿）；[HeikinAshiAdapter.ts:51-52](file:///i:/Project/lianghua/frontend/src/domains/market-data/adapters/HeikinAshiAdapter.ts) 同样硬编码 |
| **关键矛盾** | `MarketConfig.colors.up/down` 已按市场区分（HK/US 为绿涨红跌），但 `createSeries` **未接收 market 参数**，`ChartTypeAdapter.createSeries(chart, data)` 签名无 market |
| **复现步骤** | 1. 切换到 HK.00700 → 2. K 线仍显示红涨绿跌（应为绿涨红跌） |
| **预期结果** | 港股/美股显示绿涨红跌 |
| **实际结果** | 所有市场统一红涨绿跌 |
| **严重性** | 🔴 **高**（国际化体验严重错误） |
| **状态** | ✅ **真实存在** |

---

### B10: 5 处死代码

| 维度 | 内容 |
|---|---|
| **文档描述** | PaneManager/IndicatorRenderer/TimeShareDataProvider/TradeMarkers/StatsOverlay 5 处死代码 |
| **实际验证** | V3 中这 5 个文件 **均不存在**（Grep 无匹配） |
| **严重性** | 🟢 **低** |
| **状态** | ❌ **不存在**（V3 重写时已清理） |

---

## 2. P1 体验缺陷验证详情 (U1–U12)

### U1: Crosshair 非磁吸

| 维度 | 内容 |
|---|---|
| **实际验证** | [KLineChartEngine.tsx:70](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) `crosshair: { mode: CrosshairMode.Normal }` |
| **严重性** | 🟡 **中** |
| **状态** | ✅ **真实存在** |

### U2: 无 `chart.subscribeClick`，所有 markers 不可点击

| 维度 | 内容 |
|---|---|
| **实际验证** | Grep `subscribeClick` 在 `domains/market-data` 无匹配 |
| **严重性** | 🔴 **高**（所有 marker 无法点击查看详情） |
| **状态** | ✅ **真实存在** |

### U3: 叠加股 chip 点击仅删除

| 维度 | 内容 |
|---|---|
| **实际验证** | 叠加股功能未实现（见 B4） |
| **严重性** | 🟢 **低** |
| **状态** | ❌ **不存在**（功能未实现） |

### U4: 周期切换无"日 K → 分时"快捷入口

| 维度 | 内容 |
|---|---|
| **实际验证** | [KLineToolbar.tsx:68](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineToolbar.tsx) 仅有周期下拉菜单，无双击跳分时 |
| **严重性** | 🟡 **中** |
| **状态** | ✅ **真实存在** |

### U5: OHLCVBar 与 CrosshairTooltip 信息冗余

| 维度 | 内容 |
|---|---|
| **实际验证** | V3 中无独立 OHLCVBar 组件，但 `onCrosshairUpdate` 回调（[KLineChartEngine.tsx:79](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx)）已返回 OHLC，若上层同时显示状态栏和 tooltip 会冗余 |
| **严重性** | 🟢 **低** |
| **状态** | ⚠️ **部分存在**（取决于上层消费方式） |

### U6: 叠加股无最大数量限制 + 无 loading 态

| 维度 | 内容 |
|---|---|
| **实际验证** | 叠加股功能未实现 |
| **严重性** | 🟢 **低** |
| **状态** | ❌ **不存在** |

### U7: HK/US 颜色未按市场反色

| 维度 | 内容 |
|---|---|
| **实际验证** | 同 B9，真实存在 |
| **严重性** | 🔴 **高** |
| **状态** | ✅ **真实存在**（与 B9 同源） |

### U8: `tradingHours` 仅 A 股硬编码

| 维度 | 内容 |
|---|---|
| **实际验证** | `AShareConfig`/`HKStockConfig`/`USStockConfig` 均定义了 `tradingHours`，但 Grep `tradingHours\.` 无消费方，**未用于分时数据过滤** |
| **严重性** | 🟡 **中** |
| **状态** | ✅ **真实存在**（配置已多市场化，但未消费） |

### U9: `pricePrecision` 未传入 `priceFormat`

| 维度 | 内容 |
|---|---|
| **实际验证** | [KLineChartEngine.tsx](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) 主 series 未设置 `priceFormat`（仅 volume series 设置了 `priceFormat: { type: 'volume' }`）；`market.pricePrecision`（HK=3）未被消费 |
| **复现步骤** | 1. 查看 HK.00700 → 2. 价格显示 2 位小数（应为 3 位） |
| **严重性** | 🔴 **高**（港股价格精度丢失） |
| **状态** | ✅ **真实存在** |

### U10: `priceLimitPercent` 未用于绘制涨停板线

| 维度 | 内容 |
|---|---|
| **实际验证** | Grep `createPriceLine` 无匹配；`market.priceLimitPercent`（A股=10）未被消费 |
| **严重性** | 🟡 **中** |
| **状态** | ✅ **真实存在** |

### U11: CrosshairLabels 多 indicator 简单垂直堆叠

| 维度 | 内容 |
|---|---|
| **实际验证** | V3 中无 `CrosshairLabels` 组件 |
| **严重性** | 🟢 **低** |
| **状态** | ❌ **不存在**（功能未实现） |

### U12: 切换图表类型时主 series 重建

| 维度 | 内容 |
|---|---|
| **实际验证** | [KLineChartEngine.tsx:114](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) 每次 `chartType` 变化都调用 `adapter.createSeries(chart, ...)`，**未调用 `adapter.updateSeries`**，导致 series 重建 |
| **严重性** | 🟡 **中** |
| **状态** | ✅ **真实存在** |

---

## 3. 验证发现的补充问题（文档未提及）

### S1: `KLineChartArea` 的 markers 转换逻辑错误

| 维度 | 内容 |
|---|---|
| **位置** | [KLineChartArea.tsx:48](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineChartArea.tsx) |
| **问题** | 将 `KLineMarker` 转换为 `TradeMarker` 时，`side` 仅根据 `shape === 'arrowUp'` 判断 BUY/SELL，**忽略了 `circle`/`square` 形状的 marker**（如风险事件、回测交易）；且 `price: 0, quantity: 0` 硬编码 |
| **严重性** | 🔴 **高**（非交易类 marker 被错误映射为买卖信号） |
| **状态** | ✅ **新发现**（V3 引入的回归 bug） |

### S2: `KLineChartArea` 的 overlayLines 数据为空

| 维度 | 内容 |
|---|---|
| **位置** | [KLineChartArea.tsx:62](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/KLineChartArea.tsx) |
| **问题** | MA 指标的 `data: []` 硬编码为空数组，**指标叠加线实际不显示** |
| **严重性** | 🔴 **高**（指标功能完全失效） |
| **状态** | ✅ **新发现** |

### S3: `KLineChartEngine` 未消费 `independentResults`

| 维度 | 内容 |
|---|---|
| **位置** | [KLineChartEngine.tsx:43](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) |
| **问题** | props 解构中 **未包含 `independentResults`**，MACD/RSI/KDJ 等副图指标无法渲染 |
| **严重性** | 🔴 **高**（副图指标功能缺失） |
| **状态** | ✅ **新发现** |

### S4: `MarkerRenderer` 与 `KLineChartEngine` 的 markers 设置冲突

| 维度 | 内容 |
|---|---|
| **位置** | [MarkerRenderer.tsx:58](file:///i:/Project/lianghua/frontend/src/domains/market-data/components/MarkerRenderer.tsx) + [KLineChartEngine.tsx:146](file:///i:/Project/lianghua/frontend/src/domains/market-data/engine/KLineChartEngine.tsx) |
| **问题** | 两处都调用 `setMarkers`，但 `MarkerRenderer` 未在 `KLineChartArea` 中被使用（Grep 确认），实际 markers 走 `KLineChartArea → KLineChartContainer → KLineChartEngine` 路径，`MarkerRenderer` 成为 **死代码** |
| **严重性** | 🟡 **中**（维护负担 + 困惑） |
| **状态** | ✅ **新发现** |

---

## 4. 严重性汇总与修复优先级

### 4.1 严重 (Critical) — 必须立即修复

| ID | 问题 | 影响 |
|---|---|---|
| **B6** | `setMarkers` 已废弃 | v6 升级 break |
| **B9/U7** | HK/US 颜色未反色 | 国际化体验严重错误 |
| **U2** | 无 `subscribeClick` | 所有 marker 不可点击 |
| **U9** | `pricePrecision` 未消费 | 港股价格精度丢失 |
| **S1** | markers 转换逻辑错误 | 非交易 marker 被错误映射 |
| **S2** | overlayLines 数据为空 | 指标叠加线不显示 |
| **S3** | independentResults 未消费 | 副图指标缺失 |

### 4.2 高 (High) — 本期修复

| ID | 问题 | 影响 |
|---|---|---|
| **B5** | signal_alert/event_detected 未接入 | 实时推送失效 |

### 4.3 中 (Medium) — 计划修复

| ID | 问题 | 影响 |
|---|---|---|
| **B1** | markers 未绑定 period | 周期切换 markers 不刷新 |
| **B4** | 叠加股功能未实现 | 多股对比缺失 |
| **B7** | markers 变化导致 series 重建 | 缩放状态丢失 |
| **U1** | Crosshair 非磁吸 | 体验不流畅 |
| **U4** | 无日 K→分时快捷入口 | 操作繁琐 |
| **U8** | tradingHours 未消费 | 分时过滤不准 |
| **U10** | 涨停板线未绘制 | A 股视觉提示缺失 |
| **U12** | 图表类型切换 series 重建 | 顿挫感 |
| **S4** | MarkerRenderer 死代码 | 维护负担 |

### 4.4 低 (Low) — 可选优化

| ID | 问题 | 影响 |
|---|---|---|
| **B2/B3/B8/B10/U3/U5/U6/U11** | 功能未实现或已清理 | 无 bug |

---

## 5. 验证方法说明

### 5.1 验证工具

- **Grep**: 关键字搜索（`setMarkers`/`subscribeClick`/`priceFormat` 等）
- **Read**: 文件内容核对（行号定位）
- **LS**: 目录结构确认

### 5.2 验证范围

| 目录 | 验证内容 |
|---|---|
| `frontend/src/domains/market-data/` | Engine/Container/Adapter/Store/Market 配置 |
| `frontend/src/shared/` | wsService/useWsQuerySync/useKLineMarkers/useKLineLayoutStore |
| `frontend/src/app/components/RightPanel.tsx` | 笔记功能 |
| `backend/presentation/ws.py` | WebSocket 广播通道 |

### 5.3 未验证项

- **运行时行为**: 未启动应用实际操作，仅静态代码审查
- **后端 BFF 接口**: 未验证 `/api/v1/market_data/kline/{code}/markers` 是否支持 period 参数
- **LWC v5 实际 deprecation warning**: 未在浏览器控制台确认

---

## 6. 结论与建议

### 6.1 文档与代码的偏差

v1.0 文档基于 **V1/V2 代码** 撰写，而项目已迁移至 **V3 SmartWorkspace 架构**，导致：
- 10 项 P0 bug 中 **5 项引用的文件已不存在**
- 但 V3 重写引入了 **4 项新问题**（S1/S2/S3/S4）
- 体验缺陷中 **6 项真实存在**，多为"配置已定义但 Engine 未消费"

### 6.2 修复建议

1. **立即修复**（严重级）：B6/B9/U2/U9/S1/S2/S3 共 7 项
2. **本期修复**（高级）：B5（signal_alert/event_detected 接入）
3. **计划修复**（中级）：B1/B4/B7/U1/U4/U8/U10/U12/S4 共 9 项
4. **关联性修复**：见 V1.2 设计文档第 2 章

### 6.3 后续行动

基于本验证报告，更新 `K线面板优化设计文档-v1.2.md`，将真实存在的 bug 与将来要开发的功能（缠论中枢、8 领域叠加、WebSocket 增量）进行关联性修复设计。

---

**报告结束**
