/**
 * useFactorStats - 基于因子系统的统计 Hook
 *
 * 数据源（对齐因子系统-架构与边界 §3 + 实操规则手册 §1）：
 * - factor_value 表：29 个因子的连续值序列
 * - event_evaluation 表：每个 feature × sub_type × 持有期 的胜率/收益统计
 * - event_log 表：每个 (code, kline_type, feature_id, sub_type) 的最近一次触发
 * - kline_cache 表：原始 K线数据（用于计算额外派生指标）
 *
 * 设计原则：
 * - 所有数值必须有数据源（不重新计算已缓存的因子）
 * - 派生指标从 factor_value 序列计算（避免魔数）
 * - 缺失值用 null 标识，前端展示 "—"
 * - 完全用 orval hooks 替代手写 service 调用
 */

import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { STALE_TIMES } from '@/config/constants';
import {
  useGetFactorValuesApiFactorsValuesGet,
  useGetEvaluationApiEventsEvaluationGet,
  useListEventsApiEventsGet,
} from '@/api/generated';
import {
  unwrap,
  type GetFactorValuesResponse,
  type ListEvaluationsResponse,
  type ListEventsResponse,
} from '@/lib/transforms/event';
import type { FactorId, FactorValuePoint } from '@/types/factorValue';
import type { KlineType, EventFeatureId, FactorEvent } from '@/types/event';
import type {
  EvaluationMatrixRow,
  EvaluationMatrixCell,
} from '@/types/evaluation';

// ============================================================
// 类型定义
// ============================================================

/** 单因子的统计摘要（基于 factor_value 序列聚合） */
export interface FactorStatSummary {
  factor_id: FactorId;
  latest: number | null;          // 最新值
  latest_time_key: string | null;
  mean: number | null;            // 区间均值
  std: number | null;             // 区间标准差
  min: number | null;             // 区间最小
  max: number | null;             // 区间最大
  /** 最近 N 期变化率（百分比） */
  change_pct: number | null;
  /** 数据点数（用于判断样本是否充足） */
  count: number;
  /** 是否有足够数据（> 5 点） */
  has_data: boolean;
}

/** 单事件的统计摘要（基于 event_evaluation 聚合） */
export interface EventStatSummary {
  feature_id: EventFeatureId;
  sub_type: string;
  name_zh: string;
  /** 默认 5 日胜率 */
  win_rate_5d: number | null;
  /** 默认 20 日胜率 */
  win_rate_20d: number | null;
  /** 5 日均收益 */
  avg_return_5d: number | null;
  /** 20 日均收益 */
  avg_return_20d: number | null;
  /** 总样本数 */
  sample_size: number;
  /** 最近一次触发 */
  recent: FactorEvent | null;
  /** 样本是否充足（>= 5） */
  has_data: boolean;
}

/** 整体统计响应 */
export interface FactorStatsResponse {
  code: string;
  kline_type: KlineType;
  /** 关注的因子统计（按因子类别顺序） */
  factors: FactorStatSummary[];
  /** 事件评测统计 */
  events: EventStatSummary[];
  /** 全局元信息 */
  meta: {
    factor_count: number;
    event_count: number;
    fetched_at: string;
  };
}

// ============================================================
// 关键因子清单（按"对 A 股最有效"原则精选）
// 完整 29 因子清单见 docs/因子系统-实操规则手册.md §1.2
// 这里选 9 个核心展示项，与 UI 设计规范 §5.2 因子展示面板保持一致
// ============================================================

/** 核心关注因子：覆盖价格动量 / 成交量 / 技术指标三大类 */
const CORE_FACTORS: FactorId[] = [
  'MA5', 'MA10', 'MA20', 'MA60',         // 价格动量
  'RSI_14',                              // 技术指标
  'MACD_DIF', 'MACD_DEA',                // 技术指标
  'VOL_RATIO_20',                        // 成交量
  'CLOSE_POS_60',                        // 价格位置
];

/** 因子中文名 */
const FACTOR_NAME_ZH: Record<FactorId, string> = {
  MA5: 'MA5',
  MA10: 'MA10',
  MA20: 'MA20',
  MA60: 'MA60',
  ROC_5: 'ROC5',
  ROC_20: 'ROC20',
  BIAS_5: '乖离率5',
  CLOSE_POS_60: '60日位置',
  KLEN: '振幅',
  KMID: '实体',
  KUP: '上影线',
  KLOW: '下影线',
  DOJI: '十字星',
  VOL_MA5: 'VOL_MA5',
  VOL_MA20: 'VOL_MA20',
  VOL_RATIO_5: '量比5',
  VOL_RATIO_20: '量比20',
  VOL_TREND_5_20: '量能趋势',
  ATR_14: 'ATR14',
  STD_20: 'STD20',
  HL_RATIO: '日内波幅',
  MAX_DD_20: '20日回撤',
  RSI_14: 'RSI14',
  MACD_DIF: 'MACD快线',
  MACD_DEA: 'MACD慢线',
  KDJ_K: 'KDJ_K',
  KDJ_D: 'KDJ_D',
  MAIN_INFLOW_5: '主力净流入5',
  MAIN_INFLOW_RATIO_5: '主力强度5',
};

/** 事件中文名（与 FactorSummaryPanel 保持一致） */
const EVENT_FEATURE_NAME_ZH: Record<EventFeatureId, string> = {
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

const SUBTYPE_NAME_ZH: Record<string, string> = {
  golden_cross: '金叉',
  death_cross: '死叉',
  bullish_align: '多头',
  bearish_align: '空头',
  n_bull_3: '3连阳',
  n_bull_5: '5连阳',
  n_bear_3: '3连阴',
  n_bear_5: '5连阴',
  up_gap: '跳空向上',
  down_gap: '跳空向下',
  oversold: '超卖',
  overbought: '超买',
  macd_golden: '金叉',
  macd_death: '死叉',
  kdj_golden: '金叉',
  kdj_death: '死叉',
  limit_up: '涨停',
  limit_down: '跌停',
  upper_break: '上破',
  lower_break: '下破',
  'mild_1.5x': '1.5x',
  moderate_2x: '2x',
  spike_3x: '3x',
  extreme_5x: '5x',
};

/** 关注的 10 个事件类型（按因子系统-实操规则手册 §2.2 全量） */
const ALL_FEATURE_IDS: EventFeatureId[] = [
  'ma_cross', 'ma_align', 'volume_spike', 'consecutive',
  'gap', 'rsi_extreme', 'macd_cross', 'kdj_cross',
  'limit_move', 'boll_break',
];

// ============================================================
// 工具函数
// ============================================================

/** 数值数组聚合（过滤 null/undefined） */
function aggStats(values: Array<number | null | undefined>) {
  const nums = values.filter((v): v is number => typeof v === 'number' && Number.isFinite(v));
  if (nums.length === 0) {
    return { mean: null, std: null, min: null, max: null, count: 0 };
  }
  const sum = nums.reduce((a, b) => a + b, 0);
  const mean = sum / nums.length;
  const variance = nums.reduce((acc, v) => acc + (v - mean) ** 2, 0) / Math.max(1, nums.length - 1);
  const std = Math.sqrt(variance);
  return {
    mean,
    std,
    min: Math.min(...nums),
    max: Math.max(...nums),
    count: nums.length,
  };
}

/** 从因子值序列计算摘要 */
function summarizeFactor(values: FactorValuePoint[]): Omit<FactorStatSummary, 'factor_id'> {
  const nums = values.map((v) => v.value);
  const agg = aggStats(nums);
  const latest = values[values.length - 1];
  const latestVal = latest && typeof latest.value === 'number' ? latest.value : null;

  // 计算最近一期变化率（用倒数第二个有效值）
  let changePct: number | null = null;
  if (latestVal != null) {
    for (let i = values.length - 2; i >= 0; i -= 1) {
      const prev = values[i];
      if (prev && typeof prev.value === 'number' && prev.value !== 0) {
        changePct = ((latestVal - prev.value) / Math.abs(prev.value)) * 100;
        break;
      }
    }
  }

  return {
    latest: latestVal,
    latest_time_key: latest?.time_key ?? null,
    mean: agg.mean,
    std: agg.std,
    min: agg.min,
    max: agg.max,
    change_pct: changePct,
    count: agg.count,
    has_data: agg.count >= 5,
  };
}

/** 从 event_evaluation 行提取关键评测指标 */
function summarizeEvaluation(row: EvaluationMatrixRow): {
  win_rate_5d: number | null;
  win_rate_20d: number | null;
  avg_return_5d: number | null;
  avg_return_20d: number | null;
  sample_size: number;
  has_data: boolean;
} {
  const cell5 = row.cells.find((c) => c.hold_period === 5);
  const cell20 = row.cells.find((c) => c.hold_period === 20);
  const sample5 = cell5?.sample_size ?? 0;
  const sample20 = cell20?.sample_size ?? 0;
  return {
    win_rate_5d: cell5?.win_rate ?? null,
    win_rate_20d: cell20?.win_rate ?? null,
    avg_return_5d: cell5?.avg_return ?? null,
    avg_return_20d: cell20?.avg_return ?? null,
    sample_size: Math.max(sample5, sample20),
    has_data: Math.max(sample5, sample20) >= 5,
  };
}

// ============================================================
// Hook
// ============================================================

export interface UseFactorStatsParams {
  code: string;
  kline_type: KlineType;
  /** 关闭查询（当前未选股时） */
  enabled?: boolean;
}

/**
 * useFactorStats - 拉取某股票在某 K 线类型下的因子统计 + 事件评测
 *
 * 完全基于 orval hooks 实现：
 * - 因子值：useGetFactorValuesApiFactorsValuesGet
 * - 事件评测：useGetEvaluationApiEventsEvaluationGet
 * - 最近事件：useListEventsApiEventsGet
 */
export function useFactorStats(params: UseFactorStatsParams) {
  const { code, kline_type, enabled = true } = params;

  // ── 1. 拉所有核心因子值（用 React Query + Promise.all 包装） ──
  const factorQueries = useQuery({
    queryKey: ['factor-stats', 'values', code, kline_type, CORE_FACTORS],
    queryFn: async () => {
      // 直接通过生成的 client 调用，避免 useQuery 内部 hook 数量问题
      const { getFactorValuesApiFactorsValuesGet } = await import('@/api/generated');
      const results = await Promise.all(
        CORE_FACTORS.map(async (fid) => {
          try {
            const resp = await getFactorValuesApiFactorsValuesGet({
              code,
              kline_type: kline_type as string,
              factor_id: fid,
            });
            const data = unwrap<GetFactorValuesResponse>(resp);
            return { factor_id: fid, resp: data ?? { values: [], count: 0 } };
          } catch {
            return { factor_id: fid, resp: { values: [], count: 0 } };
          }
        }),
      );
      return results;
    },
    enabled: enabled && !!code,
    staleTime: STALE_TIMES.factors,
  });

  // ── 2. 拉所有事件的评测 ──
  const evalQueries = useQuery({
    queryKey: ['factor-stats', 'evaluations', code, kline_type, ALL_FEATURE_IDS],
    queryFn: async () => {
      const { getEvaluationApiEventsEvaluationGet } = await import('@/api/generated');
      const results = await Promise.all(
        ALL_FEATURE_IDS.map(async (fid) => {
          try {
            const resp = await getEvaluationApiEventsEvaluationGet({
              code,
              kline_type: kline_type as string,
              feature_id: fid,
            });
            const data = unwrap<ListEvaluationsResponse>(resp);
            return { feature_id: fid, resp: data ?? { subtypes: [], count: 0 } };
          } catch {
            return { feature_id: fid, resp: { subtypes: [], count: 0 } };
          }
        }),
      );
      return results;
    },
    enabled: enabled && !!code,
    staleTime: STALE_TIMES.factors,
  });

  // ── 3. 拉最近一次事件（用于"实时情况"字段） ──
  const recentQuery = useQuery({
    queryKey: ['factor-stats', 'recent-events', code, kline_type],
    queryFn: async () => {
      const { listEventsApiEventsGet } = await import('@/api/generated');
      const resp = await listEventsApiEventsGet({
        code,
        kline_type: kline_type as string,
        limit: 200,
      });
      const data = unwrap<ListEventsResponse>(resp);
      const map: Record<string, FactorEvent> = {};
      for (const ev of data?.events ?? []) {
        const key = `${ev.feature_id}::${ev.sub_type}`;
        if (!map[key] || ev.time_key > map[key].time_key) {
          map[key] = ev;
        }
      }
      return map;
    },
    enabled: enabled && !!code,
    staleTime: STALE_TIMES.alerts,
  });

  // ── 4. 组合成最终响应 ──
  const response = useMemo<FactorStatsResponse | null>(() => {
    if (!code) return null;
    const factors: FactorStatSummary[] = (factorQueries.data ?? []).map(({ factor_id, resp }) => ({
      factor_id,
      ...summarizeFactor(resp.values ?? []),
    }));

    const events: EventStatSummary[] = [];
    for (const { resp } of evalQueries.data ?? []) {
      for (const sub of resp.subtypes) {
        const evals = summarizeEvaluation({
          feature_id: sub.feature_id,
          sub_type: sub.sub_type,
          name_zh: '',
          cells: [5, 10, 20, 60].map(
            (hp) =>
              ({
                hold_period: hp,
                sample_size: sub.evaluations?.[String(hp)]?.sample_size ?? 0,
                win_rate: sub.evaluations?.[String(hp)]?.win_rate ?? null,
                avg_return: sub.evaluations?.[String(hp)]?.avg_return ?? null,
                is_insufficient:
                  sub.evaluations?.[String(hp)]?.sample_insufficient ?? true,
              }) as EvaluationMatrixCell,
          ),
        });
        const key = `${sub.feature_id}::${sub.sub_type}`;
        events.push({
          feature_id: sub.feature_id as EventFeatureId,
          sub_type: sub.sub_type,
          name_zh: `${EVENT_FEATURE_NAME_ZH[sub.feature_id as EventFeatureId] ?? sub.feature_id}·${SUBTYPE_NAME_ZH[sub.sub_type] ?? sub.sub_type}`,
          ...evals,
          recent: recentQuery.data?.[key] ?? null,
        });
      }
    }

    return {
      code,
      kline_type,
      factors,
      events,
      meta: {
        factor_count: factors.length,
        event_count: events.length,
        fetched_at: new Date().toISOString(),
      },
    };
  }, [code, kline_type, factorQueries.data, evalQueries.data, recentQuery.data]);

  return {
    data: response,
    isLoading:
      factorQueries.isLoading || evalQueries.isLoading || recentQuery.isLoading,
    isFetching:
      factorQueries.isFetching || evalQueries.isFetching || recentQuery.isFetching,
    error:
      factorQueries.error ?? evalQueries.error ?? recentQuery.error ?? null,
    refetch: () => {
      factorQueries.refetch();
      evalQueries.refetch();
      recentQuery.refetch();
    },
  };
}

export { FACTOR_NAME_ZH, EVENT_FEATURE_NAME_ZH, SUBTYPE_NAME_ZH, CORE_FACTORS };
