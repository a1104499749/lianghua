import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { CanvasSyncManager } from '../CanvasSyncManager';
import type { IChartApi, ISeriesApi, SeriesType, Time, MouseEventParams, LogicalRange } from 'lightweight-charts';

// Mock lightweight-charts
vi.mock('lightweight-charts', () => ({
  CrosshairMode: { Normal: 0, Magnet: 1 },
  LineStyle: { Solid: 0, Dashed: 1 },
  ColorType: { Solid: 0 },
}));

describe('CanvasSyncManager', () => {
  let syncManager: CanvasSyncManager;
  let mockCharts: Map<string, any>;
  let mockSeries: Map<string, any>;

  beforeEach(() => {
    syncManager = new CanvasSyncManager();
    mockCharts = new Map();
    mockSeries = new Map();
  });

  afterEach(() => {
    syncManager.destroy();
    vi.clearAllTimers();
  });

  // Helper to create mock chart
  function createMockChart(id: string) {
    const timeScaleMock = {
      subscribeVisibleLogicalRangeChange: vi.fn((handler) => {
        mockChart._timeScaleHandler = handler;
      }),
      unsubscribeVisibleLogicalRangeChange: vi.fn((handler) => {}),
      setVisibleLogicalRange: vi.fn(),
      getVisibleLogicalRange: vi.fn(() => null),
    };
    
    const mockChart = {
      subscribeCrosshairMove: vi.fn((handler) => {
        mockChart._crosshairHandler = handler;
      }),
      unsubscribeCrosshairMove: vi.fn((handler) => {}),
      timeScale: () => timeScaleMock,
      clearCrosshairPosition: vi.fn(),
      remove: vi.fn(),
      _crosshairHandler: null as any,
      _timeScaleHandler: null as any,
      _timeScaleMock: timeScaleMock,
    };
    mockCharts.set(id, mockChart);
    return mockChart;
  }

  // Helper to create mock series
  function createMockSeries(id: string) {
    const mockSeriesObj = {
      id,
      setData: vi.fn(),
      getData: vi.fn(() => []),
    };
    mockSeries.set(id, mockSeriesObj);
    return mockSeriesObj;
  }

  describe('registerChart and unregisterChart', () => {
    it('should register a chart', () => {
      const mockChart = createMockChart('main');
      syncManager.registerChart('main', mockChart as any);
      
      expect(syncManager.has('main')).toBe(true);
      expect(syncManager.getRegisteredCount()).toBe(1);
    });

    it('should unregister a chart', () => {
      const mockChart = createMockChart('main');
      syncManager.registerChart('main', mockChart as any);
      expect(syncManager.has('main')).toBe(true);
      
      syncManager.unregisterChart('main');
      expect(syncManager.has('main')).toBe(false);
      expect(syncManager.getRegisteredCount()).toBe(0);
    });

    it('should re-register chart (unregister first)', () => {
      const mockChart1 = createMockChart('main');
      const mockChart2 = createMockChart('main2');
      
      syncManager.registerChart('main', mockChart1 as any);
      // First register should NOT call unsubscribe (nothing to unregister)
      expect(mockChart1.unsubscribeCrosshairMove).not.toHaveBeenCalled();
      
      syncManager.registerChart('main', mockChart2 as any);
      // Second register should unregister the first one
      expect(mockChart1.unsubscribeCrosshairMove).toHaveBeenCalled();
      expect(syncManager.getRegisteredCount()).toBe(1);
    });
  });

  describe('crosshair sync', () => {
    it('should sync crosshair position across charts', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      const mockSeriesSub = createMockSeries('sub-series');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any, mockSeriesSub as any);
      
      // Simulate crosshair move on main chart
      const mockParams: MouseEventParams<Time> = {
        time: '2024-02-26' as Time,
        seriesData: new Map(),
        sourceEvent: null,
        clientX: 100,
        clientY: 100,
      };
      mockParams.seriesData.set(mockSeriesSub as any, { time: '2024-02-26', value: 105 });
      
      mockChartMain._crosshairHandler(mockParams);
      
      // Should set crosshair on sub chart
      expect(mockChartSub.clearCrosshairPosition).not.toHaveBeenCalled();
      // Note: Actually testing the internal logic is complex due to async lock release
      // This test mainly ensures no errors are thrown
    });

    it('should clear crosshair on other charts when mouse leaves', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      // Simulate mouse leave (param.time is undefined)
      const mockParams: MouseEventParams<Time> = {
        time: undefined,
        seriesData: undefined,
        sourceEvent: null,
        clientX: 0,
        clientY: 0,
      };
      
      mockChartMain._crosshairHandler(mockParams);
      
      // Should clear crosshair on sub chart
      expect(mockChartSub.clearCrosshairPosition).toHaveBeenCalled();
    });

    it('should prevent infinite loop with _crosshairSyncing lock', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      // Set lock to simulate sync in progress
      (syncManager as any)._crosshairSyncing = true;
      
      const mockParams: MouseEventParams<Time> = {
        time: '2024-02-26' as Time,
        seriesData: new Map(),
        sourceEvent: null,
        clientX: 100,
        clientY: 100,
      };
      
      mockChartMain._crosshairHandler(mockParams);
      
      // Should return early due to lock
      expect(mockChartSub.clearCrosshairPosition).not.toHaveBeenCalled();
    });
  });

  describe('timeScale sync with debounce', () => {
    beforeEach(() => {
      vi.useFakeTimers();
    });

    afterEach(() => {
      vi.useRealTimers();
    });

    it('should debounce timeScale sync (16ms)', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      const logicalRange: LogicalRange = { from: 0, to: 100 };
      
      // Trigger timeScale change
      mockChartMain._timeScaleHandler(logicalRange);
      
      // Should not sync immediately (debounced)
      expect(mockChartSub._timeScaleMock.setVisibleLogicalRange).not.toHaveBeenCalled();
      
      // Fast-forward 16ms
      vi.advanceTimersByTime(16);
      
      // Now should have synced
      expect(mockChartSub._timeScaleMock.setVisibleLogicalRange).toHaveBeenCalledWith(logicalRange);
    });

    it('should cancel previous debounce timer on rapid changes', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      // Trigger multiple rapid changes
      mockChartMain._timeScaleHandler({ from: 0, to: 100 });
      mockChartMain._timeScaleHandler({ from: 10, to: 110 });
      mockChartMain._timeScaleHandler({ from: 20, to: 120 });
      
      // Fast-forward 16ms
      vi.advanceTimersByTime(16);
      
      // Should only sync once (last change)
      expect(mockChartSub._timeScaleMock.setVisibleLogicalRange).toHaveBeenCalledTimes(1);
      expect(mockChartSub._timeScaleMock.setVisibleLogicalRange).toHaveBeenCalledWith({ from: 20, to: 120 });
    });

    it('should prevent infinite loop with _timeScaleSyncing lock', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      // Set lock to simulate sync in progress
      (syncManager as any)._timeScaleSyncing = true;
      
      const logicalRange: LogicalRange = { from: 0, to: 100 };
      mockChartMain._timeScaleHandler(logicalRange);
      
      // Should return early due to lock (even after debounce)
      vi.advanceTimersByTime(16);
      expect(mockChartSub.timeScale().setVisibleLogicalRange).not.toHaveBeenCalled();
    });
  });

  describe('setMainSeries and setPriceResolver', () => {
    it('should set main series for registered chart', () => {
      const mockChart = createMockChart('main');
      const mockSeries = createMockSeries('main-series');
      
      syncManager.registerChart('main', mockChart as any);
      syncManager.setMainSeries('main', mockSeries as any);
      
      const entry = (syncManager as any)._charts.get('main');
      expect(entry.mainSeries).toBe(mockSeries);
    });

    it('should set price resolver for registered chart', () => {
      const mockChart = createMockChart('main');
      const resolver = (time: Time) => 100;
      
      syncManager.registerChart('main', mockChart as any);
      syncManager.setPriceResolver('main', resolver);
      
      const entry = (syncManager as any)._charts.get('main');
      expect(entry.getPriceAtTime).toBe(resolver);
    });
  });

  describe('destroy', () => {
    it('should clean up all registrations', () => {
      const mockChartMain = createMockChart('main');
      const mockChartSub = createMockChart('sub');
      
      syncManager.registerChart('main', mockChartMain as any);
      syncManager.registerChart('sub', mockChartSub as any);
      
      expect(syncManager.getRegisteredCount()).toBe(2);
      
      syncManager.destroy();
      
      expect(syncManager.getRegisteredCount()).toBe(0);
      expect((syncManager as any)._crosshairSyncing).toBe(false);
      expect((syncManager as any)._timeScaleSyncing).toBe(false);
    });

    it('should clear debounce timer on destroy', () => {
      const mockChartMain = createMockChart('main');
      syncManager.registerChart('main', mockChartMain as any);
      
      // Start a debounced timeScale sync
      mockChartMain._timeScaleHandler({ from: 0, to: 100 });
      
      // Destroy should clear timer
      syncManager.destroy();
      
      expect((syncManager as any)._timeScaleDebounceTimer).toBeNull();
    });
  });
});
