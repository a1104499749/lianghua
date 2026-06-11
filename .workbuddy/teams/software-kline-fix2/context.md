# K线图表专业化修复 - 项目上下文

## 用户反馈的问题（2026-06-11）

1. **主副图光标不同步** - 鼠标在主图移动，副图不显示crosshair；鼠标在副图移动，主图不显示crosshair
2. **副图依然可以单独拖动** - 副图时间轴可以独立缩放/移动
3. **十字光标处不显示指标信息** - 应该显示MA5/MA10/MA20等数值
4. **不显示当前时间轴内最高最低价** - 信息栏应该显示"视高"和"视低"
5. **鼠标移动时信息栏不实时更新** - OHLCVBar应该随鼠标移动更新
6. **切换股票/周期时视图刷新异常** - 从1分钟切到日线后显示不正常

## 预判的问题根源

### 问题1 & 2: 副图可拖动 + 光标不同步

**副图可拖动的可能原因**：
- `handleScroll: false, handleScale: false` 可能只禁用图表主体的交互，但 `timeScale` 的交互独立
- 需要在 `timeScale` 级别也禁用交互，或通过同步强制覆盖

**光标不同步的可能原因**：
- `crosshairHandler` 中 `param.time === undefined` 时清除所有图表crosshair，但鼠标在数据点之间时 `param.time` 也是 `undefined`
- 应该只在真正 mouseLeave 时清除，或者干脆不清除（保持上一个位置）

### 问题3: 指标信息不显示

**可能原因**：
- `overlayLines` 数据中的 `time_key` 格式与K线数据 `time_key` 格式不匹配
- `useIndicatorCalculation` hook 返回的 `overlayLines` 可能为空或格式不对

### 问题4: 不显示视高视低

**可能原因**：
- `visibleRangeRef.current` 更新了，但 `onCrosshairUpdate` 没被调用
- `OHLCVBar` 读取的 `crosshairData.visibleRange` 可能为空

### 问题5: 信息栏不实时更新

**可能原因**：
- `onCrosshairUpdate` 回调可能没被正确触发
- 或者 `crosshairData` 状态没被正确设置

### 问题6: 切换周期刷新异常

**可能原因**：
- 切换周期时 chart 没被正确清理和重建
- 或者数据更新时 series 没正确更新

## 关键文件清单

- `src/features/kline/SubChart.tsx` - 副图组件，handleScroll/handleScale 配置
- `src/features/kline/core/CanvasSyncManager.ts` - 跨图表同步管理器
- `src/features/kline/KLineChart.tsx` - 主图组件，crosshair 处理
- `src/features/kline/KLineView.tsx` - K线视图容器
- `src/features/kline/components/OHLCVBar.tsx` - 信息栏组件
- `src/features/kline/components/CrosshairTooltip.tsx` - 十字光标提示
- `src/features/kline/useIndicatorCalculation.ts` - 指标计算 hook

## 等待架构师分析

架构师（高见远）正在深入分析以上问题，将输出：
1. 每个问题的根源分析
2. 详细修复方案
3. 任务分解列表
