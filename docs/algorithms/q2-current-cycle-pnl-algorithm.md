# Q2算法：当前交易周期内盈亏计算

## 问题描述

持仓列表显示 `unrealized_pnl_pct` 异常值（如 `+99.92%`）。需要重新设计算法，根据交易记录计算"当前交易周期内"的盈亏。

## 用户需求

> "需要根据交易记录来算出盈亏。有些股票中途清仓了，后续又买入的。只需算出当前交易周期内的盈亏即可。"

## 关键概念

### 交易周期 (Trading Cycle)

- **定义**：从开始买入某股票（持仓从0变为正数）到清仓（持仓变为0）的时间段
- **当前周期**：最后一个未结束的周期（即当前持仓 > 0 的周期）
- **历史周期**：已经结束的周期（持仓曾经变为0），不计入当前盈亏

### 示例

```
Day 1: 买入 100股 @ $10  → 持仓: 100
Day 5: 买入 50股 @ $12   → 持仓: 150
Day 10: 卖出 150股 @ $15  → 持仓: 0  (周期1结束)
Day 20: 买入 80股 @ $11   → 持仓: 80  (周期2开始)
Day 25: 买入 40股 @ $13   → 持仓: 120

当前周期: 周期2 (Day 20 至今)
当前持仓: 120股
盈亏计算: 基于周期2的买入记录 (80@$11 + 40@$13)
```

## 算法设计

### 输入输出

**输入**:
- `trades: TradeRecord[]` - 某股票的所有交易记录（按日期升序）
- `currentPrice: number` - 当前价格
- `currentQuantity: number` - 当前持仓数量

**输出**:
- `weightedAvgCost: number` - 加权成本价
- `unrealizedPnl: number` - 未实现盈亏金额
- `unrealizedPnlPct: number` - 未实现盈亏百分比

### 算法步骤

1. **模拟交易，追踪当前周期**
   - 初始化: `quantity = 0`, `cycleQ = 0`, `cycleCost = 0`
   - 遍历交易记录（按日期升序）:
     - **买入**: 
       - 如果 `quantity == 0`: 新周期开始，重置 `cycleQ = 0`, `cycleCost = 0`
       - `quantity += trade.quantity`
       - `cycleQ += trade.quantity`
       - `cycleCost += trade.price * trade.quantity`
     - **卖出**:
       - 如果 `cycleQ > 0`: 按比例减少周期成本
         - `avgCost = cycleCost / cycleQ`
         - `cycleCost -= trade.quantity * avgCost`
         - `cycleQ -= trade.quantity`
       - `quantity -= trade.quantity`
       - 如果 `quantity == 0`: 周期结束，重置 `cycleQ = 0`, `cycleCost = 0`

2. **计算加权成本价**
   - 遍历完成后，`cycleQ` 和 `cycleCost` 就是当前周期的状态
   - `weightedAvgCost = cycleQ > 0 ? cycleCost / cycleQ : 0`

3. **计算盈亏**
   - `unrealizedPnl = (currentPrice - weightedAvgCost) * currentQuantity`
   - `unrealizedPnlPct = weightedAvgCost > 0 ? ((currentPrice - weightedAvgCost) / weightedAvgCost) * 100 : 0`

### 边界情况

1. **当前持仓为0**: 返回 `pnl = 0`, `pnlPct = 0`
2. **无交易记录**: 返回 `pnl = 0`, `pnlPct = 0`
3. **只有买入记录**: `cycleQ` 等于总买入量，`cycleCost` 等于总买入金额
4. **交易记录中卖出超过买入** (数据异常): 按 `cycleQ = max(0, cycleQ - sellQ)` 处理

## 实现位置

- **前端工具函数**: `src/utils/formatters.ts` - `calculateCurrentCyclePnl()`
- **调用位置**: 
  - `HoldingCard.tsx` - 显示持仓盈亏
  - `TradePanel.tsx` - 交易记录统计

## 测试案例

### Case 1: 简单买入持有
```
交易:
- Day 1: 买入 100@$10

当前价格: $12
预期:
- weightedAvgCost = $10
- unrealizedPnl = (12-10) * 100 = $200
- unrealizedPnlPct = (12-10)/10 * 100 = 20%
```

### Case 2: 分批买入
```
交易:
- Day 1: 买入 100@$10
- Day 5: 买入 50@$12

当前价格: $13
预期:
- weightedAvgCost = (100*10 + 50*12) / 150 = $10.67
- unrealizedPnl = (13-10.67) * 150 = $349.5
- unrealizedPnlPct = (13-10.67)/10.67 * 100 = 21.8%
```

### Case 3: 清仓后重新买入（关键案例）
```
交易:
- Day 1: 买入 100@$10
- Day 10: 卖出 100@$15 (清仓)
- Day 20: 买入 80@$11

当前价格: $12
预期: (只计算Day20开始的周期)
- weightedAvgCost = $11
- unrealizedPnl = (12-11) * 80 = $80
- unrealizedPnlPct = (12-11)/11 * 100 = 9.09%
```

### Case 4: 部分卖出
```
交易:
- Day 1: 买入 100@$10
- Day 5: 买入 50@$12
- Day 10: 卖出 50@$15

当前价格: $14
预期:
- cycleQ = 100 (剩余)
- cycleCost = (100*10 + 50*12) - 50*(1600/150) = 1600 - 533.33 = 1066.67
- weightedAvgCost = 1066.67 / 100 = $10.67
- unrealizedPnl = (14-10.67) * 100 = $333
- unrealizedPnlPct = (14-10.67)/10.67 * 100 = 31.2%
```

## 注意事项

1. **性能**: 需要加载某股票的所有历史交易记录，数据量大时可能影响性能。建议：
   - 后端提供API支持（如 `/api/trades/by_stock/:code` 返回该股票所有交易）
   - 前端缓存已计算的加权成本价

2. **数据一致性**: 假设交易记录中 `quantity` 和方向是正确的（卖出量不超过持仓量）

3. **精度**: 使用 `number` 类型，可能出现浮点数精度问题。建议关键计算使用 `Decimal.js` 或类似库。

## 后续优化

1. **后端计算**: 最优方案是后端在 `/api/trades/holdings` 接口中直接返回正确的 `unrealized_pnl_pct`
2. **前端缓存**: 缓存每个股票的加权成本价，避免重复计算
3. **实时更新**: 当交易记录变更时，自动重新计算

---

**文档版本**: v1.0  
**创建日期**: 2025-01-18  
**作者**: Alex (工程师)
