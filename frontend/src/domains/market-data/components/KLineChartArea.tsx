/**
 * KLineChartArea — K 线图表区（RIGHT 58%）
 *
 * 业务状态从 useKLineDataStore 获取（symbol/period/adjustment/indicators/chartType/显示样式）。
 */

import type { MarkerProvider } from '@domains/market-data/engine/core';
import { MarkerLegend } from '@shared/components/kline';
import { submitFactorCalc } from '@shared/hooks/useFactorCalcWs';
import { useKLineMarkers } from '@shared/hooks/useKLineMarkers';
import { clickLog, cn } from '@shared/utils';
import { BarChart3 } from 'lucide-react';
import type React from 'react';
import { useEffect, useMemo, useRef, useState } from 'react';

import { getLoadConfig } from '../config/loadStrategy';
import type { CrosshairUpdate } from '../engine/types';
import type { KLineDataPoint } from '../types';
import { useTieredKLineFetch, useKLinePrefetchQueue, useAdaptiveKLineCount } from '../hooks';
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
  // const count = useKLineDataStore((s) => s.count);  // v3.6 弃用：count 由 loadStrategy.initialCount 决定
  const indicators = useKLineDataStore((s) => s.indicators);
  const chartType = useKLineDataStore((s) => s.chartType);
  const crosshairMagnet = useKLineDataStore((s) => s.crosshairMagnet);
  const showGrid = useKLineDataStore((s) => s.showGrid);
  const showVolume = useKLineDataStore((s) => s.showVolume);

  const effectiveSymbol = symbol ?? storeSymbol;
  const chartContainerRef = useRef<HTMLDivElement>(null);

  // 分级加载策略（RFC-0003）：根据 period 动态设置 count
  // - 周/月/季/年：count=0（一次性全量）
  // - 日线/分钟线：窗口自适应条数（有上下界），视口扩容兜底
  const loadConfig = getLoadConfig(period);
  const adaptiveCount = useAdaptiveKLineCount(chartContainerRef, period);
  const initialCount = loadConfig.mode === 'full' ? 0 : adaptiveCount;

  // 后台请求队列：跨股票优先级插队 + 主线程外执行
  useKLinePrefetchQueue(effectiveSymbol, period, adjustment);

  // 分层异步预取：日线立即加载，分钟数据后台分段拉取
  useTieredKLineFetch(effectiveSymbol);

  // RFC-0004 P0 修复：切股票/切周期时触发因子计算（修复 v3.6 触发链断裂）
  useEffect(() => {
    if (!effectiveSymbol) return;
    clickLog('kline-context-change', {
      symbol: effectiveSymbol,
      period,
      adjust: adjustment,
    });
    void submitFactorCalc(effectiveSymbol, period, undefined, false);
  }, [effectiveSymbol, period, adjustment]);

  // 日线默认展示最近一年（仅在日线模式使用 dateRange 过滤）
  const dateRange = useMemo(() => (period === 'K_DAY' ? getOneYearRange() : null), [period]);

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

  const [klineRows, setKlineRows] = useState<KLineDataPoint[]>([]);
  const [crosshairData, setCrosshairData] = useState<CrosshairUpdate | null>(null);

  const snapshot: OHLCVSnapshot | null = useMemo(() => {
    const rows = klineRows;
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
  }, [klineRows]);

  const overlayLines = useMemo(() => {
    const rows = klineRows;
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
  }, [indicators, klineRows]);

  return (
    <div
      className={cn(
        'flex h-full w-full min-w-0 flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
      data-feature="kline-chart-area"
      data-domain="market-data"
      data-symbol={effectiveSymbol ?? ''}
      data-period={period}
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

      <div ref={chartContainerRef} className="relative min-h-0 flex-1 overflow-hidden">
        <KLineChartContainer
          code={effectiveSymbol}
          period={period}
          chartType={chartType}
          adjust={adjustment}
          // RFC-0003 + 窗口自适应：
          // - full 模式（周/月/季/年）：count=0 不截断
          // - viewport 模式（日线/分钟线）：用 adaptiveCount + 视口驱动扩容
          count={initialCount}
          start={period === 'K_DAY' ? dateRange?.start : undefined}
          end={period === 'K_DAY' ? dateRange?.end : undefined}
          loadConfig={loadConfig}
          tradeMarkers={tradeMarkers}
          overlayLines={overlayLines}
          strategyMarkerProvider={strategyMarkerProvider}
          strategyMarkerVersion={strategyMarkerVersion}
          height={undefined}
          onCrosshairUpdate={setCrosshairData}
          onDataLoaded={setKlineRows}
          showVolume={showVolume}
          showGrid={showGrid}
          crosshairMagnet={crosshairMagnet}
          enableFactorScore={true}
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
