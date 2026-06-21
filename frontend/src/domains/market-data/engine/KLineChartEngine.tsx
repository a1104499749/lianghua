/**
 * KLineChartEngine - Pure lightweight-charts rendering kernel (v3.0 重构版)
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 架构（Manager 模式）：
 *   - ChartCore: chart 实例创建/配置/销毁
 *   - MainSeriesManager: 主图 series（Candlestick/Line/...）
 *   - VolumeManager: 成交量副图
 *   - OverlayManager: 叠加线（MA/BOLL/因子值时序）
 *   - MarkerManager: 统一 markers（createSeriesMarkers v5 API + MarkerProvider 注册）
 *   - CrosshairManager: 十字光标订阅
 *
 * Engine 是 INTENTIONALLY STORE-AGNOSTIC，不 import 任何业务 store。
 * Container 层负责桥接 V2 stores 到纯 props。
 *
 * Markers 通道（v3.0 §3.4.2）：
 *   - `markers: TradeMarker[]` — V2 风格交易 markers（内部转 TradeMarkerProvider）
 *   - `markerProviders: MarkerProvider[]` — v3.0 风格领域 Provider（factor/strategy/...）
 *   - 两通道合并到 MarkerManager 统一管理
 */

import type { IChartApi, LogicalRange } from 'lightweight-charts';
import { CrosshairMode } from 'lightweight-charts';
import type React from 'react';
import { useEffect, useRef, useState } from 'react';
import { ChartTypeRegistry } from '../adapters';
import { MarketRegistry } from '../markets/MarketRegistry';
import {
  ChartCore,
  CrosshairManager,
  MainSeriesManager,
  MarkerManager,
  OverlayManager,
  TradeMarkerProvider,
  VolumeManager,
} from './core';
import type { KLineChartEngineProps } from './types';

/**
 * 锁定可见范围，防止向左滑动时右侧出现空白（超过最新一根 K 线）。
 * 只在用户把右边界拖出数据范围时进行校正，不影响正常查看历史。
 * 使用极小容差，确保最新 K 线紧贴右边界，与主流交易软件体验一致。
 */
function clampVisibleRange(chart: IChartApi, dataLength: number): void {
  if (dataLength === 0) return;
  const timeScale = chart.timeScale();
  const range = timeScale.getVisibleLogicalRange();
  if (!range) return;
  const maxRight = dataLength - 1;
  const epsilon = 0.001;
  if (range.to > maxRight + epsilon) {
    const shift = range.to - maxRight;
    timeScale.setVisibleLogicalRange({
      from: Math.max(0, range.from - shift),
      to: maxRight,
    } as LogicalRange);
  }
}

export const KLineChartEngine: React.FC<KLineChartEngineProps> = ({
  data,
  chartType,
  marketId,
  width,
  height = 500,
  markers = [],
  markerProviders = [],
  overlayLines = [],
  onCrosshairUpdate,
  showVolume = true,
  showGrid = true,
  crosshairMagnet = true,
  onChartReady,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Manager 实例（useRef 保持跨渲染稳定）
  const chartCoreRef = useRef<ChartCore>(new ChartCore());
  const mainSeriesMgrRef = useRef<MainSeriesManager>(new MainSeriesManager());
  const volumeMgrRef = useRef<VolumeManager>(new VolumeManager());
  const overlayMgrRef = useRef<OverlayManager>(new OverlayManager());
  const crosshairMgrRef = useRef<CrosshairManager>(new CrosshairManager());
  const markerMgrRef = useRef<MarkerManager>(new MarkerManager());
  // V2 风格 trade markers 的内置 Provider
  const tradeProviderRef = useRef<TradeMarkerProvider>(new TradeMarkerProvider());
  // 已注册的外部 Provider IDs（用于增量更新）
  const registeredProviderIdsRef = useRef<Set<string>>(new Set());
  // 上一次数据条数，仅在条数变化时执行 fitContent，避免大数据量下频繁重排
  const prevDataLengthRef = useRef<number>(0);
  // 当前数据条数（用于可见范围锁定订阅回调读取）
  const dataLengthRef = useRef<number>(0);

  // 初始化 chart（仅 marketId/height/width/crosshairMagnet/onCrosshairUpdate 变化时重建）
  useEffect(() => {
    if (!containerRef.current) return;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const chart = chartCoreRef.current.attach(containerRef.current, {
        width: width ?? containerRef.current.clientWidth,
        height,
        bgColor: market.colors.bgColor,
        textColor: market.colors.textMain,
        gridColor: market.colors.gridColor,
        crosshairMode: crosshairMagnet ? CrosshairMode.Magnet : CrosshairMode.Normal,
      });

      // 挂载 CrosshairManager
      if (onCrosshairUpdate) {
        crosshairMgrRef.current.attach(chart, onCrosshairUpdate, {
          getSeriesName: (s) => overlayMgrRef.current.getSeriesName(s),
        });
      }

      // 通知父组件：chart 实例已就绪（仅触发一次）
      onChartReady?.(chart);

      // 左滑锁定：持续订阅可见范围变化，防止用户拖拽导致右侧空白
      const handleVisibleRangeChange = () => {
        clampVisibleRange(chart, dataLengthRef.current);
      };
      chart.timeScale().subscribeVisibleLogicalRangeChange(handleVisibleRangeChange);

      return () => {
        try {
          chart.timeScale().unsubscribeVisibleLogicalRangeChange(handleVisibleRangeChange);
        } catch {
          // chart 已销毁时忽略
        }
        crosshairMgrRef.current.detach();
        markerMgrRef.current.detach();
        registeredProviderIdsRef.current.clear();
        overlayMgrRef.current.detach();
        volumeMgrRef.current.detach();
        mainSeriesMgrRef.current.detach();
        chartCoreRef.current.detach();
      };
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [marketId, height, width, onCrosshairUpdate, crosshairMagnet]);

  // 数据/图表类型/overlay/markers 变化时更新（不重建 chart）
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    dataLengthRef.current = data.length;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const adapter = ChartTypeRegistry.get(chartType);

      // 主图 series（切换类型时复用 chart 实例，修复 B7/U12：不再 key 强刷）
      // MainSeriesManager 内部会在 adapter 不变时复用 series 并 setData
      const series = mainSeriesMgrRef.current.attach(chart, adapter, data);

      // 修复 B9：按市场配置应用涨跌色（Candlestick 类型才需要）
      // A股红涨绿跌，HK/US 绿涨红跌
      if (chartType === 'candlestick' || chartType === 'heikin_ashi' || chartType === 'hollow_candle') {
        (
          series as unknown as {
            applyOptions: (opts: Record<string, unknown>) => void;
          }
        ).applyOptions({
          upColor: market.colors.up,
          downColor: market.colors.down,
          borderUpColor: market.colors.up,
          borderDownColor: market.colors.down,
          wickUpColor: market.colors.up,
          wickDownColor: market.colors.down,
        });
      }

      // 成交量副图
      if (adapter.showVolume && showVolume) {
        volumeMgrRef.current.attach(chart, data, {
          volumeUp: market.colors.volumeUp,
          volumeDown: market.colors.volumeDown,
        });
      } else {
        volumeMgrRef.current.detach();
      }

      // 叠加线（增量更新，不重建 chart）
      overlayMgrRef.current.attach(chart);
      overlayMgrRef.current.setLines(overlayLines);

      // Markers（v3.0 §3.4.2：MarkerManager + MarkerProvider 统一管理）
      markerMgrRef.current.attach(series);

      // 1. 注册/更新内置 TradeMarkerProvider（V2 风格 tradeMarkers）
      tradeProviderRef.current.setMarkers(markers);
      if (!registeredProviderIdsRef.current.has(tradeProviderRef.current.id)) {
        markerMgrRef.current.register(tradeProviderRef.current);
        registeredProviderIdsRef.current.add(tradeProviderRef.current.id);
      } else {
        markerMgrRef.current.updateProvider(tradeProviderRef.current.id);
      }

      // 2. 注册/更新外部 MarkerProviders（factor/strategy/...）
      for (const provider of markerProviders) {
        if (!registeredProviderIdsRef.current.has(provider.id)) {
          markerMgrRef.current.register(provider);
          registeredProviderIdsRef.current.add(provider.id);
        } else {
          markerMgrRef.current.updateProvider(provider.id);
        }
      }

      // 仅在数据条数变化时 fitContent，降低大数据量下的布局开销
      if (data.length !== prevDataLengthRef.current) {
        prevDataLengthRef.current = data.length;
        chart.timeScale().fitContent();
      }

      // 左滑锁定：禁止向右滚动超过最新一根 K 线（主流交易软件行为）
      clampVisibleRange(chart, data.length);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [chartType, data, overlayLines, markers, markerProviders, marketId, showVolume]);

  // 显示样式变化时通过 applyOptions 增量更新（不重建 chart）
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      chart.applyOptions({
        crosshair: {
          mode: crosshairMagnet ? CrosshairMode.Magnet : CrosshairMode.Normal,
        },
        grid: {
          vertLines: { color: market.colors.gridColor, visible: showGrid },
          horzLines: { color: market.colors.gridColor, visible: showGrid },
        },
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [showGrid, crosshairMagnet, marketId]);

  if (error) {
    return (
      <div className="flex h-full w-full items-center justify-center p-2 text-xs text-destructive">
        KLine engine error: {error}
      </div>
    );
  }
  return <div ref={containerRef} className="h-full w-full" style={{ height }} />;
};

export default KLineChartEngine;
