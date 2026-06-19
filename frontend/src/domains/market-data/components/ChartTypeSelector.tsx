/**
 * ChartTypeSelector — K 线主图类型切换器
 *
 * 7 种图表类型：K线、线、平均K、空心K、OHLC、面积、分时
 */
import { cn } from '@shared/utils/cn';
import type React from 'react';

import type { ChartTypeVariant } from '../types/ChartTypeVariant';

export interface ChartTypeSelectorProps {
  value: ChartTypeVariant;
  onChange: (value: ChartTypeVariant) => void;
  supportsTimeShare?: boolean;
  className?: string;
}

const CHART_TYPES: ChartTypeVariant[] = [
  'candlestick',
  'line',
  'heikin_ashi',
  'hollow_candle',
  'ohlc_bar',
  'area',
  'timeshare',
];

const LABELS: Record<ChartTypeVariant, string> = {
  candlestick: 'K线',
  line: '线',
  heikin_ashi: '平均K',
  hollow_candle: '空心K',
  ohlc_bar: 'OHLC',
  area: '面积',
  timeshare: '分时',
};

const TITLES: Record<ChartTypeVariant, string> = {
  candlestick: 'Candlestick',
  line: 'Line',
  heikin_ashi: 'Heikin-Ashi',
  hollow_candle: 'Hollow Candle',
  ohlc_bar: 'OHLC Bar',
  area: 'Area',
  timeshare: 'Time Share',
};

export const ChartTypeSelector: React.FC<ChartTypeSelectorProps> = ({
  value,
  onChange,
  supportsTimeShare = true,
  className,
}) => {
  return (
    <div className={cn('flex items-center gap-0.5 rounded bg-deep-space/60 p-0.5', className)}>
      {CHART_TYPES.map((type) => {
        const disabled = type === 'timeshare' && !supportsTimeShare;
        return (
          <button
            key={type}
            type="button"
            disabled={disabled}
            title={TITLES[type]}
            onClick={() => onChange(type)}
            className={cn(
              'h-auto rounded px-1.5 py-0.5 font-mono text-[10px] transition-all',
              value === type
                ? 'bg-quantum-blue/30 text-quantum-blue-light'
                : 'text-text-secondary hover:bg-white/5 hover:text-text-primary',
              disabled && 'cursor-not-allowed opacity-40 hover:bg-transparent hover:text-text-secondary',
            )}
          >
            {LABELS[type]}
          </button>
        );
      })}
    </div>
  );
};

export default ChartTypeSelector;
