/**
 * useEvaluationStore - 因子系统评测数据 store
 *
 * 职责：
 * - 缓存当前股票所有 feature_id 的评测结果
 * - 提供评测矩阵视图
 *
 * 数据流：
 * evaluationService.listEvaluations → store → EvaluationPanel
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { KlineType, EventFeatureId } from '@/types/event';
import type {
  EventEvaluationRow,
  EvaluationMatrix,
  EvaluationMatrixRow,
  EvaluationMatrixCell,
  EvaluationSortBy,
  EvaluationDirectionFilter,
} from '@/types/evaluation';

const DEFAULT_HOLD_PERIODS = [5, 10, 20, 60];

interface EvaluationState {
  currentCode: string;
  currentKlineType: KlineType;

  /** 原始评测结果（按 sub_type 一条） */
  rows: EventEvaluationRow[];

  /** 矩阵视图 */
  matrix: EvaluationMatrix | null;

  loading: boolean;
  error: string | null;

  /** UI 选项 */
  sortBy: EvaluationSortBy;
  directionFilter: EvaluationDirectionFilter;
  selectedHoldPeriod: number;     // 默认 5

  // ── Actions ──
  setContext: (code: string, kline_type: KlineType) => void;
  setRows: (rows: EventEvaluationRow[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;

  setSortBy: (sortBy: EvaluationSortBy) => void;
  setDirectionFilter: (df: EvaluationDirectionFilter) => void;
  setSelectedHoldPeriod: (p: number) => void;

  reset: () => void;
}

const FEATURE_NAME_ZH: Record<EventFeatureId, string> = {
  ma_cross: '均线交叉',
  ma_align: '均线排列',
  volume_spike: '放量',
  consecutive: '连续阳/阴',
  gap: '跳空',
  rsi_extreme: 'RSI阈值',
  macd_cross: 'MACD交叉',
  kdj_cross: 'KDJ交叉',
  limit_move: '涨跌停',
  boll_break: '布林突破',
  ma_penetrate_3: '一阳穿三线',
  breakout_high: '突破N日新高',
};

/** direction 推断 (1=多, -1=空, 0=中性) */
function directionOfSubType(featureId: EventFeatureId, subType: string): -1 | 0 | 1 {
  if (featureId === 'ma_cross' || featureId === 'macd_cross' || featureId === 'kdj_cross') {
    if (subType.includes('golden') || subType === 'golden_cross') return 1;
    if (subType.includes('death') || subType === 'death_cross') return -1;
  }
  if (featureId === 'ma_align') {
    if (subType.includes('bull')) return 1;
    if (subType.includes('bear')) return -1;
  }
  if (featureId === 'consecutive') {
    if (subType.startsWith('n_bull')) return 1;
    if (subType.startsWith('n_bear')) return -1;
  }
  if (featureId === 'gap') {
    if (subType.startsWith('up')) return 1;
    if (subType.startsWith('down')) return -1;
  }
  if (featureId === 'rsi_extreme') {
    return subType === 'oversold' ? 1 : -1;
  }
  if (featureId === 'limit_move') {
    return subType === 'limit_up' ? 1 : -1;
  }
  if (featureId === 'boll_break') {
    return subType === 'upper_break' ? 1 : -1;
  }
  return 0;
}

export function buildMatrix(
  code: string,
  kline_type: KlineType,
  rows: EventEvaluationRow[],
  holdPeriods: number[] = DEFAULT_HOLD_PERIODS,
  sortBy: EvaluationSortBy = 'win_rate',
  directionFilter: EvaluationDirectionFilter = 'all',
): EvaluationMatrix {
  // 过滤方向
  const filtered = rows.filter((r) => {
    if (directionFilter === 'all') return true;
    const d = directionOfSubType(r.feature_id, r.sub_type);
    if (directionFilter === 'long') return d > 0;
    if (directionFilter === 'short') return d < 0;
    return true;
  });

  // 转 matrix rows
  const matrixRows: EvaluationMatrixRow[] = filtered.map((r) => {
    const cells: EvaluationMatrixCell[] = holdPeriods.map((p) => {
      const ev = r.evaluations[String(p)];
      if (!ev) {
        return {
          hold_period: p,
          sample_size: 0,
          win_rate: null,
          avg_return: null,
          is_insufficient: true,
        };
      }
      return {
        hold_period: p,
        sample_size: ev.sample_size,
        win_rate: ev.sample_insufficient ? null : ev.win_rate,
        avg_return: ev.avg_return,
        is_insufficient: ev.sample_insufficient,
      };
    });
    return {
      feature_id: r.feature_id,
      sub_type: r.sub_type,
      name_zh: FEATURE_NAME_ZH[r.feature_id] || r.feature_id,
      cells,
    };
  });

  // 排序（按选中持有期的 win_rate / sample_size / avg_return 降序）
  const sortCol = holdPeriods[0] || 5;
  matrixRows.sort((a, b) => {
    const ca = a.cells.find((c) => c.hold_period === sortCol);
    const cb = b.cells.find((c) => c.hold_period === sortCol);
    let va = 0;
    let vb = 0;
    if (sortBy === 'win_rate') {
      va = ca?.win_rate ?? -1;
      vb = cb?.win_rate ?? -1;
    } else if (sortBy === 'sample_size') {
      va = ca?.sample_size ?? 0;
      vb = cb?.sample_size ?? 0;
    } else if (sortBy === 'avg_return') {
      va = ca?.avg_return ?? -1;
      vb = cb?.avg_return ?? -1;
    }
    return vb - va;
  });

  return {
    code,
    kline_type,
    hold_periods: holdPeriods,
    rows: matrixRows,
  };
}

export const useEvaluationStore = create<EvaluationState>()(
  devtools(
    (set) => ({
      currentCode: '',
      currentKlineType: 'K_DAY',
      rows: [],
      matrix: null,
      loading: false,
      error: null,
      sortBy: 'win_rate',
      directionFilter: 'all',
      selectedHoldPeriod: 5,

      setContext: (code, kline_type) =>
        set(
          (s) =>
            s.currentCode === code && s.currentKlineType === kline_type
              ? s
              : {
                  currentCode: code,
                  currentKlineType: kline_type,
                  rows: [],
                  matrix: null,
                },
          false,
          'setContext',
        ),

      setRows: (rows) =>
        set(
          (s) => {
            const matrix = buildMatrix(
              s.currentCode,
              s.currentKlineType,
              rows,
              DEFAULT_HOLD_PERIODS,
              s.sortBy,
              s.directionFilter,
            );
            return { rows, matrix, loading: false, error: null };
          },
          false,
          'setRows',
        ),

      setLoading: (loading) => set({ loading }, false, 'setLoading'),
      setError: (error) => set({ error, loading: false }, false, 'setError'),

      setSortBy: (sortBy) =>
        set(
          (s) => {
            const matrix = buildMatrix(
              s.currentCode,
              s.currentKlineType,
              s.rows,
              DEFAULT_HOLD_PERIODS,
              sortBy,
              s.directionFilter,
            );
            return { sortBy, matrix };
          },
          false,
          'setSortBy',
        ),

      setDirectionFilter: (df) =>
        set(
          (s) => {
            const matrix = buildMatrix(
              s.currentCode,
              s.currentKlineType,
              s.rows,
              DEFAULT_HOLD_PERIODS,
              s.sortBy,
              df,
            );
            return { directionFilter: df, matrix };
          },
          false,
          'setDirectionFilter',
        ),

      setSelectedHoldPeriod: (p) => set({ selectedHoldPeriod: p }, false, 'setSelectedHoldPeriod'),

      reset: () =>
        set(
          {
            currentCode: '',
            currentKlineType: 'K_DAY',
            rows: [],
            matrix: null,
            loading: false,
            error: null,
          },
          false,
          'reset',
        ),
    }),
    { name: 'EvaluationStore' },
  ),
);
