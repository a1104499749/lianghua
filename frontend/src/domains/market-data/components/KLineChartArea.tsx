/**
 * KLineChartArea — K 线图表区（RIGHT 58%）
 *
 * 业务状态从 useKLineDataStore 获取（symbol/period/adjustment/indicators/chartType/显示样式）。
 */

import type { MarkerProvider } from '@domains/market-data/engine/core';
import { MarkerLegend } from '@shared/components/kline';
import { useKLineMarkers } from '@shared/hooks/useKLineMarkers';
import { cn } from '@shared/utils/cn';
import { BarChart3 } from 'lucide-react';
import type React from 'react';
import { useMemo, useState } from 'react';

import type { CrosshairUpdate } from '../engine/types';
import { useKLineQuery } from '../hooks/useKLineQuery';
import { useTieredKLineFetch } from '../hooks/useTieredKLineFetch';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { getOneYearRange } from '../utils/dateRange';
import { KLineChartContainer } from './KLineChartContainer';
import { KLineToolbar } from './KLineToolbar';
import { OHLCVBar, type OHLCVSnapshot } from './OHLCVBar';
import { ResonanceBanner } from './ResonanceBanner';

export interface KLineChartAreaProps {
  symbol?: string;
  className?: string;
  /** 策略信号 MarkerProvider（由 CenterPanel 创建并注入） */
  strategyMarkerProvider?: MarkerProvider;
  /** Provider 内部信号版本（变化时触发 MarkerManager 刷新） */
  strategyMarkerVersion?: number;
}

export const KLineChartArea: React.FC<KLineChartAreaProps> = ({
  symbol,
  className,
  strategyMarkerProvider,
  strategyMarkerVersion,
}) => {
  const storeSymbol = useKLineDataStore((s) => s.currentSymbol);
  const period = useKLineDataStore((s) => s.currentPeriod);
  const adjustment = useKLineDataStore((s) => s.adjustment);
  const count = useKLineDataStore((s) => s.count);
  const indicators = useKLineDataStore((s) => s.indicators);
  const chartType = useKLineDataStore((s) => s.chartType);
  const crosshairMagnet = useKLineDataStore((s) => s.crosshairMagnet);
  const showGrid = useKLineDataStore((s) => s.showGrid);
  const showVolume = useKLineDataStore((s) => s.showVolume);

  const effectiveSymbol = symbol ?? storeSymbol;

  // 分层异步预取：日线立即加载，分钟数据后台分段拉取
  useTieredKLineFetch(effectiveSymbol);

  // 日线默认展示最近一年
  const dateRange = useMemo(() => (period === 'K_DAY' ? getOneYearRange() : null), [period]);

  const query = useKLineQuery({
    code: effectiveSymbol,
    kline_type: period,
    adjust: adjustment,
    count: period === 'K_DAY' ? 0 : count,
    start: dateRange?.start,
    end: dateRange?.end,
  });

  const snapshot: OHLCVSnapshot | null = useMemo(() => {
    const rows = query.data?.rows ?? [];
    if (rows.length === 0) return null;
    const last = rows[rows.length - 1];
    const prevClose = rows.length >= 2 ? rows[rows.length - 2].close : last.open;
    return {
      time: last.time_key,
      open: last.open,
      high: last.high,
      low: last.low,
      close: last.close,
      volume: last.volume,
      prevClose,
    };
  }, [query.data?.rows]);

  const { markers, countsBySource } = useKLineMarkers(effectiveSymbol);

  const tradeMarkers = useMemo(() => {
    return markers.map((m) => ({
      time: m.time,
      side: m.shape === 'arrowUp' ? ('BUY' as const) : ('SELL' as const),
      price: 0,
      quantity: 0,
      note: m.text ?? m.source,
      color: m.color,
      shape: m.shape,
      position: m.position,
    }));
  }, [markers]);

  const overlayLines = useMemo(() => {
    const rows = query.data?.rows ?? [];
    const maIndicator = indicators.find((i) => i.enabled && i.type === 'MA');
    if (!maIndicator || rows.length === 0) return [];

    return maIndicator.params.map((period, idx) => {
      const colors = ['#3b82f6', '#f59e0b', '#8b5cf6', '#10b981'];
      const data: { time: string | number; value: number }[] = [];
      for (let i = 0; i < rows.length; i++) {
        if (i + 1 < period) continue;
        let sum = 0;
        for (let j = 0; j < period; j++) {
          sum += rows[i - j].close;
        }
        data.push({ time: rows[i].time_key, value: sum / period });
      }
      return {
        name: `MA${period}`,
        color: colors[idx % colors.length],
        lineWidth: 1,
        data,
      };
    });
  }, [indicators, query.data?.rows]);

  const [crosshairData, setCrosshairData] = useState<CrosshairUpdate | null>(null);

  return (
    <div
      className={cn(
        'flex h-full w-full min-w-0 flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
    >
      <header className="flex shrink-0 items-center gap-2 border-b border-border px-3 py-1.5">
        <div className="flex items-center gap-1.5">
          <BarChart3 className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-xs font-semibold">{effectiveSymbol}</span>
        </div>
        <KLineToolbar />
      </header>

      <div className="shrink-0 border-b border-border px-3 py-1">
        <OHLCVBar snapshot={snapshot} crosshairData={crosshairData} />
      </div>

      <ResonanceBanner code={effectiveSymbol} />

      <div className="relative min-h-0 flex-1 overflow-hidden">
        <KLineChartContainer
          code={effectiveSymbol}
          period={period}
          chartType={chartType}
          adjust={adjustment}
          count={count}
          tradeMarkers={tradeMarkers}
          overlayLines={overlayLines}
          strategyMarkerProvider={strategyMarkerProvider}
          strategyMarkerVersion={strategyMarkerVersion}
          height={undefined}
          onCrosshairUpdate={setCrosshairData}
          showVolume={showVolume}
          showGrid={showGrid}
          crosshairMagnet={crosshairMagnet}
          enableFactorScore={false}
        />
      </div>

      <div className="shrink-0 border-t border-border p-1.5">
        <MarkerLegend counts={countsBySource} />
      </div>
    </div>
  );
};

export default KLineChartArea;
// EOF
