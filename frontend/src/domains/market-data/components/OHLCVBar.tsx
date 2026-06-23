/**
 * OHLCVBar — K 线 OHLCV 快速信息条（两行布局）
 *
 * 第一行：开/高/低/收/量 + 视高/视低（十字悬停时显示视口高低）
 * 第二行：涨跌幅/涨跌额（默认） 或 所有指标值（十字悬停时）
 *
 * 十字悬停逻辑：
 * - 主图上悬停：OHLCV + 指标值都用光标处的数据
 * - 子图上悬停：OHLCV 回退到最新快照，指标值仍用光标处的数据
 *
 * 涨跌色依据 A 股习惯（红涨绿跌），通过 color-up / color-down 控制。
 *
 * 设计来源：docs/K线中枢.md §2.7 三层跟随 UI 系统
 */

import { cn } from '@shared/utils/cn';
import type React from 'react';

import type { CrosshairDataPoint, CrosshairIndicatorValue } from '../engine/types';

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
  crosshairData: CrosshairDataPoint | null;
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

/**
 * 判断 crosshair 是否有有效的 OHLC 数据（即光标在主图上）
 */
function hasCrosshairOHLC(crosshairData: CrosshairDataPoint | null | undefined): boolean {
  if (!crosshairData) return false;
  const { open, high, low, close } = crosshairData;
  return (
    open != null && !Number.isNaN(open) &&
    high != null && !Number.isNaN(high) &&
    low != null && !Number.isNaN(low) &&
    close != null && !Number.isNaN(close)
  );
}

/**
 * Stat 小组件：label + value，可选颜色
 */
interface StatProps {
  label: string;
  value: string;
  valueColor?: string;
  valueClassName?: string;
  valueStyle?: React.CSSProperties;
}

const Stat: React.FC<StatProps> = ({ label, value, valueColor, valueClassName, valueStyle }) => (
  <div className="flex items-center gap-1">
    <span className="text-[10px] text-text-secondary">{label}</span>
    <span
      className={cn('font-mono text-[10px] tabular-nums', valueClassName)}
      style={{
        ...(valueColor ? { color: valueColor } : undefined),
        ...valueStyle,
      }}
    >
      {value}
    </span>
  </div>
);

export const OHLCVBar: React.FC<OHLCVBarProps> = ({ snapshot, crosshairData, className }) => {
  // ── 决定显示的 OHLCV 数据 ──
  // 主图悬停：用 crosshair 的 OHLCV
  // 子图悬停或无十字：用 snapshot
  const mainPaneHover = hasCrosshairOHLC(crosshairData);
  const ohlcSource = mainPaneHover ? crosshairData! : snapshot;

  const open = ohlcSource?.open;
  const high = ohlcSource?.high;
  const low = ohlcSource?.low;
  const close = ohlcSource?.close;
  // volume 总是从 crosshair 获取（如果有），因为 CrosshairManager 始终从主图 series 提取 volume
  const volume = crosshairData?.volume ?? snapshot?.volume;

  // ── 指标值：只要 crosshair 有 indicators 就显示 ──
  const indicators: CrosshairIndicatorValue[] = crosshairData?.indicators ?? [];
  const hasIndicatorValues = indicators.length > 0;

  // ── 视口高低：十字悬停时显示 ──
  const visibleRange = crosshairData?.visibleRange;
  const hasVisibleRange = visibleRange != null && !Number.isNaN(visibleRange.high) && !Number.isNaN(visibleRange.low);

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

  // 涨跌计算：基准价 = 十字悬停主图时用 open，否则用 prevClose
  const basePrice = mainPaneHover ? open : snapshot?.prevClose ?? open;
  const change = close - basePrice;
  const changePercent = basePrice !== 0 ? (change / basePrice) * 100 : 0;
  const isUp = change >= 0;

  return (
    <div
      className={cn(
        'flex flex-col gap-1 rounded border border-border bg-deep-space/40 px-2 py-1.5',
        className,
      )}
    >
      {/* ── 第一行：OHLCV + 视高/视低 ── */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
        <Stat label="开" value={formatPrice(open)} />
        <Stat label="高" value={formatPrice(high)} valueClassName={isUp ? 'color-up' : 'color-down'} />
        <Stat label="低" value={formatPrice(low)} valueClassName={isUp ? 'color-up' : 'color-down'} />
        <Stat label="收" value={formatPrice(close)} valueClassName={isUp ? 'color-up' : 'color-down'} />
        <Stat label="量" value={formatVolume(volume)} />
        {hasVisibleRange && (
          <>
            <div className="mx-0.5 h-3 w-px bg-border/60" />
            <Stat label="视高" value={formatPrice(visibleRange.high)} />
            <Stat label="视低" value={formatPrice(visibleRange.low)} />
          </>
        )}
      </div>

      {/* ── 第二行：指标值（十字悬停）或 涨跌幅/涨跌额（默认） ── */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5">
        {hasIndicatorValues ? (
          // 十字悬停时：显示所有指标值，用各自颜色
          indicators.map((ind: CrosshairIndicatorValue) => (
            <Stat
              key={ind.label}
              label={ind.label}
              value={formatPrice(ind.value)}
              valueColor={ind.color}
            />
          ))
        ) : (
          // 默认：显示涨跌幅 + 涨跌额
          <div className="flex items-center gap-2">
            <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
              {isUp ? '+' : ''}
              {change.toFixed(2)}
            </span>
            <span className={cn('font-mono text-[10px] tabular-nums', isUp ? 'color-up' : 'color-down')}>
              ({isUp ? '+' : ''}
              {changePercent.toFixed(2)}%)
            </span>
          </div>
        )}
      </div>
    </div>
  );
};

export default OHLCVBar;
