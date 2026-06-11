# 产品需求文档 (PRD) - K线图联动改进

## 1. 项目信息

- **Language**: 中文
- **Programming Language**: React 18 + TypeScript + Vite + Lightweight Charts v5
- **Project Name**: kline_sync_improvement
- **原始需求复述**:
  - 分钟级别K线数据（1分、5分、15分、30分、60分）及周线、月线数据在前端不显示，只有日线数据正常
  - 主图与副图之间需要实现联动缩放功能
  - 主图与副图之间需要实现联动十字光标功能

## 2. 产品定义

### Product Goals

1. **数据完整性**: 确保所有K线周期（1分至月线）的数据都能正确显示在图表上，消除数据展示盲区
2. **交互一致性**: 实现主副图之间的联动交互（缩放、十字光标），提升用户分析体验的连贯性
3. **系统稳定性**: 在修复问题的同时，确保现有日线功能不受影响，保持系统稳定运行

### User Stories

1. **As a 股票分析师**, I want 查看1分钟级别的K线数据, so that 我能进行短线交易分析和决策
2. **As a 技术分析者**, I want 缩放主图时副图同步缩放, so that 我能保持主副图数据的时间轴对齐，便于对比分析
3. **As a 交易员**, I want 鼠标在副图上移动时主图显示对应十字光标, so that 我能快速定位同一时间点在不同图表上的数据
4. **As a 普通用户**, I want 所有K线周期都能正常显示, so that 我能灵活切换不同时间周期进行行情分析
5. **As a 高级用户**, I want 主副图联动操作流畅无延迟, so that 我能获得专业级的图表分析体验

## 3. 技术规范

### Requirements Pool

#### P0 (Must Have) - 核心功能修复

1. **修复分钟数据不显示问题**
   - 后端 `_normalize_kline_records` 函数需要统一时间格式处理
   - 前端 adapter 需要正确转换时间格式以适配 lightweight-charts v5
   - 验证所有周期（1分、5分、15分、30分、60分、日线、周线、月线）数据都能正常显示
   - **验收标准**: 所有周期K线数据都能在图表上正确渲染，无"加载异常"提示

2. **实现主副图联动缩放**
   - 修改 `CanvasSyncManager` 类，增强跨面板缩放同步逻辑
   - 确保 `SubChart.tsx` 的 `IndicatorSubPanel` 在数据变化时不再销毁重建 chart（避免失去同步状态）
   - 主图缩放时，所有副图跟随缩放；副图缩放时，主图跟随缩放
   - **验收标准**: 缩放任一图表，所有关联图表的时间轴保持同步，数据显示对齐

#### P1 (Should Have) - 核心交互优化

3. **实现主副图联动十字光标**
   - 修改 `CanvasSyncManager.crosshairHandler`，实现"只同步时间，各图独立计算价格"的逻辑
   - 从副图同步 crosshair 到主图时，不使用副图的 price 值，只使用 time 值
   - 主图 crosshair 移动时，副图显示对应时间的 crosshair
   - **验收标准**: 鼠标在任一图表上移动，所有图表的十字光标都显示在同一时间点上，价格各自独立计算

4. **优化 SubChart 组件生命周期**
   - 避免 `IndicatorSubPanel` 频繁销毁重建 chart 实例
   - 考虑使用 React key 或 ref 优化组件更新逻辑
   - **验收标准**: 切换指标或数据更新时，chart 实例保持稳定，不出现闪烁或重新加载

#### P2 (Nice to Have) - 体验增强

5. **添加加载状态优化**
   - 数据加载时显示友好的加载提示
   - 错误状态下提供清晰的错误信息和重试按钮
   - **验收标准**: 用户能清晰了解当前加载状态，遇到错误时能快速恢复

6. **性能优化**
   - 大量数据场景下（如1分钟数据1000条），图表渲染性能优化
   - 考虑数据分页或虚拟滚动方案
   - **验收标准**: 1000条数据渲染时间 < 500ms，操作流畅无卡顿

### UI Design Draft

#### 布局结构

```
┌─────────────────────────────────────────────────┐
│  主图区域 (KLineChart)                          │
│  - K线/Candlestick 图表                         │
│  - 时间轴 (底部)                                │
│  - 价格轴 (右侧)                                │
│  - 十字光标 (横虚线+竖虚线)                     │
└─────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────┐
│  副图区域 1 (SubChart - MACD)                   │
│  - 指标图表                                     │
│  - 时间轴 (底部，与主图联动)                     │
│  - 指标值轴 (右侧)                              │
│  - 十字光标 (横虚线+竖虚线，与主图联动)         │
└─────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────┐
│  副图区域 2 (SubChart - Volume)                 │
│  - 成交量柱状图                                 │
│  - 时间轴 (底部，与主图联动)                     │
│  - 成交量轴 (右侧)                              │
│  - 十字光标 (横虚线+竖虚线，与主图联动)         │
└─────────────────────────────────────────────────┘
```

#### 交互要点

1. **缩放联动**:
   - 用户在主图区域滚动鼠标滚轮 → 主图缩放 + 所有副图同步缩放
   - 用户在副图区域滚动鼠标滚轮 → 副图缩放 + 主图同步缩放
   - 缩放比例基于时间轴范围，确保所有图表显示相同的时间范围

2. **十字光标联动**:
   - 用户鼠标移入主图 → 主图显示十字光标 + 所有副图显示对应时间的十字光标
   - 用户鼠标移入副图 → 副图显示十字光标 + 主图显示对应时间的十字光标
   - 十字光标只在时间维度同步，价格维度各自独立（主图显示股价，副图显示指标值）

3. **数据加载状态**:
   - 加载中: 图表区域显示 "加载中..." 提示
   - 加载失败: 图表区域显示 "数据加载失败，请重试" + 重试按钮
   - 数据为空: 图表区域显示 "暂无数据"

### Open Questions

1. **时间格式问题**:
   - 后端 `_normalize_kline_records` 对分钟数据保留 `YYYY-MM-DDTHH:MM:SS` 格式，lightweight-charts v5 是否支持这种格式？
   - 是否需要将时间转换为 Unix 时间戳（秒级）传递给前端？
   - **建议方案**: 前端 adapter 将 `time_key` 转换为 Unix 时间戳（秒级），因为 lightweight-charts v5 推荐使用 `UTCTimestamp` 类型

2. **SubChart 销毁重建问题**:
   - `IndicatorSubPanel` 每次数据变化都销毁重建 chart，是因为依赖项设计问题还是有意为之？
   - 重建 chart 是否会丢失用户的交互状态（如缩放级别、crosshair 位置）？
   - **建议方案**: 使用 `useMemo` 或 `useRef` 保持 chart 实例，只在必要时（如容器尺寸变化）才重建

3. **Crosshair 同步逻辑**:
   - 当前 `CanvasSyncManager.crosshairHandler` 从副图同步到主图时使用了副图的 price 值，导致量级不匹配
   - 是否应该完全忽略 price 值，只同步 time 值？
   - **建议方案**: 修改 `crosshairHandler`，同步时只传递 `time` 参数，不传递 `price` 参数，让各图表独立计算 price

4. **性能考量**:
   - 1分钟数据可能有数千条，一次性加载是否会导致性能问题？
   - 是否需要实现数据分页或懒加载机制？
   - **建议方案**: 先实现基础功能，如果性能有问题再优化。lightweight-charts 本身支持大数据量渲染

5. **多副图同步**:
   - 如果有多个副图（如 MACD、Volume、KDJ），是否所有副图都要互相联动？
   - 还是只与主图联动，副图之间不联动？
   - **建议方案**: 所有图表（主图+所有副图）都互相联动，确保时间轴完全对齐

## 4. 技术实现建议

### 4.1 修复分钟数据不显示

**问题根因**: 后端返回的时间格式与 lightweight-charts 期望的格式不匹配

**解决方案**:
1. 后端: 保持现有逻辑，`_normalize_kline_records` 返回 `YYYY-MM-DDTHH:MM:SS` 格式
2. 前端: 在 `KLineChart.tsx` 的 adapter 层中，将 `time_key` 转换为 Unix 时间戳

```typescript
// 示例代码片段
const adaptKlineData = (rawData: any[]) => {
  return rawData.map(d => ({
    time: Math.floor(new Date(d.time_key).getTime() / 1000), // 转换为秒级时间戳
    open: d.open,
    high: d.high,
    low: d.low,
    close: d.close,
    volume: d.volume
  }));
};
```

### 4.2 实现主副图联动缩放

**问题根因**: `SubChart.tsx` 的 `IndicatorSubPanel` 每次数据变化都销毁重建 chart，导致失去同步状态

**解决方案**:
1. 修改 `SubChart.tsx`，使用 `useRef` 保持 chart 实例，避免频繁重建
2. 修改 `CanvasSyncManager`，增强 `timeRangeChangeHandler` 逻辑，确保时间轴同步

```typescript
// CanvasSyncManager 核心逻辑
class CanvasSyncManager {
  private charts: Map<string, IChartApi> = new Map();
  
  // 注册图表
  registerChart(id: string, chart: IChartApi) {
    this.charts.set(id, chart);
    // 监听时间范围变化
    chart.timeScale().subscribeVisibleTimeRangeChange((range) => {
      this.syncTimeRange(id, range);
    });
  }
  
  // 同步时间范围
  private syncTimeRange(sourceId: string, range: TimeRange | null) {
    if (!range) return;
    this.charts.forEach((chart, id) => {
      if (id !== sourceId) {
        chart.timeScale().setVisibleTimeRange(range);
      }
    });
  }
}
```

### 4.3 实现主副图联动十字光标

**问题根因**: `crosshairHandler` 同步时使用了副图的 price 值（如 MACD 值）设置到主图的 stock series 上

**解决方案**:
修改 `CanvasSyncManager.crosshairHandler`，只同步 time，不同步 price

```typescript
// CanvasSyncManager 核心逻辑
class CanvasSyncManager {
  // 同步十字光标
  syncCrosshair(sourceId: string, param: MouseEventParams) {
    const { time, seriesData } = param;
    
    this.charts.forEach((chart, id) => {
      if (id !== sourceId) {
        // 只同步时间，不同步价格
        // 让各图表独立计算价格位置
        chart.setCrosshairPosition(time, undefined, undefined);
      }
    });
  }
}
```

**注意**: lightweight-charts v5 的 API 可能有所变化，需要查阅最新文档确认 `setCrosshairPosition` 的正确用法

## 5. 测试计划

### 5.1 功能测试

1. **数据展示测试**:
   - 测试所有周期（1分、5分、15分、30分、60分、日线、周线、月线）数据都能正常显示
   - 测试切换周期后数据正确更新
   - 测试数据加载失败时的错误处理

2. **联动缩放测试**:
   - 测试主图缩放，副图是否同步
   - 测试副图缩放，主图是否同步
   - 测试多个副图场景下的联动
   - 测试缩放后时间轴是否对齐

3. **联动十字光标测试**:
   - 测试主图移动鼠标，副图是否显示对应十字光标
   - 测试副图移动鼠标，主图是否显示对应十字光标
   - 测试十字光标价格是否独立计算（主图显示股价，副图显示指标值）

### 5.2 性能测试

1. **大数据量测试**:
   - 测试1分钟数据1000条的渲染性能
   - 测试切换周期时的加载速度
   - 测试缩放操作的流畅度

2. **内存泄漏测试**:
   - 测试频繁切换周期是否导致内存泄漏
   - 测试 SubChart 组件销毁重建是否释放资源

## 6. 上线计划

### Phase 1: 修复分钟数据不显示 (P0)
- 修改前端 adapter 时间格式转换逻辑
- 验证所有周期数据正常显示
- **预计时间**: 1-2天

### Phase 2: 实现联动缩放 (P0)
- 修改 SubChart 组件，避免频繁重建 chart
- 增强 CanvasSyncManager 缩放同步逻辑
- **预计时间**: 2-3天

### Phase 3: 实现联动十字光标 (P1)
- 修改 CanvasSyncManager crosshairHandler 逻辑
- 验证十字光标联动效果
- **预计时间**: 1-2天

### Phase 4: 优化与测试 (P2)
- 性能优化
- 全面测试
- 文档更新
- **预计时间**: 2-3天

**总计**: 6-10个工作日

## 7. 风险评估

| 风险 | 影响 | 应对措施 |
|------|------|----------|
| lightweight-charts v5 API 变化 | 高 | 查阅最新文档，必要时升级库版本 |
| 大量数据导致性能问题 | 中 | 实现虚拟滚动或数据分页 |
| 联动逻辑复杂度高，引入新bug | 中 | 充分测试，分阶段上线 |
| 现有功能受影响 | 高 | 保持向后兼容，回归测试 |

## 8. 成功指标

1. **功能完整性**: 所有K线周期数据都能正常显示（覆盖率100%）
2. **交互流畅性**: 主副图联动延迟 < 100ms，用户无感知
3. **稳定性**: 7天无重大bug，错误处理完善
4. **性能**: 1000条数据渲染时间 < 500ms，缩放操作流畅

---

**文档版本**: v1.0  
**创建日期**: 2025-01-XX  
**创建人**: 许清楚 (Xu) - 产品经理  
**审核人**: 待定  
**下次评审**: 待定
