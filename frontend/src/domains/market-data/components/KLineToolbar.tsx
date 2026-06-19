/**
 * KLineToolbar — K 线工具栏（指标/周期/工具）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.2 K线工具栏
 *
 * 一行排列（h:auto, py:6px）：
 *   - 主指标：MA ▼ / MACD / RSI / KDJ / ATR
 *   - 图表类型切换器
 *   - 工具：画线 ▼
 *   - 周期：日K ▼
 *   - 其他：⚙️
 */

import { cn } from '@shared/utils/cn';
import { Settings } from 'lucide-react';
import type React from 'react';
import { useMemo, useState } from 'react';

import { MarketRegistry } from '../markets/MarketRegistry';
import { type IndicatorType, useKLineDataStore } from '../store/useKLineDataStore';
import { KLINE_PERIOD_OPTIONS } from '../types/KLinePeriod';
import { ChartTypeSelector } from './ChartTypeSelector';
import { KLineSettingsPanel } from './KLineSettingsPanel';

export interface KLineToolbarProps {
  className?: string;
}

const INDICATOR_BUTTONS: { type: IndicatorType; label: string }[] = [
  { type: 'MA', label: 'MA' },
  { type: 'MACD', label: 'MACD' },
  { type: 'RSI', label: 'RSI' },
  { type: 'KDJ', label: 'KDJ' },
  { type: 'BOLL', label: 'BOLL' },
  { type: 'SAR', label: 'SAR' },
  { type: 'VWAP', label: 'VWAP' },
  { type: 'ATR', label: 'ATR' },
];

export const KLineToolbar: React.FC<KLineToolbarProps> = ({ className }) => {
  const indicators = useKLineDataStore((s) => s.indicators);
  const toggleIndicator = useKLineDataStore((s) => s.toggleIndicator);
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
  const setCurrentPeriod = useKLineDataStore((s) => s.setCurrentPeriod);
  const chartType = useKLineDataStore((s) => s.chartType);
  const setChartType = useKLineDataStore((s) => s.setChartType);
  const currentSymbol = useKLineDataStore((s) => s.currentSymbol);
  const [showPeriodMenu, setShowPeriodMenu] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const currentPeriodLabel = KLINE_PERIOD_OPTIONS.find((p) => p.value === currentPeriod)?.label ?? '日';
  const supportsTimeShare = useMemo(
    () => MarketRegistry.resolve(currentSymbol).supportsTimeShare,
    [currentSymbol],
  );

  return (
    <div className={cn('flex h-auto flex-wrap items-center gap-1', className)}>
      {/* 指标按钮组 */}
      <div className="flex items-center gap-0.5 rounded bg-deep-space/60 p-0.5">
        {INDICATOR_BUTTONS.map((btn) => {
          const enabled = indicators.find((i) => i.type === btn.type)?.enabled ?? false;
          return (
            <button
              key={btn.type}
              type="button"
              onClick={() => toggleIndicator(btn.type)}
              className={cn(
                'h-auto rounded px-1.5 py-0.5 font-mono text-[10px] transition-all',
                enabled
                  ? 'bg-quantum-blue/30 text-quantum-blue-light'
                  : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
              )}
            >
              {btn.label}
            </button>
          );
        })}
      </div>

      {/* 图表类型切换 */}
      <ChartTypeSelector
        value={chartType}
        onChange={setChartType}
        supportsTimeShare={supportsTimeShare}
      />

      {/* 周期选择 */}
      <div className="relative">
        <button
          type="button"
          onClick={() => setShowPeriodMenu(!showPeriodMenu)}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-0.5 font-mono text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        >
          <span>{currentPeriodLabel}</span>
          <span className="text-[8px]">▼</span>
        </button>
        {showPeriodMenu && (
          <div className="absolute left-0 top-full z-20 mt-1 flex flex-col gap-0.5 rounded border border-border bg-deep-space-2 p-1 shadow-lg">
            {KLINE_PERIOD_OPTIONS.map((p) => (
              <button
                key={p.value}
                type="button"
                onClick={() => {
                  setCurrentPeriod(p.value);
                  setShowPeriodMenu(false);
                }}
                className={cn(
                  'h-auto rounded px-2 py-0.5 text-left font-mono text-[10px] transition-colors hover:bg-white/5',
                  currentPeriod === p.value ? 'text-quantum-blue-light' : 'text-text-secondary',
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* 工具按钮 */}
      <button
        type="button"
        className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-0.5 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        title="画线工具"
      >
        画线
      </button>

      {/* 设置按钮 */}
      <button
        type="button"
        onClick={() => setSettingsOpen(true)}
        className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-0.5 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        title="K 线设置"
      >
        <Settings className="h-3 w-3" />
        <span>设置</span>
      </button>

      <KLineSettingsPanel open={settingsOpen} onOpenChange={setSettingsOpen} />
    </div>
  );
};

export default KLineToolbar