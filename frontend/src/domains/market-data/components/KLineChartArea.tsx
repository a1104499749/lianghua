/**
 * KLineChartArea — K 线图表区（RIGHT 58%）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §9.4
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §5.2.2
 *
 * 职责：
 *   - 渲染 K 线图（Lightweight Charts v5 Canvas）
 *   - 集成 BFF 聚合 markers（通过 KLineChartContainer → MarkerManager）
 *   - 集成 KLineToolbar（指标/周期/工具）
 *   - 集成 MarkerLegend（markers 图例）
 *   - 集成 ResonanceBanner（多周期共振信号，v3.0 §5.2.3）
 *   - 顶部 OHLCV 信息条（跟随十字光标 / 最新快照）
 *   - 叠加策略信号 markers（v3.0 §7 扩展）
 *
 * 业务状态从 useKLineDataStore 获取（symbol/period/adjustment/indicators/chartType/显示样式）。
 * 策略 overlay 状态从 useStrategyStore 获取，信号通过 React Query 缓存订阅。
 */

import { useStrategyStore } from '@domains/strategy';
import { StrategyMarkerProvider } from '@domains/strategy/services/StrategyMarkerProvider';
import type { GenerateSignalsResponse } from '@domains/strategy/types';
import { MarkerLegend } from '@shared/components/kline';
import { useKLineMarkers } from '@shared/hooks/useKLineMarkers';
import { cn } from '@shared/utils/cn';
import { useQueryClient } from '@tanstack/react-query';
import { BarChart3 } from 'lucide-react';
import type React from 'react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import type { CrosshairUpdate } from '../engine/types';
import { useKLineQuery } from '../hooks/useKLineQuery';
import { useKLineDataStore } from '../store/useKLineDataStore';
import { KLineChartContainer } from './KLineChartContainer';
import { KLineToolbar } from './KLineToolbar';
import { OHLCVBar, type OHLCVSnapshot } from './OHLCVBar';
import { ResonanceBanner } from './ResonanceBanner';

export interface KLineChartAreaProps {
  /** 股票代码（覆盖 store 中的值） */
  symbol?: string;
  className?: string;
}

export const KLineChartArea: React.FC<KLineChartAreaProps> = ({ symbol, className }) => {
  // 从 useKLineDataStore 获取业务状态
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

  // 获取 K 线数据用于 OHLCV 快照
  const query = useKLineQuery({
    code: effectiveSymbol,
    kline_type: period,
    adjust: adjustment,
    count,
  });

  // 最新快照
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

  // 获取 BFF 聚合 markers
  const { markers, countsBySource } = useKLineMarkers(effectiveSymbol);

  // 将 KLineMarker 转换为 TradeMarker（KLineChartContainer 接受的格式）
  const tradeMarkers = useMemo(() => {
    return markers.map((m) => ({
      time: m.time,
      side: m.shape === 'arrowUp' ? ('BUY' as const) : ('SELL' as const),
      price: 0,
      quantity: 0,
      note: m.text ?? m.source,
    }));
  }, [markers]);

  // 根据启用的指标生成叠加线（这里简化，实际由后端计算）
  const overlayLines = useMemo(() => {
    return indicators
      .filter((i) => i.enabled && i.type === 'MA')
      .map((i) => ({
        name: `MA${i.params.join(',')}`,
        color: '#3b82f6',
        lineWidth: 1,
        data: [],
      }));
  }, [indicators]);

  // 十字光标数据
  const [crosshairData, setCrosshairData] = useState<CrosshairUpdate | null>(null);

  // ────────── 策略信号 overlay ──────────
  const queryClient = useQueryClient();
  const overlaidStrategies = useStrategyStore((s) => s.overlaidStrategies);
  const strategyProviderRef = useRef<StrategyMarkerProvider>(new StrategyMarkerProvider());
  const [strategyMarkerVersion, setStrategyMarkerVersion] = useState(0);

  /** 同步 Provider 与 React Query 缓存中当前叠加策略的信号 */
  const syncStrategyMarkers = useCallback(() => {
    const provider = strategyProviderRef.current;
    const overlaid = new Set(overlaidStrategies);

    // 移除已取消叠加的策略
    for (const name of provider['signalsMap'].keys()) {
      if (!overlaid.has(name)) {
        provider.setSignals(name, null);
      }
    }

    // 加载/更新当前叠加策略的信号
    for (const name of overlaid) {
      const data = queryClient.getQueryData<GenerateSignalsResponse>([
        'strategy',
        'signals',
        effectiveSymbol,
        name,
        period,
      ]);
      provider.setSignals(name, data?.signals ?? null);
    }

    setStrategyMarkerVersion((v) => v + 1);
  }, [overlaidStrategies, effectiveSymbol, period, queryClient]);

  // 叠加列表或股票/周期变化时同步一次
  useEffect(() => {
    syncStrategyMarkers();
  }, [syncStrategyMarkers]);

  // 订阅 React Query 缓存中策略信号的变化（FeatureContent 生成信号后写入缓存）
  useEffect(() => {
    const cache = queryClient.getQueryCache();
    const unsubscribe = cache.subscribe((event) => {
      if (event.type !== 'updated') return;
      const key = event.query.queryKey;
      if (
        key[0] === 'strategy' &&
        key[1] === 'signals' &&
        key[2] === effectiveSymbol &&
        key[4] === period
      ) {
        const name = key[3] as string;
        if (overlaidStrategies.includes(name)) {
          const data = queryClient.getQueryData<GenerateSignalsResponse>(key);
          strategyProviderRef.current.setSignals(name, data?.signals ?? null);
          setStrategyMarkerVersion((v) => v + 1);
        }
      }
    });
    return unsubscribe;
  }, [queryClient, effectiveSymbol, period, overlaidStrategies]);

  return (
    <div
      className={cn(
        'flex h-full w-full min-w-0 flex-col overflow-hidden rounded-md border border-border bg-deep-space-2/40',
        className,
      )}
    >
      {/* 顶部工具栏 */}
      <header className="flex shrink-0 items-center gap-2 border-b border-border px-3 py-1.5">
        <div className="flex items-center gap-1.5">
          <BarChart3 className="h-3.5 w-3.5 text-quantum-blue-light" />
          <span className="font-display text-xs font-semibold">{effectiveSymbol}</span>
        </div>
        <KLineToolbar />
      </header>

      {/* OHLCV 信息条 */}
      <div className="shrink-0 border-b border-border px-3 py-1">
        <OHLCVBar snapshot={snapshot} crosshairData={crosshairData} />
      </div>

      {/* 多周期共振信号横幅（v3.0 §5.2.3） */}
      <ResonanceBanner code={effectiveSymbol} />

      {/* K 线图主体 */}
      <div className="relative min-h-0 flex-1 overflow-hidden">
        <KLineChartContainer
          code={effectiveSymbol}
          period={period}
          chartType={chartType}
          adjust={adjustment}
          count={count}
          tradeMarkers={tradeMarkers}
          overlayLines={overlayLines}
          height={undefined}
          onCrosshairUpdate={setCrosshairData}
          showVolume={showVolume}
          showGrid={showGrid}
          crosshairMagnet={crosshairMagnet}
          strategyMarkerProvider={strategyProviderRef.current}
          strategyMarkerVersion={strategyMarkerVersion}
        />
      </div>

      {/* Markers 图例 */}
      <div className="shrink-0 border-t border-border p-1.5">
        <MarkerLegend counts={countsBySource} />
      </div>
    </div>
  );
};

export default KLine