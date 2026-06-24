# Marker 点击跳转与暂未实现标记调研报告

> 调研日期：2026-06-24
> 调研范围：前端 Marker onClick 预留接口 + 全项目"暂未实现"标记清单
> 关联文档：[K线Markers点击跳转与数据追溯](../K线Markers点击跳转与数据追溯.md) + [项目代码与架构文档核对报告](./项目代码与架构文档核对报告.md) §6.8

---

## 一、Marker onClick 现状分析

### 1.1 基础设施已就绪

经核查，Marker 点击跳转的**核心基础设施已完整实现**：

| 组件 | 文件 | 状态 | 职责 |
|------|------|------|------|
| ClickManager | `engine/core/ClickManager.ts` | ✅ 已实现 | 监听 chart 点击 → 命中检测 → 分发事件 |
| MarkerManager | `engine/core/MarkerManager.ts` | ✅ 已实现 | 管理 Provider 注册 → 订阅 ClickManager → 调用 provider.onClick |
| MarkerProvider 接口 | `engine/core/MarkerManager.ts` | ✅ 已定义 | `onClick?(time, providerId, originalData): void` |

### 1.2 点击事件流转链路（已实现）

```
用户点击 K 线图
    ↓
ClickManager 监听 chart.subscribeClick
    ↓
命中检测：点击坐标 → time → 查找该时间 markers → Y 轴容差判断
    ↓
ClickManager 发出 MarkerClickEvent { time, providerId, marker }
    ↓
MarkerManager 订阅事件
    ↓
MarkerManager 按 providerId 查找 Provider
    ↓
调用 provider.onClick(time, providerId, marker.raw)  ← ❌ 3 个 Provider 此处为空实现
    ↓
同时广播给所有 _clickHandlers（外部订阅者）
```

### 1.3 缺失的最后一公里：3 个 Provider 的 onClick

| Provider | 文件 | onClick 状态 | raw 数据 |
|----------|------|-------------|---------|
| FactorMarkerProvider | `domains/strategy/services/FactorMarkerProvider.ts:90` | ❌ 空实现 | `{ score, time_key, direction }` |
| StrategyMarkerProvider | `domains/strategy/services/StrategyMarkerProvider.ts:92` | ❌ 空实现 | `{ strategyName, signal, date }` |
| TradeMarkerProvider | `domains/market-data/engine/core/TradeMarkerProvider.ts:72` | ❌ 空实现 | `{ side, price, quantity, note }` |

**根因**：设计文档（`K线Markers点击跳转与数据追溯.md`）标注为"Phase 2 实现跳转逻辑"，但 Phase 2 已完成因子接入，onClick 跳转逻辑被遗漏。

---

## 二、Marker onClick 开发方案

### 2.1 设计文档已定义的跳转规则

来源：`docs/K线Markers点击跳转与数据追溯.md` §1.1

| Marker 来源 | 跳转目标 | URL 参数 |
|------------|---------|---------|
| factor | `/factor?time={time}&name={factorName}` | time + factorName |
| strategy | `/strategy?time={time}&name={strategyName}` | time + strategyName |
| portfolio (trade) | `/portfolio?time={time}&side={side}` | time + side |
| risk | `/risk?time={time}&event={eventId}` | time + eventId |
| backtest | `/backtest?time={time}&trade={tradeId}` | time + tradeId |
| monitor | `/monitor?time={time}&rule={ruleId}` | time + ruleId |

### 2.2 实现步骤（每个 Provider）

#### FactorMarkerProvider.onClick 实现

```typescript
// FactorMarkerProvider.ts
import { useNavigate } from 'react-router-dom'; // 或通过外部注入 navigate

onClick?: (time: Time, providerId: string, originalData: unknown): void => {
  const raw = originalData as FactorScorePoint;
  // URL 驱动跳转：因子研究页 + 定位到具体因子 + 高亮时间点
  const url = `/factor?time=${raw.time_key}&name=${raw.factor_name}&highlight=true`;
  window.history.pushState({}, '', url);
  // 触发路由更新（react-router v6 需通过 navigate 或 dispatch popstate）
  window.dispatchEvent(new PopStateEvent('popstate'));
};
```

#### StrategyMarkerProvider.onClick 实现

```typescript
onClick?: (time: Time, providerId: string, originalData: unknown): void => {
  const raw = originalData as StrategySignalRaw;
  const url = `/strategy?time=${raw.date}&name=${raw.strategyName}&signal=${raw.signal}`;
  window.history.pushState({}, '', url);
  window.dispatchEvent(new PopStateEvent('popstate'));
};
```

#### TradeMarkerProvider.onClick 实现

```typescript
onClick?: (time: Time, providerId: string, originalData: unknown): void => {
  const raw = originalData as { side: string; price: number; quantity: number; note?: string };
  const url = `/portfolio?time=${time}&side=${raw.side}&price=${raw.price}`;
  window.history.pushState({}, '', url);
  window.dispatchEvent(new PopStateEvent('popstate'));
};
```

### 2.3 架构合规性要点

1. **URL 驱动**：跳转通过 URL query 参数传递上下文，目标页面从 URL 读取（不依赖全局状态）
2. **Provider 自治**：每个 Provider 自己决定点击后做什么，MarkerManager 不硬编码跳转
3. **向后兼容**：不点击 marker 时，现有行为完全不变
4. **DDD 边界**：onClick 实现放 Provider 内（`domains/strategy/services/`），不放 engine 核心

### 2.4 推荐实现路径

| 步骤 | 说明 | 依赖 |
|------|------|------|
| 1. 确认路由表 | 检查 `shared/config/featureContentRegistry.ts` 是否有 `/factor` `/strategy` `/portfolio` 路由 | 无 |
| 2. 实现 3 个 onClick | 在 3 个 Provider 中实现 URL 跳转 | 路由表 ✅ |
| 3. 目标页面接收参数 | 各领域 FeatureContent 从 URL 读取 `time`/`name` 参数并高亮 | onClick ✅ |
| 4. 视觉反馈 | 点击后 marker 闪烁/高亮，目标页面数据行高亮 | 步骤 3 ✅ |

---

## 三、全项目"暂未实现"标记清单

经全量扫描 `frontend/src/` 和 `backend/`，共发现 **7 处"暂未实现/待接入"标记**：

### 3.1 前端 Marker onClick 预留接口（3 处）

| # | 文件 | 行号 | 内容 | 类型 | 优先级 |
|---|------|------|------|------|--------|
| 1 | `domains/strategy/services/FactorMarkerProvider.ts` | 90 | `onClick?()` 暂未实现，预留接口，Phase 2 实现跳转逻辑 | 预留接口 | P3 |
| 2 | `domains/strategy/services/StrategyMarkerProvider.ts` | 92 | `onClick?()` 暂未实现，预留接口，Phase 2 实现跳转逻辑 | 预留接口 | P3 |
| 3 | `domains/market-data/engine/core/TradeMarkerProvider.ts` | 72 | `onClick?()` 暂未实现，预留接口，Phase 2 实现跳转逻辑 | 预留接口 | P3 |

**影响**：用户点击 K 线上的因子/策略/交易 marker 无响应。

### 3.2 前端 Mock 数据待接入（4 处）

| # | 文件 | 行号 | 内容 | 类型 | 优先级 |
|---|------|------|------|------|--------|
| 4 | `domains/strategy/components/StrategyMonitorPanel.tsx` | 32 | 模拟胜率数据（待后端 strategy.performance 接入后替换） | Mock 数据 | P1 |
| 5 | `shared/components/kline/MarketInsight.tsx` | 21 | 模拟市场摘要数据（待后端 quote.marketSummary 接入后替换） | Mock 数据 | P1 |
| 6 | `shared/components/kline/MarketInsight.tsx` | 31 | 模拟快讯数据（待后端 news.feed 接入后替换） | Mock 数据 | P1 |
| 7 | `domains/market-data/components/FeatureContent.tsx` | 19 | 模拟行情数据（待后端 quote.detail 接入后替换为 React Query） | Mock 数据 | P1 |

**影响**：用户在策略监控/市场洞察/详细行情面板看到的是假数据。详见 [Mock数据接入财联社调研](./Mock数据接入财联社调研.md)。

### 3.3 后端"未实现"标记（2 处，非 bug）

| # | 文件 | 行号 | 内容 | 类型 | 说明 |
|---|------|------|------|------|------|
| 8 | `domains/report/services.py` | 219 | `"未实现盈亏": f"{total_pnl:.2f}"` | 业务术语 | ✅ 非 bug，指"未实现的浮动盈亏"（unrealized PnL） |
| 9 | `infrastructure/market_data/futu_repository.py` | 13 | 注释"旧版残留，未实现，调用即 AttributeError" | 清理说明 | ✅ 非 bug，是代码注释说明已删除的旧方法 |

### 3.4 文档中"待实施"标记（Phase 状态）

| # | 文档 | 内容 | 实际状态 |
|---|------|------|---------|
| 10 | `docs/架构/未来还需开发的功能.md` | Phase 3b ⏳ 待实施 | ✅ 部分已完成（质量引擎 8 类校验器已接入） |
| 11 | `docs/架构/未来还需开发的功能.md` | Phase 4 ⏳ 待实施 | ⏳ 确实待实施 |
| 12 | `docs/架构/未来还需开发的功能.md` §8.1.1 | MetricsCollector 类型不匹配 P1 Bug | ✅ 已修复（用 CacheLevel.L1_MEMORY 枚举） |
| 13 | `docs/架构/未来还需开发的功能.md` §8.1.2 | TA-Lib 手写实现清理 | ⚠️ 设计决策保留 dual 实现（见 TA-Lib 文档更新） |

---

## 四、汇总与建议

### 4.1 真正需要修复的"暂未实现"（按优先级）

| 优先级 | 问题 | 数量 | 建议 |
|--------|------|------|------|
| **P1** | Mock 数据待接入 | 4 处 | 详见 [Mock数据接入财联社调研](./Mock数据接入财联社调研.md)，富途 OpenD 可消除 2.5 处 |
| **P3** | Marker onClick 预留接口 | 3 处 | 基础设施已就绪，实现 onClick 即可（每个 ~10 行代码） |

### 4.2 无需修复的"未实现"（误报）

| 问题 | 说明 |
|------|------|
| `report/services.py` "未实现盈亏" | 业务术语（unrealized PnL），非代码缺陷 |
| `futu_repository.py` 注释 | 代码注释说明已清理的旧方法，非缺陷 |
| 文档 Phase 3b/4 待实施 | 路线图标注，非代码缺陷 |

### 4.3 Marker onClick 实施建议

1. **优先级 P3**：不阻塞日常使用，可放入 Phase 4 优化打磨阶段
2. **实现成本低**：基础设施（ClickManager + MarkerManager）已完整，只需在 3 个 Provider 实现 onClick
3. **建议方案**：URL 驱动跳转（与设计文档一致），每个 Provider ~10 行代码
4. **前置条件**：确认 `/factor` `/strategy` `/portfolio` 路由已注册

---

*调研完成时间：2026-06-24*
*调研基线：ClickManager + MarkerManager 已实现 + 3 个 Provider onClick 空实现*
