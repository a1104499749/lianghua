/**
 * KLineToolbar — K 线工具栏
 *
 * 一行排列：
 *   - 副图指标：MA / MACD / RSI / KDJ / BOLL / SAR / VWAP / ATR
 *   - 周期按钮组（平铺直出，点击瞬切）：1分 / 3分 / 5分 / 15分 / 30分 / 60分 / 日 / 周 / 月 / 季 / 年
 *   - 工具：设置（K线类型/复权/网格/成交量 等全部收纳）
 *
 * 设计原则：
 *   - 周期是高频切换，必须瞬时可达，废除下拉菜单
 *   - K线类型（K线/线/平均K/空心K/OHLC/面积/分时）属低频/视觉偏好，折叠到设置面板
 *   - 不写妥协代码：不保留旧"周期"下拉、不在 toolbar 与 settings 中并存重复控件
 */

import { Settings } from 'lucide-react';
import type React from 'react';
import { useState } from 'react';

import { cn } from '@shared/utils/cn';

import { useKLineDataStore } from '../store/useKLineDataStore';
import { KLINE_PERIOD_OPTIONS } from '../types/KLinePeriod';
import { KLineSettingsPanel } from './KLineSettingsPanel';

export interface KLineToolbarProps {
  className?: string;
}

const INDICATOR_BUTTONS = [
  { type: 'MA', label: 'MA' },
  { type: 'MACD', label: 'MACD' },
  { type: 'RSI', label: 'RSI' },
  { type: 'KDJ', label: 'KDJ' },
  { type: 'BOLL', label: 'BOLL' },
  { type: 'SAR', label: 'SAR' },
  { type: 'VWAP', label: 'VWAP' },
  { type: 'ATR', label: 'ATR' },
] as const;

export const KLineToolbar: React.FC<KLineToolbarProps> = ({ className }) => {
  const indicators = useKLineDataStore((s) => s.indicators);
  const toggleIndicator = useKLineDataStore((s) => s.toggleIndicator);
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
  const setCurrentPeriod = useKLineDataStore((s) => s.setCurrentPeriod);
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <div className={cn('flex h-auto flex-wrap items-center gap-1', className)}>
      {/* 副图指标 */}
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

      {/* 分隔 */}
      <div className="mx-0.5 h-3 w-px bg-border/60" />

      {/* K 线周期：平铺按钮组（瞬切） */}
      <div
        className="flex items-center gap-0.5 rounded bg-deep-space/60 p-0.5"
        role="tablist"
        aria-label="K线周期"
      >
        {KLINE_PERIOD_OPTIONS.map((p) => {
          const active = currentPeriod === p.value;
          return (
            <button
              key={p.value}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setCurrentPeriod(p.value)}
              className={cn(
                'h-auto min-w-[28px] rounded px-1.5 py-0.5 text-center font-mono text-[10px] transition-all',
                active
                  ? 'bg-quantum-blue/30 text-quantum-blue-light shadow-[inset_0_0_0_1px_rgba(96,165,250,0.4)]'
                  : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
              )}
            >
              {p.label}
            </button>
          );
        })}
      </div>

      {/* 分隔 */}
      <div className="mx-0.5 h-3 w-px bg-border/60" />

      {/* 设置：K线类型/复权/网格/成交量 等低频选项 */}
      <button
        type="button"
        onClick={() => setSettingsOpen(true)}
        className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/60 px-2 py-0.5 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        title="K 线设置（K线类型/复权/显示样式）"
      >
        <Settings className="h-3 w-3" />
        <span>设置</span>
      </button>

      <KLineSettingsPanel open={settingsOpen} onOpenChange={setSettingsOpen} />
    </div>
  );
};

export default KLineToolbar;
