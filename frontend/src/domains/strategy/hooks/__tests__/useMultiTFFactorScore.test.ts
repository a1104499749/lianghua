/**
 * useMultiTFFactorScore 单元测试
 *
 * 覆盖：
 *   - detectResonance 多周期共振检测逻辑
 */
import { describe, expect, it } from 'vitest';
import { detectResonance, type FactorScoreResponse } from '../useMultiTFFactorScore';

function makeScore(code: string, kline_type: string, score: number): FactorScoreResponse {
  return {
    code,
    kline_type,
    latest_score: {
      time_key: '2026-06-19',
      score,
      direction: score >= 3 ? 'buy' : score <= -3 ? 'sell' : 'neutral',
      factor_count: 10,
      positive_count: score > 0 ? 7 : 3,
      negative_count: score < 0 ? 7 : 3,
    },
    score_history: [],
  };
}

describe('detectResonance', () => {
  it('returns buy resonance when all periods score >= 3', () => {
    const scores = [
      makeScore('SH.600000', 'K_1M', 3),
      makeScore('SH.600000', 'K_5M', 5),
      makeScore('SH.600000', 'K_30M', 4),
      makeScore('SH.600000', 'K_DAY', 6),
    ];
    const result = detectResonance(scores);
    expect(result.type).toBe('buy');
    expect(result.strength).toBe(scores.length);
    expect(result.details).toHaveLength(scores.length);
  });

  it('returns sell resonance when all periods score <= -3', () => {
    const scores = [
      makeScore('SH.600000', 'K_1M', -3),
      makeScore('SH.600000', 'K_5M', -5),
      makeScore('SH.600000', 'K_30M', -4),
      makeScore('SH.600000', 'K_DAY', -6),
    ];
    const result = detectResonance(scores);
    expect(result.type).toBe('sell');
    expect(result.strength).toBe(scores.length);
  });

  it('returns null when scores are mixed', () => {
    const scores = [
      makeScore('SH.600000', 'K_1M', 3),
      makeScore('SH.600000', 'K_5M', -3),
      makeScore('SH.600000', 'K_30M', 4),
      makeScore('SH.600000', 'K_DAY', 6),
    ];
    const result = detectResonance(scores);
    expect(result.type).toBeNull();
    expect(result.strength).toBe(0);
  });

  it('returns null when scores are below threshold', () => {
    const scores = [
      makeScore('SH.600000', 'K_1M', 1),
      makeScore('SH.600000', 'K_5M', 2),
      makeScore('SH.600000', 'K_30M', 0),
      makeScore('SH.600000', 'K_DAY', -1),
    ];
    const result = detectResonance(scores);
    expect(result.type).toBeNull();
  });
});
