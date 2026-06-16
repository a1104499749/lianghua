/**
 * Event data transforms
 *
 * 因子事件相关数据转换工具。
 * 从 FastAPI 响应中提取业务数据，处理响应包装 `data` 字段。
 */
import type { FactorEvent, KlineType, EventFeatureId } from '@/types/event';
import type { EventEvaluationRow, EvaluationMatrix } from '@/types/evaluation';

/**
 * orval 生成的 response 解包
 *
 * 后端 FastAPI 返回：
 *   {code: 0, data: {events: [...], count: 5}, message: "..."}
 * apiClient 响应拦截器已解包外层 → 业务 data 对象
 * orval response 包装 →  {data: <业务data对象>, status: 200}
 *
 * 注意：orval 生成的 response.data 默认为 unknown（后端未声明 Pydantic schema），
 * 业务侧通过泛型参数 T 标记期望类型，本函数不做运行时校验，调用方需自行 cast。
 */
export interface OrvalEnvelope<T = unknown> {
  data: T;
  status: number;
  headers?: Headers;
}

/** 解包 orval 响应业务数据 */
export function unwrap<T>(resp: unknown): T | null {
  if (resp == null) return null;
  if (typeof resp === 'object' && 'data' in (resp as object) && 'status' in (resp as object)) {
    return (resp as OrvalEnvelope).data as T;
  }
  return resp as T;
}

/** 后端 listEvents 响应: {events: FactorEvent[], count: number, ...} */
export interface ListEventsResponse {
  events: FactorEvent[];
  count: number;
}

/** 后端 listFeatures 响应: {events: Array<{feature_id, name_zh, description}>} */
export interface ListEventFeaturesResponse {
  events: Array<{
    feature_id: string;
    name_zh: string;
    description: string;
  }>;
}

/** 后端 listPresets 响应: {presets: Array<PresetDef>, count: number} */
export interface ListPresetsResponse {
  presets: Array<{
    id: string;
    name: string;
    category: string;
    description: string;
    items: Array<{
      feature_id: string;
      sub_type: string;
      params: Record<string, unknown>;
      direction: string;
    }>;
  }>;
  count: number;
}

/** 后端 listEvaluations 响应: {subtypes: EventEvaluationRow[], count, code, feature_id} */
export interface ListEvaluationsResponse {
  code: string;
  feature_id: string;
  subtypes: EventEvaluationRow[];
  count: number;
}

/** 后端 listSubscriptions 响应: {subscriptions: SignalSubscription[]} */
export interface ListSubscriptionsResponse {
  subscriptions: Array<{
    id: number;
    code: string;
    kline_type: KlineType;
    feature_id: EventFeatureId;
    sub_type: string;
    params: Record<string, unknown>;
    direction: string;
    enabled: boolean;
    alert_enabled: boolean;
    overlay_to_chart: boolean;
    params_hash: string;
  }>;
}

/** 后端 factor_values 响应 */
export interface GetFactorValuesResponse {
  code: string;
  kline_type: KlineType;
  factor_id: string;
  values: Array<{ time_key: string; value: number }>;
  count: number;
}

/** 后端 listFactors 响应 */
export interface ListFactorsResponse {
  factors: Array<{
    factor_id: string;
    category: string;
    description: string;
    default_params: Record<string, unknown>;
    depends_on: string[];
  }>;
  count: number;
}

/** 后端 precompute 响应 */
export interface TriggerPrecomputeResponse {
  task_id: string;
  code: string;
  kline_type: KlineType;
  factor_count: number;
  compute_events: boolean;
  status: string;
}

/** 后端 task 状态响应 */
export interface GetTaskStatusResponse {
  task_id: string;
  code: string;
  kline_type: KlineType;
  status: string;
  progress: number;
  total: number;
  detail: string;
  error: string;
  started_at: string;
  finished_at: string;
}

/** 后端 applyPreset 响应 */
export interface ApplyPresetResponse {
  preset_id: string;
  preset_name: string;
  applied_count: number;
  task_id: string;
  message: string;
}

/** 后端 detectLatest 响应 */
export interface DetectLatestResponse {
  code: string;
  kline_type: KlineType;
  events: Array<{
    time_key: string;
    feature_id: string;
    sub_type: string;
    direction: number;
    params_hash: string;
    trigger_price: number;
    factor_values: Record<string, number>;
  }>;
  count: number;
  evaluations: Record<string, unknown>;
}

/** 后端 subscribe 响应 */
export interface SubscribeResponse {
  subscription_id: number;
  params_hash: string;
  message: string;
}

/** 后端 unsubscribe 响应 */
export interface UnsubscribeResponse {
  id: number;
  message: string;
}

/** 从 ListEvaluations 列表组装 EvaluationMatrix（用于 FactorSummaryPanel） */
export function buildEvaluationMatrix(
  currentCode: string,
  kline_type: KlineType,
  responses: ListEvaluationsResponse[],
  sortBy: 'win_rate' | 'sample_size' | 'avg_return' = 'win_rate',
  holdPeriod: number = 5,
): EvaluationMatrix {
  const hold_periods = [5, 10, 20, 60];
  const rows: EvaluationMatrix['rows'] = [];
  for (const resp of responses) {
    for (const st of resp.subtypes) {
      const cells = hold_periods.map((hp) => {
        const ev = st.evaluations?.[String(hp)];
        if (!ev) {
          return {
            hold_period: hp,
            sample_size: 0,
            win_rate: null,
            avg_return: null,
            is_insufficient: true,
          };
        }
        return {
          hold_period: hp,
          sample_size: ev.sample_size,
          win_rate: ev.win_rate,
          avg_return: ev.avg_return,
          is_insufficient: !!ev.sample_insufficient,
        };
      });
      rows.push({
        feature_id: st.feature_id as EventFeatureId,
        sub_type: st.sub_type,
        // 后端 subtypes 行不含 name_zh，前端用 sub_type 兜底
        name_zh: st.sub_type,
        cells,
      });
    }
  }
  rows.sort((a, b) => {
    const aCell = a.cells.find((c) => c.hold_period === holdPeriod);
    const bCell = b.cells.find((c) => c.hold_period === holdPeriod);
    if (sortBy === 'win_rate') {
      return (bCell?.win_rate ?? -1) - (aCell?.win_rate ?? -1);
    }
    if (sortBy === 'sample_size') {
      return (bCell?.sample_size ?? 0) - (aCell?.sample_size ?? 0);
    }
    return (bCell?.avg_return ?? -1) - (aCell?.avg_return ?? -1);
  });

  return {
    code: currentCode,
    kline_type,
    hold_periods,
    rows,
  };
}
