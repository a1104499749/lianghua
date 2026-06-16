/**
 * Unit tests for the 7 ChartTypeAdapters.
 * Migrated from V2 kline/adapters/__tests__/adapters.test.ts.
 * Pure-function tests — no DOM, no lightweight-charts instance needed.
 */
import { describe, expect, it } from 'vitest';
import { AreaAdapter } from '../AreaAdapter';
import { CandlestickAdapter } from '../CandlestickAdapter';
import { ChartTypeRegistry } from '../ChartTypeRegistry';
import { HeikinAshiAdapter } from '../HeikinAshiAdapter';
import { HollowCandleAdapter } from '../HollowCandleAdapter';
import { LineAdapter } from '../LineAdapter';
import { OHLCBarAdapter } from '../OHLCBarAdapter';
import { TimeShareAdapter } from '../TimeShareAdapter';
// Side-effect import: triggers all 7 adapter self-registrations
import '../index';
import type { KLineDataPoint } from '../../types';

const sample: KLineDataPoint[] = [
  { time_key: '2024-01-01', open: 100, high: 105, low: 99, close: 104, volume: 1000 },
  { time_key: '2024-01-02', open: 104, high: 108, low: 103, close: 107, volume: 1500 },
  { time_key: '2024-01-03', open: 107, high: 109, low: 106, close: 108, volume: 1200 },
];

describe('ChartTypeRegistry self-registration', () => {
  it('all 7 adapters are registered', () => {
    const all = ChartTypeRegistry.getAll();
    expect(all).toHaveLength(7);
  });

  it('each adapter is retrievable by id', () => {
    expect(ChartTypeRegistry.get('candlestick')).toBe(CandlestickAdapter);
    expect(ChartTypeRegistry.get('line')).toBe(LineAdapter);
    expect(ChartTypeRegistry.get('heikin_ashi')).toBe(HeikinAshiAdapter);
    expect(ChartTypeRegistry.get('hollow_candle')).toBe(HollowCandleAdapter);
    expect(ChartTypeRegistry.get('ohlc_bar')).toBe(OHLCBarAdapter);
    expect(ChartTypeRegistry.get('area')).toBe(AreaAdapter);
    expect(ChartTypeRegistry.get('timeshare')).toBe(TimeShareAdapter);
  });
});

describe('CandlestickAdapter.transform', () => {
  it('produces OHLC arrays with time string for daily data', () => {
    const out = CandlestickAdapter.transform(sample);
    expect(out).toHaveLength(3);
    expect(out[0]).toMatchObject({ time: '2024-01-01', open: 100, high: 105, low: 99, close: 104 });
  });
});

describe('LineAdapter.transform', () => {
  it('produces close-price only arrays', () => {
    const out = LineAdapter.transform(sample);
    expect(out[0]).toMatchObject({ time: '2024-01-01', value: 104 });
  });
});

describe('HeikinAshiAdapter.transform', () => {
  it('produces smoothed HA candles', () => {
    const out = HeikinAshiAdapter.transform(sample);
    // HA_Close of first = (100+105+99+104)/4 = 102
    expect(out[0].close).toBe(102);
    // HA_Open of first = (100+104)/2 = 102
    expect(out[0].open).toBe(102);
    // HA_Open of second = (102+102)/2 = 102
    expect(out[1].open).toBe(102);
  });
});

describe('HollowCandleAdapter.transform', () => {
  it('produces standard OHLC arrays', () => {
    const out = HollowCandleAdapter.transform(sample);
    expect(out[0]).toMatchObject({ time: '2024-01-01', open: 100, close: 104 });
  });
});

describe('OHLCBarAdapter.transform', () => {
  it('produces standard OHLC arrays', () => {
    const out = OHLCBarAdapter.transform(sample);
    expect(out[0]).toMatchObject({ time: '2024-01-01', high: 105, low: 99 });
  });
});

describe('AreaAdapter.transform', () => {
  it('produces close-price area arrays', () => {
    const out = AreaAdapter.transform(sample);
    expect(out[0]).toMatchObject({ time: '2024-01-01', value: 104 });
  });
});

describe('TimeShareAdapter.transform', () => {
  it('produces close-price area arrays (same as Area)', () => {
    const out = TimeShareAdapter.transform(sample);
    expect(out[0]).toMatchObject({ time: '2024-01-01', value: 104 });
  });
  it('reports overlay_only compatibility', () => {
    expect(TimeShareAdapter.indicatorCompatibility).toBe('overlay_only');
  });
});
