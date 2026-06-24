/**
 * KLineChartArea — K 线图表区（RIGHT 58%）
 *
 * 动态高度策略：
 *   - 主图(K线+overlay指标)：480px
 *   - 成交量(如启用)：140px
 *   - 每个 independent 副图(MACD/RSI/KDJ等)：150px
 *   - 工具栏 + OHLCV条 + ResonanceBanner + MarkerLegend：固定高度
 *   - 总高度 = 固定区域 + 图表区域高度
 *
 * 不再依赖父容器 flex-1/h-full，用明确像素高度保证 lightweight-charts 正确渲染。
 * 副图叠加时总高度自动增长，页面整体可滚动查看。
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
import { IndicatorRegistry } from '../engine/indicators/registry';
import type { CrosshairDataPoint } from '../engine/types';
import { useAdaptiveKLineCount, useKLinePrefetchQueue, useTieredKLineFetch } from '../hooks';
import { useKLineDataStore } from '../store/useKLineDataStore';
import type { KLineDataPoint } from '../types';
import { getOneYearRange } from '../utils/dateRange';
import { KLineChartContainer } from './KLineChartContainer';
import { KLineToolbar } from './KLineToolbar';
import { OHLCVBar, type OHLCVSnapshot } from './OHLCVBar';
import { ResonanceBanner } from './ResonanceBanner';

// ─── 高度常量 ──────────────────────────────────────────────────────────
const HEIGHT_MAIN_CHART = 480;    // 主图（K线 + overlay 指标）
const HEIGHT_VOLUME = 140;        // 成交量副图
const HEIGHT_PER_INDICATOR = 150; // 每个 independent 副图
const HEIGHT_TOOLBAR = 33;        // 工具栏 (py-1.5=6px + border-b + 内容约27px)
const HEIGHT_OHLCV = 32;          // OHLCV 条 (py-1=4px + border + 内容约28px)
const HEIGHT_LEGEND = 36;         // MarkerLegend (p-1.5=6px + 内容约30px)

export interface KLineChartAreaProps {
  symbol?: string;
  className?: string;
  /** 策略信号 MarkerProvider（由 CenterPanel 创建并注入） */
  strategyMarkerProvider?: MarkerProvider;
  /** Provider 内部信号版本（变化时触发 MarkerManager 刷新） */
  strategyMarkerVersion?: number;
  /** 总高度变化回调（像素） */
  onHeightChange?: (height: number) => void;
}

export const KLineChartArea: React.FC<KLineChartAreaProps> = ({
  symbol,
  className,
  strategyMarkerProvider,
  strategyMarkerVersion,
  onHeightChange,
}) => {
  const storeSymbol = useKLineDataStore((s) => s.currentSymbol);
  const period = useKLineDataStore((s) => s.currentPeriod);
  const adjustment = useKLineDataStore((s) => s.adjustment);
  const indicators = useKLineDataStore((s) => s.indicators);
  const chartType = useKLineDataStore((s) => s.chartType);
  const crosshairMagnet = useKLineDataStore((s) => s.crosshairMagnet);
  const showGrid = useKLineDataStore((s) => s.showGrid);
  const showVolume = useKLineDataStore((s) => s.showVolume);

  const effectiveSymbol = symbol ?? storeSymbol;
  const chartContainerRef = useRef<HTMLDivElement>(null);

  // 分级加载策略（RFC-0003）：根据 period 动态设置 count
  const loadConfig = getLoadConfig(period);
  const adaptiveCount = useAdaptiveKLineCount(chartContainerRef, period);
  const initialCount = loadConfig.mode === 'full' ? 0 : adaptiveCount;

  // 后台请求队列
  useKLinePrefetchQueue(effectiveSymbol, period, adjustment, adaptiveCount);
  useTieredKLineFetch(effectiveSymbol);

  // RFC-0004 P0 修复：切股票/切周期时触发因子计算
  const factorCalcTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    if (!effectiveSymbol) return;
    clickLog('kline-context-change', {
      symbol: effectiveSymbol,
      period,
      adjust: adjustment,
    });
    if (factorCalcTimerRef.current) {
      clearTimeout(factorCalcTimerRef.current);
    }
    factorCalcTimerRef.current = setTimeout(() => {
      void submitFactorCalc(effectiveSymbol, period, undefined, false);
    }, 200);
    return () => {
      if (factorCalcTimerRef.current) {
        clearTimeout(factorCalcTimerRef.current);
        factorCalcTimerRef.current = null;
      }
    };
  }, [effectiveSymbol, period, adjustment]);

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

  const [snapshot, setSnapshot] = useState<OHLCVSnapshot | null>(null);
  const [crosshairData, setCrosshairData] = useState<CrosshairDataPoint | null>(null);
  const [resonanceHeight, setResonanceHeight] = useState(0);

  useEffect(() => {
    setCrosshairData(null);
  }, [effectiveSymbol]);

  const handleDataLoaded = (rows: KLineDataPoint[]) => {
    if (rows.length === 0) {
      setSnapshot(null);
      return;
    }
    const last = rows[rows.length - 1];
    const prevClose = rows.length >= 2 ? rows[rows.length - 2].close : last.open;
    setSnapshot({
      time: last.time_key,
      open: last.open,
      high: last.high,
      low: last.low,
      close: last.close,
      volume: last.volume,
      prevClose,
    });
  };

  // ─── 动态计算图表总高度 ────────────────────────────────────────────
  const chartHeight = useMemo(() => {
    let h = HEIGHT_MAIN_CHART;
    if (showVolume) {
      h += HEIGHT_VOLUME;
    }
    // 统计启用的 independent 副图数量
    const independentCount = indicators.filter((ind) => {
      if (!ind.enabled) return false;
      const def = IndicatorRegistry.get(ind.type);
      return def?.category === 'independent';
    }).length;
    h += independentCount * HEIGHT_PER_INDICATOR;
    return h;
  }, [showVolume, indicators]);

  // 外层容器总高度 = 工具栏 + OHLCV + ResonanceBanner(动态) + 图表 + 图例
  const totalHeight = HEIGHT_TOOLBAR + HEIGHT_OHLCV + resonanceHeight + chartHeight + HEIGHT_LEGEND;

  // 通知父组件高度变化
  useEffect(() => {
    onHeightChange?.(totalHeight);
  }, [totalHeight, onHeightChange]);

  return (
    <div
      className={cn(
        'flex w-full min-w-0 flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
      style={{ height: totalHeight }}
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

      <ResonanceBanner code={effectiveSymbol} onHeightChange={setResonanceHeight} />

      <div ref={chartContainerRef} className="relative w-full shrink-0" style={{ height: chartHeight }}>
        <KLineChartContainer
          code={effectiveSymbol}
          period={period}
          chartType={chartType}
          adjust={adjustment}
          count={initialCount}
          start={period === 'K_DAY' ? dateRange?.start : undefined}
          end={period === 'K_DAY' ? dateRange?.end : undefined}
          loadConfig={loadConfig}
          tradeMarkers={tradeMarkers}
          indicators={indicators}
          strategyMarkerProvider={strategyMarkerProvider}
          strategyMarkerVersion={strategyMarkerVersion}
          height={chartHeight}
          onCrosshairUpdate={setCrosshairData}
          onDataLoaded={handleDataLoaded}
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
