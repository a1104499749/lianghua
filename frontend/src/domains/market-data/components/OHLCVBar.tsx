/**
 * OHLCVBar — K 线 OHLCV 快速信息条
 *
 * 默认展示最新快照；十字光标悬停时展示 crosshair 所在 K 线的 OHLCV。
 * 涨跌色依据 A 股习惯（红涨绿跌），通过 color-up / color-down 控制。
 */
import { cn } from '@shared/utils/cn';
import type React from 'react';

import type { CrosshairUpdate, OverlayValue } from '../engine/types';

export interface OHLCVSnapshot {
  time?: string | number | null;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  /** 用于计算涨跌的基准价（如前收盘价） */
  prevClose?: number;
}

export interface OHLCVBarProps {
  snapshot: OHLCVSnapshot | null;
  crosshairData: CrosshairUpdate | null;
  className?: string;
}

const formatPrice = (value?: number | null): string => {
  if (value == null || Number.isNaN(value)) return '—';
  return value.toFixed(2);
};

const formatVolume = (value?: number | null): string => {
  if (value == null || Number.isNaN(value)) return '—';
  if (value >= 100_000_000) return `${(value / 100_000_000).toFixed(2)}亿`;
  if (value >= 10_000) return `${(value / 10_000).toFixed(2)}万`;
  return value.toLocaleString();
};

export const OHLCVBar: React.FC<OHLCVBarProps> = ({ snapshot, crosshairData, className }) => {
  const hasCrosshairOHLC =
    crosshairData &&
    (crosshairData.open != null ||
      crosshairData.high != null ||
      crosshairData.low != null ||
      crosshairData.close != null);
  const crosshair = hasCrosshairOHLC ? crosshairData : null;

  const open = crosshair?.open ?? snapshot?.open;
  const high = crosshair?.high ?? snapshot?.high;
  const low = crosshair?.low ?? snapshot?.low;
  const close = crosshair?.close ?? snapshot?.close;
  const volume = crosshair?.volume ?? snapshot?.volume;
  const overlays = crosshair?.overlayValues ?? [];

  if (open == null || high == null || low == null || close == null) {
    return (
      <div
        className={cn(
          'flex h-6 items-center gap-3 rounded border border-border bg-deep-space/40 px-2 text-[10px] text-text-secondary',
          className,
        )}
      >
        等待数据…
      </div>
    );
  }

  const basePrice = crosshair?.open ?? snapshot?.prevClose ?? open;
  const change = close - basePrice;
  const changePercent = basePrice !== 0 ? (change / basePrice) * 100 : 0;
  const isUp = change >= 0;

  const Item = ({
    label,
    value,
    valueClassName,
    valueStyle,
  }: {
    label: string;
    value: string;
    valueClassName?: string;
    valueStyle?: React.CSSProperties;
  }) => (
    <div className="flex items-center gap-1">
      <span className="text-[10px] text-text-secondary">{label}</span>
      <span className={cn('font-mono text-[10px] tabular-nums', valueClassName)} style={valueStyle}>
        {value}
      </span>
    </div>
  );

  return (
    <div
      className={cn(
        'flex h-auto flex-wrap items-center gap-x-3 gap-y-0.5 rounded border border-border bg-deep-space/40 px-2 py-1',
        className,
      )}
    >
      <Item label="O" value={formatPrice(open)} />
      <Item label="H" value={formatPrice(high)} />
      <Item label="L" value={formatPrice(low)} />
      <Item label="C" value={formatPrice(close)} />
      <Item label="V" value={formatVolume(volume)} />
      {overlays.length > 0 && (
        <div className="flex items-center gap-2 border-l border-border pl-2">
          {overlays.map((ov: OverlayValue) => (
            <Item
              key={ov.name}
              label={ov.name}
              value={formatPrice(ov.value)}
              valueClassName={cn('tabular-nums', ov.color ? '' : 'text-text-primary')}
              valueStyle={ov.color ? { color: ov.color } : undefined}
            />
          ))}
        </div>
      )}
      <div className="flex items-center gap-1">
        <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
          {isUp ? '+' : ''}
          {change.toFixed(2)}
        </span>
        <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
          ({isUp ? '+' : ''}
          {changePercent.toFixed(2)}%)
        </span>
      </div>
    </div>
  );
};

export default OHLCVBar;
