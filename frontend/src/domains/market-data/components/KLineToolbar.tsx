/**
 * KLineToolbar — K 线工具栏（两行布局）
 *
 * 左侧：指标按钮组（两行）
 *   第一行（8个常用）：MA, MACD, RSI, KDJ, BOLL, SAR, VWAP, ATR
 *   第二行（11个扩展）：EMA, ENE, EXPMA, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC
 *
 * 中间：分隔线
 *
 * 右侧：周期按钮组 + 设置按钮（垂直居中，space-between）
 *
 * 响应式：超窄屏时指标区可横向滚动
 *
 * 设计来源：docs/K线中枢.md §3.11 指标工具栏两行布局设计
 *
 * 性能优化（v3.1）：
 *   - 每个 IndicatorButton 内部细粒度订阅 store，只订阅自己的 enabled 状态
 *   - toggle 一个指标时，只有该按钮重渲染，其他 18 个按钮不受影响
 *   - 周期按钮同样细粒度订阅，减少重渲染
 */

import { cn } from '@shared/utils/cn';
import { Settings } from 'lucide-react';
import { Fragment, memo, useCallback, useState } from 'react';

import type { IndicatorType } from '../store/useKLineDataStore';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { KLINE_PERIOD_OPTIONS, type KLinePeriod } from '../types/KLinePeriod';
import { KLineSettingsPanel } from './KLineSettingsPanel';

export interface KLineToolbarProps {
  className?: string;
}

// ── 第一行：常用高频指标（8个 = 现有保留） ──
const INDICATOR_ROW_1: { type: IndicatorType; label: string }[] = [
  { type: 'MA', label: 'MA' },
  { type: 'MACD', label: 'MACD' },
  { type: 'RSI', label: 'RSI' },
  { type: 'KDJ', label: 'KDJ' },
  { type: 'BOLL', label: 'BOLL' },
  { type: 'SAR', label: 'SAR' },
  { type: 'VWAP', label: 'VWAP' },
  { type: 'ATR', label: 'ATR' },
];

// ── 第二行：扩展指标（11个 = 新增） ──
const INDICATOR_ROW_2: { type: IndicatorType; label: string }[] = [
  { type: 'EMA', label: 'EMA' },
  { type: 'ENE', label: 'ENE' },
  { type: 'EXPMA', label: 'EXPMA' },
  { type: 'OBV', label: 'OBV' },
  { type: 'WR', label: 'WR' },
  { type: 'CCI', label: 'CCI' },
  { type: 'DMI', label: 'DMI' },
  { type: 'BIAS', label: 'BIAS' },
  { type: 'TRIX', label: 'TRIX' },
  { type: 'DMA', label: 'DMA' },
  { type: 'ROC', label: 'ROC' },
];

// ── 子组件：单个指标按钮（内部订阅 store，细粒度更新） ──
/**
 * 单个指标按钮。
 * 内部订阅自己的 enabled 状态，避免父组件重渲染时所有按钮一起重渲染。
 * toggle 一个指标时，只有该按钮重渲染。
 */
const IndicatorButton: React.FC<{ type: IndicatorType; label: string }> = memo(
  function IndicatorButton({ type, label }) {
    // 细粒度订阅：只订阅该指标的 enabled 状态
    const enabled = useKLineDataStore(
      (s) => s.indicators.find((i) => i.type === type)?.enabled ?? false,
    );
    const toggleIndicator = useKLineDataStore((s) => s.toggleIndicator);

    const handleClick = useCallback(() => {
      // 清除该指标的上一个定时器，确保快速连点只生效最后一次
      const existingTimer = indicatorDebounceTimers.get(type);
      if (existingTimer) {
        clearTimeout(existingTimer);
      }
      const timer = setTimeout(() => {
        toggleIndicator(type);
        indicatorDebounceTimers.delete(type);
      }, INDICATOR_DEBOUNCE_MS);
      indicatorDebounceTimers.set(type, timer);
    }, [type, toggleIndicator]);

    return (
      <button
        type="button"
        onClick={handleClick}
        className={cn(
          'h-auto rounded px-1.5 py-0.5 font-mono text-[10px] transition-all whitespace-nowrap',
          enabled
            ? 'bg-accent/20 text-accent'
            : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
        )}
        title={type}
      >
        {label}
      </button>
    );
  },
);

// 周期切换防抖定时器（模块级，所有 PeriodButton 共享同一 timer）
// 120ms 内的连续点击只生效最后一次，避免快速切换时的多次无效渲染
let periodDebounceTimer: ReturnType<typeof setTimeout> | null = null;
const PERIOD_DEBOUNCE_MS = 120;

// 指标切换防抖定时器（模块级，每个指标独立 timer）
// 120ms 内同一指标的连续点击只生效最后一次，避免双击导致 toggle 后立即 toggle 回来
// 不同指标之间互不影响（多选场景）
const indicatorDebounceTimers = new Map<IndicatorType, ReturnType<typeof setTimeout>>();
const INDICATOR_DEBOUNCE_MS = 120;

// ── 子组件：单个周期按钮（内部订阅 store） ──
const PeriodButton: React.FC<{ value: KLinePeriod; label: string }> = memo(
  function PeriodButton({ value, label }) {
    const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
    const setCurrentPeriod = useKLineDataStore((s) => s.setCurrentPeriod);
    const active = currentPeriod === value;

    const handleClick = useCallback(() => {
      // 相同周期不触发
      if (currentPeriod === value) return;
      // 清除上一个定时器，确保快速连点只生效最后一次
      if (periodDebounceTimer) {
        clearTimeout(periodDebounceTimer);
      }
      periodDebounceTimer = setTimeout(() => {
        setCurrentPeriod(value);
        periodDebounceTimer = null;
      }, PERIOD_DEBOUNCE_MS);
    }, [value, currentPeriod, setCurrentPeriod]);

    return (
      <button
        type="button"
        role="tab"
        aria-selected={active}
        onClick={handleClick}
        className={cn(
          'h-auto min-w-[28px] shrink-0 px-[7px] py-[3px] text-center font-mono text-[10px] transition-colors',
          active
            ? 'bg-accent font-semibold text-bg-base' // V5：激活态金色填充+深色字
            : 'text-text-tertiary hover:bg-white/5 hover:text-text-primary',
        )}
      >
        {label}
      </button>
    );
  },
);

export const KLineToolbar: React.FC<KLineToolbarProps> = ({ className }) => {
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <div className={cn('flex h-auto items-stretch gap-1', className)}>
      {/* ── 左侧：指标按钮组（两行，可横向滚动） ── */}
      <div className="flex flex-col gap-0.5 overflow-x-auto rounded bg-deep-space/60 p-1">
        {/* 第一行：常用指标 */}
        <div className="flex items-center gap-0.5">
          {INDICATOR_ROW_1.map((btn) => (
            <IndicatorButton key={btn.type} type={btn.type} label={btn.label} />
          ))}
        </div>
        {/* 第二行：扩展指标 */}
        <div className="flex items-center gap-0.5">
          {INDICATOR_ROW_2.map((btn) => (
            <IndicatorButton key={btn.type} type={btn.type} label={btn.label} />
          ))}
        </div>
      </div>

      {/* ── 中间分隔线 ── */}
      <div className="mx-0.5 h-auto w-px self-stretch bg-border/60" />

      {/* ── 右侧：周期 + 设置（垂直居中，两端对齐） ── */}
      <div className="flex min-w-0 flex-1 items-center justify-between gap-1">
        {/* 周期按钮组（V5：有边框包裹，分时和1分之间有竖线分隔） */}
        <div
          className="flex items-center gap-0 overflow-x-auto rounded-sm border border-border/60 p-[1px]"
          role="tablist"
          aria-label="K线周期"
        >
          {KLINE_PERIOD_OPTIONS.map((p, i) => (
            <Fragment key={p.value}>
              {/* V5参考：分时按钮后面加分隔线 */}
              {i === 1 && <div className="mx-0.5 h-3 w-px bg-border/60" />}
              <PeriodButton value={p.value} label={p.label} />
            </Fragment>
          ))}
        </div>

        {/* 设置按钮 */}
        <button
          type="button"
          onClick={() => setSettingsOpen(true)}
          className="flex h-auto shrink-0 items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-0.5 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
          title="K 线设置（K线类型/复权/显示样式）"
        >
          <Settings className="h-3 w-3" />
          <span>设置</span>
        </button>
      </div>

      <KLineSettingsPanel open={settingsOpen} onOpenChange={setSettingsOpen} />
    </div>
  );
};

export default KLineToolbar;
