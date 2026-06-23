import { describe, expect, it } from 'vitest';
import type { TradeMarker } from '../../types';
import { tradeMarkerToLwc } from '../TradeMarkerProvider';

describe('tradeMarkerToLwc', () => {
  it('uses BUY defaults for arrowUp marker', () => {
    const m: TradeMarker = {
      time: '2024-01-15',
      side: 'BUY',
      price: 100,
      quantity: 500,
    };
    const lwc = tradeMarkerToLwc(m);
    expect(lwc.time).toBe('2024-01-15');
    expect(lwc.position).toBe('belowBar');
    expect(lwc.shape).toBe('arrowUp');
    expect(lwc.color).toBe('#22c55e');
  });

  it('uses SELL defaults for arrowDown marker', () => {
    const m: TradeMarker = {
      time: '2024-01-16',
      side: 'SELL',
      price: 101,
      quantity: 300,
    };
    const lwc = tradeMarkerToLwc(m);
    expect(lwc.position).toBe('aboveBar');
    expect(lwc.shape).toBe('arrowDown');
    expect(lwc.color).toBe('#ef4444');
  });

  it('preserves custom color, shape and position', () => {
    const m: TradeMarker = {
      time: '2024-01-17',
      side: 'BUY',
      price: 102,
      quantity: 100,
      color: '#3b82f6',
      shape: 'circle',
      position: 'inBar',
      note: 'custom',
    };
    const lwc = tradeMarkerToLwc(m);
    expect(lwc.color).toBe('#3b82f6');
    expect(lwc.shape).toBe('circle');
    expect(lwc.position).toBe('inBar');
    expect(lwc.text).toBe('custom');
  });

  it('falls back note to side and quantity', () => {
    const m: TradeMarker = {
      time: '2024-01-18',
      side: 'SELL',
      price: 103,
      quantity: 200,
    };
    const lwc = tradeMarkerToLwc(m);
    expect(lwc.text).toBe('SELL 200');
  });
});
