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
import type { CrosshairDataPoint } from '../engine/types';
import { useAdaptiveKLineCount, useKLinePrefetchQueue, useTieredKLineFetch } from '../hooks';
import { useKLineDataStore } from '../store/useKLineDataStore';
import type { KLineDataPoint } from '../types';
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
  // 传入 adaptiveCount 确保预取的缓存键与 useKLineQuery 一致
  useKLinePrefetchQueue(effectiveSymbol, period, adjustment, adaptiveCount);

  // 分层异步预取：日线立即加载，分钟数据后台分段拉取
  useTieredKLineFetch(effectiveSymbol);

  // RFC-0004 P0 修复：切股票/切周期时触发因子计算（修复 v3.6 触发链断裂）
  // 优化：200ms 防抖，快速切换股票/周期时避免提交大量无用的因子计算任务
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

  const [snapshot, setSnapshot] = useState<OHLCVSnapshot | null>(null);
  const [crosshairData, setCrosshairData] = useState<CrosshairDataPoint | null>(null);

  // 切换股票时清空 crosshair 数据，避免显示旧股票位置的价格
  useEffect(() => {
    setCrosshairData(null);
  }, [effectiveSymbol]);

  // 数据加载完成时只提取 snapshot（最后一根 K 线 + 前收），不存储全量数据
  // 避免与 KLineChartContainer 内的 mergedData 重复存储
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
          indicators={indicators}
          strategyMarkerProvider={strategyMarkerProvider}
          strategyMarkerVersion={strategyMarkerVersion}
          height={undefined}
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
