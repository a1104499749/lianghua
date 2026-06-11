import { describe, it, expect, vi } from 'vitest';
import { IndicatorRenderer } from '../core/IndicatorRenderer';
import type { IChartApi, ISeriesApi, LineData, Time } from 'lightweight-charts';
import type { IndicatorLineSeries } from '../useIndicatorCalculation';

// Mock lightweight-charts
vi.mock('lightweight-charts', () => ({
  LineSeries: {},
  LineStyle: { Solid: 0 },
}));

describe('IndicatorRenderer', () => {
  let mockChart: any;
  let mockSeriesMap: Map<string, any>;
  let mockSeries: any;

  beforeEach(() => {
    mockSeries = {
      setData: vi.fn(),
      applyOptions: vi.fn(),
    };

    mockChart = {
      addSeries: vi.fn(() => mockSeries),
      removeSeries: vi.fn(),
    };

    mockSeriesMap = new Map();
    vi.clearAllMocks();
  });

  describe('renderOverlayLines', () => {
    it('should create new line series for overlay indicators', () => {
      const overlayLines: IndicatorLineSeries[] = [
        {
          id: 'MA_5',
          indicatorId: 'MA',
          label: 'MA5',
          color: '#F59E0B',
          data: [
            { time_key: '2024-02-26', value: 100 },
            { time_key: '2024-02-27', value: 105 },
          ],
        },
      ];

      const result = IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);

      expect(mockChart.addSeries).toHaveBeenCalledTimes(1);
      expect(mockChart.addSeries).toHaveBeenCalledWith(
        {},
        expect.objectContaining({
          color: '#F59E0B',
          lineWidth: 1,
          lineStyle: 0, // LineStyle.Solid
        })
      );
      expect(mockSeries.setData).toHaveBeenCalledTimes(1);
      expect(result.has('MA_5')).toBe(true);
    });

    it('should update existing series if already in map', () => {
      const existingSeries = {
        setData: vi.fn(),
        applyOptions: vi.fn(),
      };
      mockSeriesMap.set('MA_5', existingSeries);

      const overlayLines: IndicatorLineSeries[] = [
        {
          id: 'MA_5',
          indicatorId: 'MA',
          label: 'MA5',
          color: '#DifferentColor',
          data: [
            { time_key: '2024-02-26', value: 100 },
          ],
        },
      ];

      IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);

      expect(mockChart.addSeries).not.toHaveBeenCalled();
      expect(existingSeries.applyOptions).toHaveBeenCalledWith({
        color: '#DifferentColor',
      });
      expect(existingSeries.setData).toHaveBeenCalledTimes(1);
    });

    it('should remove inactive series', () => {
      const existingSeries1 = { setData: vi.fn(), applyOptions: vi.fn() };
      const existingSeries2 = { setData: vi.fn(), applyOptions: vi.fn() };
      mockSeriesMap.set('MA_5', existingSeries1);
      mockSeriesMap.set('EMA_10', existingSeries2);

      const overlayLines: IndicatorLineSeries[] = [
        {
          id: 'MA_5',
          indicatorId: 'MA',
          label: 'MA5',
          color: '#F59E0B',
          data: [{ time_key: '2024-02-26', value: 100 }],
        },
      ];

      IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);

      expect(mockChart.removeSeries).toHaveBeenCalledWith(existingSeries2);
      expect(mockSeriesMap.has('EMA_10')).toBe(false);
      expect(mockSeriesMap.has('MA_5')).toBe(true);
    });

    it('should transform time_key using toLwcTime (daily)', () => {
      const overlayLines: IndicatorLineSeries[] = [
        {
          id: 'MA_5',
          indicatorId: 'MA',
          label: 'MA5',
          color: '#F59E0B',
          data: [
            { time_key: '2024-02-26', value: 100 },
            { time_key: '2024-02-27', value: 105 },
          ],
        },
      ];

      IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);

      expect(mockSeries.setData).toHaveBeenCalledWith([
        { time: '2024-02-26', value: 100 },
        { time: '2024-02-27', value: 105 },
      ]);
    });

    it('should transform time_key using toLwcTime (intraday)', () => {
      const overlayLines: IndicatorLineSeries[] = [
        {
          id: 'MA_5',
          indicatorId: 'MA',
          label: 'MA5',
          color: '#F59E0B',
          data: [
            { time_key: '2024-02-26T09:30:00', value: 100 },
            { time_key: '2024-02-26T10:00:00', value: 105 },
          ],
        },
      ];

      IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);

      const setDataCall = mockSeries.setData.mock.calls[0][0];
      expect(typeof setDataCall[0].time).toBe('number'); // Intraday should be number
      expect(setDataCall[0].value).toBe(100);
    });

    it('should handle empty overlay lines', () => {
      const result = IndicatorRenderer.renderOverlayLines(mockChart as any, [], mockSeriesMap);

      expect(mockChart.addSeries).not.toHaveBeenCalled();
      expect(result.size).toBe(0);
    });

    it('should handle series removal error gracefully', () => {
      const existingSeries = { setData: vi.fn(), applyOptions: vi.fn() };
      mockSeriesMap.set('OLD_INDICATOR', existingSeries);
      mockChart.removeSeries.mockImplementation(() => {
        throw new Error('Series already removed');
      });

      const overlayLines: IndicatorLineSeries[] = [];

      expect(() => {
        IndicatorRenderer.renderOverlayLines(mockChart as any, overlayLines, mockSeriesMap);
      }).not.toThrow();

      expect(mockSeriesMap.has('OLD_INDICATOR')).toBe(false);
    });
  });

  describe('resolveColor', () => {
    it('should resolve color for MA indicator', () => {
      const color = IndicatorRenderer.resolveColor('MA', 0);
      expect(color).toBe('#F59E0B');
    });

    it('should resolve color for EMA indicator', () => {
      const color = IndicatorRenderer.resolveColor('EMA', 0);
      expect(color).toBe('#F59E0B');
    });

    it('should return default color for unknown indicator', () => {
      const color = IndicatorRenderer.resolveColor('UNKNOWN' as any, 0);
      expect(color).toBe('#3B82F6');
    });

    it('should return default color if index exceeds palette length', () => {
      const color = IndicatorRenderer.resolveColor('MA', 10);
      expect(color).toBe('#3B82F6'); // Returns default color, not cycle
    });
  });
});
