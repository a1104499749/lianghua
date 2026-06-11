import { describe, it, expect } from 'vitest';
import { CandlestickAdapter } from '../CandlestickAdapter';
import { LineAdapter } from '../LineAdapter';
import { HeikinAshiAdapter } from '../HeikinAshiAdapter';
import { HollowCandleAdapter } from '../HollowCandleAdapter';
import { OHLCBarAdapter } from '../OHLCBarAdapter';
import { AreaAdapter } from '../AreaAdapter';
import { TimeShareAdapter } from '../TimeShareAdapter';
import type { KLineDataPoint } from '@/types/kline';

// Mock KLineDataPoint data
const mockDailyData: KLineDataPoint[] = [
  {
    time_key: '2024-02-26',
    open: 100,
    high: 110,
    low: 95,
    close: 105,
    volume: 1000000,
  },
  {
    time_key: '2024-02-27',
    open: 105,
    high: 115,
    low: 100,
    close: 110,
    volume: 1200000,
  },
];

const mockIntradayData: KLineDataPoint[] = [
  {
    time_key: '2024-02-26T09:30:00',
    open: 100,
    high: 110,
    low: 95,
    close: 105,
    volume: 1000000,
  },
  {
    time_key: '2024-02-26T10:00:00',
    open: 105,
    high: 115,
    low: 100,
    close: 110,
    volume: 1200000,
  },
];

describe('Adapters - transform() uses toLwcTime() correctly', () => {
  describe('CandlestickAdapter', () => {
    it('should transform daily data with string time', () => {
      const result = CandlestickAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
      expect(result[0].open).toBe(100);
      expect(result[0].high).toBe(110);
      expect(result[0].low).toBe(95);
      expect(result[0].close).toBe(105);
    });

    it('should transform intraday data with numeric time', () => {
      const result = CandlestickAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
      expect(result[0].time).toBeGreaterThan(1700000000);
    });

    it('should handle empty data', () => {
      const result = CandlestickAdapter.transform([]);
      expect(result).toEqual([]);
    });
  });

  describe('LineAdapter', () => {
    it('should transform daily data with string time', () => {
      const result = LineAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
      expect(result[0].value).toBe(105); // close price
    });

    it('should transform intraday data with numeric time', () => {
      const result = LineAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });
  });

  describe('HeikinAshiAdapter', () => {
    it('should transform daily data with HA calculation', () => {
      const result = HeikinAshiAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
      // HA_Close = (100 + 110 + 95 + 105) / 4 = 102.5
      expect(result[0].close).toBe(102.5);
    });

    it('should transform intraday data with numeric time', () => {
      const result = HeikinAshiAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });

    it('should handle empty data', () => {
      const result = HeikinAshiAdapter.transform([]);
      expect(result).toEqual([]);
    });
  });

  describe('HollowCandleAdapter', () => {
    it('should transform daily data with string time', () => {
      const result = HollowCandleAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
    });

    it('should transform intraday data with numeric time', () => {
      const result = HollowCandleAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });
  });

  describe('OHLCBarAdapter', () => {
    it('should transform daily data with string time', () => {
      const result = OHLCBarAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
    });

    it('should transform intraday data with numeric time', () => {
      const result = OHLCBarAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });
  });

  describe('AreaAdapter', () => {
    it('should transform daily data with string time', () => {
      const result = AreaAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string');
      expect(result[0].time).toBe('2024-02-26');
      expect(result[0].value).toBe(105); // close price
    });

    it('should transform intraday data with numeric time', () => {
      const result = AreaAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });
  });

  describe('TimeShareAdapter', () => {
    it('should transform intraday data with numeric time', () => {
      const result = TimeShareAdapter.transform(mockIntradayData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('number');
    });

    it('should NOT transform daily data (time_key length 10 returns string, but timeshare should be intraday)', () => {
      // TimeShareAdapter is for intraday data, but technically the function would still work
      const result = TimeShareAdapter.transform(mockDailyData);
      expect(result).toHaveLength(2);
      expect(typeof result[0].time).toBe('string'); // Daily data returns string
      // This might be a potential issue - TimeShare should only have intraday data
    });
  });
});
