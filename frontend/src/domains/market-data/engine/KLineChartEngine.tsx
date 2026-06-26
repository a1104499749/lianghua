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

import type { IChartApi, ISeriesApi, LogicalRange, SeriesType } from 'lightweight-charts';
import { CrosshairMode } from 'lightweight-charts';
import type React from 'react';
import { useEffect, useRef, useState } from 'react';
import { CrosshairLabels } from '../components/CrosshairLabels';
import type { CrosshairLabelsHandle } from '../components/CrosshairLabels';
import { CrosshairTimeLabel } from '../components/CrosshairTimeLabel';
import type { CrosshairTimeLabelHandle } from '../components/CrosshairTimeLabel';
import { ChartTypeRegistry } from '../adapters';
import type { MarketConfig } from '../markets/types';
import { MarketRegistry } from '../markets/MarketRegistry';
import { readCssVar } from '@shared/components/quantum/ThemeProvider';
import {
  ChartCore,
  CrosshairManager,
  IndependentIndicatorManager,
  MainSeriesManager,
  MarkerManager,
  OverlayManager,
  PaneManager,
  TradeMarkerProvider,
  VolumeManager,
} from './core';
import { IndicatorCalcCache, IndicatorRegistry } from './indicators';
import type { CrosshairDataPoint, CrosshairLabelItem, KLineChartEngineProps } from './types';

/**
 * 解析当前主题下的图表颜色（从 CSS 变量读取，主题切换时自动跟随）。
 *
 * v3.9（P1-1）：config.colors 字段存储 CSS 变量名（如 '--market-up'），
 * 本函数通过 readCssVar(varName, 默认值) 解析为实际颜色值。
 * 方向映射由 config 完成（red-up → up='--market-up'，green-up → up='--market-down'），
 * 本函数不再需要 direction 判断。
 *
 * Lightweight Charts 不支持 CSS 变量引用，必须在 JS 中读取解析后的颜色值。
 * 主题切换时由 Effect #5 重新调用此函数并 applyOptions。
 */
function resolveChartColors(market: MarketConfig): {
  bgColor: string;
  textColor: string;
  gridColor: string;
  up: string;
  down: string;
  volumeUp: string;
  volumeDown: string;
} {
  // 从 config 声明的 CSS 变量名解析实际颜色值（第二参数为 V5 暗色主题默认值）
  const bgColor = readCssVar(market.colors.bgColor, '#090b10');
  const textColor = readCssVar(market.colors.textMain, '#8a99ab');
  const gridColor = readCssVar(market.colors.gridColor, '#364152');
  const up = readCssVar(market.colors.up, '#ff3333');
  const down = readCssVar(market.colors.down, '#00c262');

  // 成交量颜色：基于涨跌色 + 0.6 透明度
  const toRgba = (hslOrHex: string, alpha: number): string => {
    // 处理 hsl(...) 格式
    const hslMatch = hslOrHex.match(/^hsl\(([^)]+)\)$/);
    if (hslMatch) {
      return `hsla(${hslMatch[1]}, ${alpha})`;
    }
    // 处理 #rrggbb 格式
    const hexMatch = hslOrHex.match(/^#([0-9a-f]{6})$/i);
    if (hexMatch) {
      const r = parseInt(hexMatch[1].slice(0, 2), 16);
      const g = parseInt(hexMatch[1].slice(2, 4), 16);
      const b = parseInt(hexMatch[1].slice(4, 6), 16);
      return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }
    return hslOrHex;
  };
  const volumeUp = toRgba(up, 0.6);
  const volumeDown = toRgba(down, 0.6);

  return { bgColor, textColor, gridColor, up, down, volumeUp, volumeDown };
}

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
  mainPaneHeight,
  subPaneHeight,
  symbolKey,
  markers = [],
  markerProviders = [],
  overlayLines = [],
  indicators = [],
  onCrosshairUpdate,
  showVolume = true,
  showGrid = true,
  crosshairMagnet = true,
  onChartReady,
  realtimeBar,
  indicatorCacheKey,
  timeScaleKey,
  prevClosePrice,
  isTimeSharing = false,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const labelsRef = useRef<CrosshairLabelsHandle>(null);
  const timeLabelRef = useRef<CrosshairTimeLabelHandle>(null);
  const [error, setError] = useState<string | null>(null);
  /** chart 重建代数，每次 chart 重建后 +1，用于触发下游 Effect 重新初始化 */
  const [chartGeneration, setChartGeneration] = useState(0);

  // 共享的指标计算缓存（OverlayManager + IndependentIndicatorManager 共用）
  // 多 dataKey LRU 模式，跨周期切换时命中缓存，避免重复计算
  const indicatorCalcCacheRef = useRef<IndicatorCalcCache>(new IndicatorCalcCache(5));

  // Manager 实例（useRef 保持跨渲染稳定）
  const chartCoreRef = useRef<ChartCore>(new ChartCore());
  const mainSeriesMgrRef = useRef<MainSeriesManager>(new MainSeriesManager());
  const volumeMgrRef = useRef<VolumeManager>(new VolumeManager());
  const overlayMgrRef = useRef<OverlayManager>(
    new OverlayManager(indicatorCalcCacheRef.current),
  );
  const crosshairMgrRef = useRef<CrosshairManager>(new CrosshairManager());
  const markerMgrRef = useRef<MarkerManager>(new MarkerManager());
  const paneMgrRef = useRef<PaneManager>(new PaneManager());
  const independentIndMgrRef = useRef<IndependentIndicatorManager>(
    new IndependentIndicatorManager(indicatorCalcCacheRef.current),
  );
  // V2 风格 trade markers 的内置 Provider
  const tradeProviderRef = useRef<TradeMarkerProvider>(new TradeMarkerProvider());
  // 已注册的外部 Provider IDs（用于增量更新）
  const registeredProviderIdsRef = useRef<Set<string>>(new Set());
  // 已注册到 CrosshairManager 的 overlay series ID
  const registeredOverlayIdsRef = useRef<Set<string>>(new Set());
  // 已注册到 CrosshairManager 的 overlay indicator series ID
  const registeredOverlayIndicatorIdsRef = useRef<Set<string>>(new Set());
  // crosshair 订阅清理函数
  const crosshairUnsubRef = useRef<(() => void) | null>(null);
  // 上一次数据条数，仅在条数变化时执行 fitContent，避免大数据量下频繁重排
  const prevDataLengthRef = useRef<number>(0);
  // 当前数据条数（用于可见范围锁定订阅回调读取）
  const dataLengthRef = useRef<number>(0);
  // 当前挂载 markers 的 series 引用（Effect #2/#3 共享，用于判断是否需要 re-attach）
  const seriesRef = useRef<ISeriesApi<SeriesType> | null>(null);
  // onCrosshairUpdate 回调 ref（避免因引用变化导致 chart 重建）
  const onCrosshairUpdateRef = useRef<typeof onCrosshairUpdate>(onCrosshairUpdate);
  const onChartReadyRef = useRef<typeof onChartReady>(onChartReady);
  // 昨收基准线（分时图用）
  const prevCloseLineRef = useRef<import('lightweight-charts').IPriceLine | null>(null);

  // 始终保持 ref 与最新 props 同步
  onCrosshairUpdateRef.current = onCrosshairUpdate;
  onChartReadyRef.current = onChartReady;

  // 初始化 chart（仅 marketId/height/width/crosshairMagnet 变化时重建）
  // onCrosshairUpdate / onChartReady 通过 ref 访问，避免引用变化触发重建
  useEffect(() => {
    if (!containerRef.current) return;
    setError(null);
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const themeColors = resolveChartColors(market);
      const chart = chartCoreRef.current.attach(containerRef.current, {
        width: width ?? containerRef.current.clientWidth,
        height,
        bgColor: themeColors.bgColor,
        textColor: themeColors.textColor,
        gridColor: themeColors.gridColor,
        crosshairMode: crosshairMagnet ? CrosshairMode.Magnet : CrosshairMode.Normal,
      });

      // 挂载 CrosshairManager（新 API：attach + subscribe）
      crosshairMgrRef.current.attach(chart, containerRef.current);

      // 挂载 PaneManager
      paneMgrRef.current.attach(chart);

      // 主图固定高度模式（UE5 风格：每个子面板固定像素，父容器高度 = 子元素之和）
      if (mainPaneHeight !== undefined && mainPaneHeight > 0) {
        paneMgrRef.current.setPaneHeight(0, mainPaneHeight);
      }

      // 挂载 IndependentIndicatorManager（依赖 PaneManager + CrosshairManager）
      independentIndMgrRef.current.attach(
        chart,
        paneMgrRef.current,
        crosshairMgrRef.current,
      );

      if (labelsRef.current || timeLabelRef.current || onCrosshairUpdateRef.current) {
        crosshairUnsubRef.current = crosshairMgrRef.current.subscribe(
          (data: CrosshairDataPoint | null, labels: CrosshairLabelItem[]) => {
            // 更新跟随标签组件
            labelsRef.current?.update(labels);
            // 更新底部时间标签
            if (data && data.cursorPoint) {
              timeLabelRef.current?.update(data.time_key, data.cursorPoint.x);
            } else {
              timeLabelRef.current?.update(null, null);
            }
            // 通知父组件（通过 ref，避免依赖变化触发重建）
            onCrosshairUpdateRef.current?.(data);
          },
        );
      }

      // 通知父组件：chart 实例已就绪（通过 ref 调用）
      onChartReadyRef.current?.(chart);

      // 左滑锁定：持续订阅可见范围变化，防止用户拖拽导致右侧空白
      const handleVisibleRangeChange = () => {
        clampVisibleRange(chart, dataLengthRef.current);
      };
      chart.timeScale().subscribeVisibleLogicalRangeChange(handleVisibleRangeChange);

      // 触发下游 Effect 重新初始化（series / markers / indicators）
      setChartGeneration((g) => g + 1);

      return () => {
        try {
          chart.timeScale().unsubscribeVisibleLogicalRangeChange(handleVisibleRangeChange);
        } catch {
          // chart 已销毁时忽略
        }
        crosshairUnsubRef.current = null;
        independentIndMgrRef.current.detach();
        paneMgrRef.current.detach();
        crosshairMgrRef.current.detach();
        markerMgrRef.current.detach();
        registeredProviderIdsRef.current.clear();
        registeredOverlayIdsRef.current.clear();
        registeredOverlayIndicatorIdsRef.current.clear();
        overlayMgrRef.current.detach();
        volumeMgrRef.current.detach();
        mainSeriesMgrRef.current.detach();
        chartCoreRef.current.detach();
      };
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [marketId, height, width, crosshairMagnet, timeScaleKey]);

  // Effect #1.5：主图固定高度动态调整（不重建 chart，直接修改 pane 高度）
  useEffect(() => {
    if (mainPaneHeight === undefined || mainPaneHeight <= 0) return;
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    paneMgrRef.current.setPaneHeight(0, mainPaneHeight);
  }, [mainPaneHeight]);

  // Effect #1.6：副图默认高度动态调整
  useEffect(() => {
    if (subPaneHeight === undefined || subPaneHeight <= 0) return;
    independentIndMgrRef.current.setDefaultPaneHeight(subPaneHeight);
  }, [subPaneHeight]);

  // ── 内部辅助函数 ────────────────────────────────────────────

  /**
   * 同步 overlay series 到 CrosshairManager（增量注册/注销）。
   * 仅 Effect #3 调用，确保数据更新后 crosshair 注册与实际 series 一致。
   */
  const syncOverlayCrosshairRegistration = (): void => {
    const allOverlays = overlayMgrRef.current.getAllLines();
    const currentNames = new Set(allOverlays.map((o) => o.name));
    // 移除不再存在的
    for (const name of registeredOverlayIdsRef.current) {
      if (!currentNames.has(name)) {
        crosshairMgrRef.current.unregisterSeries(name);
        registeredOverlayIdsRef.current.delete(name);
      }
    }
    // 注册新增的
    for (const { name, series, color } of allOverlays) {
      if (!registeredOverlayIdsRef.current.has(name)) {
        crosshairMgrRef.current.registerSeries(name, series, name, color, 'OVERLAY');
        registeredOverlayIdsRef.current.add(name);
      }
    }
  };

  /**
   * 同步 marker providers：增量注册新增 provider + 更新所有 provider 数据 + 移除不再存在的 provider。
   * 仅 Effect #3 调用，统一负责 marker 数据更新。
   */
  const syncMarkerProviders = (): void => {
    // V2 风格 trade markers
    tradeProviderRef.current.setMarkers(markers);
    if (!registeredProviderIdsRef.current.has(tradeProviderRef.current.id)) {
      markerMgrRef.current.register(tradeProviderRef.current);
      registeredProviderIdsRef.current.add(tradeProviderRef.current.id);
    } else {
      markerMgrRef.current.updateProvider(tradeProviderRef.current.id);
    }
    // V3 风格领域 providers
    for (const provider of markerProviders) {
      if (!registeredProviderIdsRef.current.has(provider.id)) {
        markerMgrRef.current.register(provider);
        registeredProviderIdsRef.current.add(provider.id);
      } else {
        markerMgrRef.current.updateProvider(provider.id);
      }
    }
    // 移除不再存在的外部 provider（trade provider 始终保留）
    const currentIds = new Set(markerProviders.map((p) => p.id));
    currentIds.add(tradeProviderRef.current.id);
    for (const id of registeredProviderIdsRef.current) {
      if (!currentIds.has(id)) {
        markerMgrRef.current.unregister(id);
        registeredProviderIdsRef.current.delete(id);
      }
    }
  };

  // Effect #2：Series 生命周期（chartType/marketId/showVolume/chartGeneration 变化时）
  //   仅负责 series 创建/销毁、manager attach/detach、markers 插件 attach、涨跌色设置
  //   不设置任何数据，数据统一由 Effect #3 负责
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const themeColors = resolveChartColors(market);
      const adapter = ChartTypeRegistry.get(chartType);

      // 主图 series（传空数组，数据由 Effect #3 统一设置）
      const series = mainSeriesMgrRef.current.attach(chart, adapter, []);

      // 设置主图 series 到 CrosshairManager（用于提取 OHLCV）
      crosshairMgrRef.current.setMainSeries(series);

      // 仅当 series 引用变化时才 re-attach markers 插件（防止多个插件实例叠加）
      if (seriesRef.current !== series) {
        markerMgrRef.current.attach(chart, series);
        seriesRef.current = series;
        // series 变化时清除注册跟踪，强制全量重新注册
        registeredProviderIdsRef.current.clear();
      }

      // 修复 B9：按市场配置应用涨跌色（v3.2：使用主题感知的 CSS 变量解析色）
      if (chartType === 'candlestick' || chartType === 'heikin_ashi' || chartType === 'hollow_candle') {
        (
          series as unknown as {
            applyOptions: (opts: Record<string, unknown>) => void;
          }
        ).applyOptions({
          upColor: themeColors.up,
          downColor: themeColors.down,
          borderUpColor: themeColors.up,
          borderDownColor: themeColors.down,
          wickUpColor: themeColors.up,
          wickDownColor: themeColors.down,
        });
      }

      // 分时图/面积图/折线图：使用主题 accent 色
      if (chartType === 'timeshare' || chartType === 'area' || chartType === 'line') {
        const accentColor = readCssVar('--accent', 'hsl(38 92% 50%)');
        const textTertiary = readCssVar('--text-tertiary', 'hsl(220 10% 50%)');
        (
          series as unknown as {
            applyOptions: (opts: Record<string, unknown>) => void;
          }
        ).applyOptions({
          lineColor: accentColor,
          topColor: chartType === 'timeshare'
            ? `hsla(38, 92%, 50%, 0.15)`
            : `${accentColor}26`,
          bottomColor: 'transparent',
          priceLineVisible: !isTimeSharing,
        });

        // 分时图：创建昨收基准线
        if (isTimeSharing && prevClosePrice != null) {
          // 先移除旧的基准线
          if (prevCloseLineRef.current) {
            try {
              (series as unknown as { removePriceLine: (line: unknown) => void })
                .removePriceLine(prevCloseLineRef.current);
            } catch { /* ignore */ }
          }
          // 创建新的昨收基准线（虚线）
          prevCloseLineRef.current = (series as unknown as {
            createPriceLine: (opts: Record<string, unknown>) => import('lightweight-charts').IPriceLine;
          }).createPriceLine({
            price: prevClosePrice,
            color: textTertiary,
            lineWidth: 1,
            lineStyle: 2, // LineStyle.Dashed = 2
            axisLabelVisible: true,
            title: '昨收',
          });
        }
      } else {
        // 非分时图：移除昨收基准线
        if (prevCloseLineRef.current) {
          try {
            (series as unknown as { removePriceLine: (line: unknown) => void })
              .removePriceLine(prevCloseLineRef.current);
          } catch { /* ignore */ }
          prevCloseLineRef.current = null;
        }
      }

      // 成交量副图（传空数组，数据由 Effect #3 统一设置）
      if (adapter.showVolume && showVolume) {
        volumeMgrRef.current.attach(chart, [], {
          volumeUp: themeColors.volumeUp,
          volumeDown: themeColors.volumeDown,
        });
      } else {
        volumeMgrRef.current.detach();
      }

      // 叠加线 manager attach（不设数据，数据由 Effect #3 统一设置）
      overlayMgrRef.current.attach(chart);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [chartType, marketId, showVolume, chartGeneration, isTimeSharing, prevClosePrice]);

  // Effect #3：数据更新（data/overlayLines/markers/markerProviders/chartType 变化时）
  //   统一负责所有数据更新：主图/成交量/叠加线/指标/markers/crosshair 注册/视口调整
  //   不重建 series 或 markers 插件实例（生命周期由 Effect #2 负责）
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    dataLengthRef.current = data.length;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const adapter = ChartTypeRegistry.get(chartType);

      // 数据条数变化时，先记录旧视口状态（用于智能视口保持）
      const prevLength = prevDataLengthRef.current;
      let prevRange: LogicalRange | null = null;
      if (prevLength > 0 && data.length !== prevLength) {
        prevRange = chart.timeScale().getVisibleLogicalRange();
      }

      // 更新主图数据
      mainSeriesMgrRef.current.setData(data);

      // 更新成交量副图数据（VolumeManager 内部复用 series）
      if (adapter.showVolume && showVolume) {
        const themeColors = resolveChartColors(market);
        volumeMgrRef.current.setData(data, {
          volumeUp: themeColors.volumeUp,
          volumeDown: themeColors.volumeDown,
        });
      }

      // 更新叠加线配置与数据
      overlayMgrRef.current.setLines(overlayLines);

      // 更新 overlay 指标和独立指标的数据源
      overlayMgrRef.current.setBars(data, indicatorCacheKey);
      independentIndMgrRef.current.setData(data, indicatorCacheKey);

      // 同步 overlay series 到 CrosshairManager（增量）
      syncOverlayCrosshairRegistration();

      // 同步 marker providers：增量注册 + 更新数据 + 刷新
      syncMarkerProviders();

      // 数据条数变化时的视口处理（智能视口保持）
      if (data.length !== prevDataLengthRef.current) {
        prevDataLengthRef.current = data.length;

        if (prevLength === 0) {
          // 首次加载：fitContent 显示全部
          chart.timeScale().fitContent();
        } else if (prevRange && data.length > 0) {
          // 非首次加载：根据旧视口的右边界比例决定新视口位置
          const rightRatio = prevRange.to / (prevLength - 1);

          if (rightRatio >= 0.95) {
            // 用户在看最新数据（右边界贴近最新一根）：fitContent 保持右对齐
            chart.timeScale().fitContent();
          } else {
            // 用户在看历史数据：按比例保持右边界位置
            const newTo = Math.floor(rightRatio * (data.length - 1));
            const viewWidth = prevRange.to - prevRange.from;
            const newFrom = Math.max(0, newTo - viewWidth);
            chart.timeScale().setVisibleLogicalRange({
              from: newFrom,
              to: newTo,
            } as LogicalRange);
          }
        }
      }

      // 锁定可见范围，防止右滑出现空白
      clampVisibleRange(chart, data.length);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [data, overlayLines, markers, markerProviders, chartType, chartGeneration, showVolume, indicatorCacheKey]);

  // Effect #4：指标状态同步（indicators 或 chart 重建时增删 overlay + independent 指标）
  // 优化：independent 指标使用 applyConfig 批量处理，减少多次 layout
  //       overlay 指标采用先收集变化再批量应用的策略
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    try {
      // ── 1. 独立指标：批量应用（一次性处理增删改，减少 layout 次数） ──
      independentIndMgrRef.current.applyConfig(
        indicators.map((i) => ({
          type: i.type,
          params: i.params,
          enabled: i.enabled,
        })),
      );

      // ── 2. 叠加指标：增量更新（先收集，再应用） ──
      const overlayTarget = new Map<string, number[]>();
      for (const indicator of indicators) {
        const definition = IndicatorRegistry.get(indicator.type);
        if (definition && definition.category === 'overlay' && indicator.enabled) {
          overlayTarget.set(indicator.type, indicator.params);
        }
      }

      // 移除不再启用的 overlay 指标
      for (const id of overlayMgrRef.current.getEnabledOverlayIndicators()) {
        if (!overlayTarget.has(id)) {
          overlayMgrRef.current.removeOverlayIndicator(id);
        }
      }

      // 新增或更新 overlay 指标
      for (const [id, params] of overlayTarget.entries()) {
        overlayMgrRef.current.addOverlayIndicator(id, params);
      }

      // ── 3. 同步 overlay indicator series 到 CrosshairManager（增量） ──
      const allIndSeries = overlayMgrRef.current.getAllIndicatorSeries();
      const currentIndIds = new Set(
        allIndSeries.map((s) => `${s.indicatorId}_${s.name}`),
      );
      // 移除不再存在的
      for (const id of registeredOverlayIndicatorIdsRef.current) {
        if (!currentIndIds.has(id)) {
          crosshairMgrRef.current.unregisterSeries(id);
          registeredOverlayIndicatorIdsRef.current.delete(id);
        }
      }
      // 注册新增的
      for (const { name, series, color, indicatorId } of allIndSeries) {
        const id = `${indicatorId}_${name}`;
        if (!registeredOverlayIndicatorIdsRef.current.has(id)) {
          crosshairMgrRef.current.registerSeries(
            id,
            series,
            name,
            color,
            indicatorId,
          );
          registeredOverlayIndicatorIdsRef.current.add(id);
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [indicators, chartGeneration]);

  // 实时更新最后一根 K 线（v2.1 方式 C：不重建 chart，直接 series.update）
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart || !realtimeBar) return;
    try {
      mainSeriesMgrRef.current.updateRealtimeBar(realtimeBar);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [realtimeBar]);

  // 切换股票时重置 crosshair 位置，避免显示旧股票的价格数据
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart || !symbolKey) return;
    try {
      chart.clearCrosshairPosition();
      // 同时通知 crosshair 订阅者数据已清空
      onCrosshairUpdateRef.current?.(null);
    } catch {
      // chart 已销毁时忽略
    }
  }, [symbolKey]);

  // 显示样式变化时通过 applyOptions 增量更新（不重建 chart）
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    try {
      const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
      const themeColors = resolveChartColors(market);
      chart.applyOptions({
        crosshair: {
          mode: crosshairMagnet ? CrosshairMode.Magnet : CrosshairMode.Normal,
        },
        grid: {
          vertLines: { color: themeColors.gridColor, visible: showGrid },
          horzLines: { color: themeColors.gridColor, visible: showGrid },
        },
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [showGrid, crosshairMagnet, marketId]);

  // Effect #5：主题变更监听（不重建 chart，通过 applyOptions 增量更新颜色）
  // 由 ThemeProvider 派发的 'lianghua:theme-change' CustomEvent 触发
  // 重新读取 CSS 变量并 applyOptions 到 chart / mainSeries / volume
  useEffect(() => {
    const chart = chartCoreRef.current.get();
    if (!chart) return;
    const handleThemeChange = () => {
      try {
        const market =
          MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
        const themeColors = resolveChartColors(market);
        // 更新 chart 背景色 + 文字色 + 网格色
        chart.applyOptions({
          layout: {
            background: { color: themeColors.bgColor },
            textColor: themeColors.textColor,
          },
          grid: {
            vertLines: { color: themeColors.gridColor },
            horzLines: { color: themeColors.gridColor },
          },
        });
        // 更新主图 series 涨跌色
        const series = seriesRef.current;
        if (series && (chartType === 'candlestick' || chartType === 'heikin_ashi' || chartType === 'hollow_candle')) {
          (
            series as unknown as {
              applyOptions: (opts: Record<string, unknown>) => void;
            }
          ).applyOptions({
            upColor: themeColors.up,
            downColor: themeColors.down,
            borderUpColor: themeColors.up,
            borderDownColor: themeColors.down,
            wickUpColor: themeColors.up,
            wickDownColor: themeColors.down,
          });
        }
        // 更新分时图/面积图颜色
        if (series && (chartType === 'timeshare' || chartType === 'area' || chartType === 'line')) {
          const accentColor = readCssVar('--accent', 'hsl(38 92% 50%)');
          (
            series as unknown as {
              applyOptions: (opts: Record<string, unknown>) => void;
            }
          ).applyOptions({
            lineColor: accentColor,
            topColor: chartType === 'timeshare'
              ? `hsla(38, 92%, 50%, 0.15)`
              : `${accentColor}26`,
          });
          // 更新昨收基准线颜色
          if (prevCloseLineRef.current && isTimeSharing) {
            const textTertiary = readCssVar('--text-tertiary', 'hsl(220 10% 50%)');
            (prevCloseLineRef.current as unknown as {
              applyOptions: (opts: Record<string, unknown>) => void;
            }).applyOptions({ color: textTertiary });
          }
        }
        // 更新成交量颜色（VolumeManager 内部会重新着色已存在的 series）
        if (volumeMgrRef.current) {
          volumeMgrRef.current.setColors({
            volumeUp: themeColors.volumeUp,
            volumeDown: themeColors.volumeDown,
          });
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    };
    window.addEventListener('lianghua:theme-change', handleThemeChange as EventListener);
    return () => {
      window.removeEventListener('lianghua:theme-change', handleThemeChange as EventListener);
    };
  }, [marketId, chartType, chartGeneration, isTimeSharing]);

  // ResizeObserver：监听容器宽度变化（左右拖拽分隔条时自动 resize）
  // 依据 docs/ui/UI 布局重构0624.md — KLineChartEngine 添加 ResizeObserver
  useEffect(() => {
    const container = containerRef.current;
    const chart = chartCoreRef.current.get();
    if (!container || !chart) return;

    const resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width: newWidth, height: newHeight } = entry.contentRect;
        if (newWidth > 0 && newHeight > 0) {
          try {
            chartCoreRef.current.resize(newWidth, newHeight);
          } catch {
            // chart 已销毁时忽略
          }
        }
      }
    });

    resizeObserver.observe(container);
    return () => {
      resizeObserver.disconnect();
    };
  }, [chartGeneration]);

  if (error) {
    return (
      <div className="flex h-full w-full items-center justify-center p-2 text-xs text-destructive">
        KLine engine error: {error}
      </div>
    );
  }
  return (
    <div ref={containerRef} className="h-full w-full relative" style={{ height }}>
      <CrosshairLabels ref={labelsRef} />
      <CrosshairTimeLabel ref={timeLabelRef} />
    </div>
  );
};

export default KLineChartEngine;
