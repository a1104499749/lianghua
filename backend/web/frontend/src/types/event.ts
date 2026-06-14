/**
 * 因子系统 - 事件类型定义
 * 对齐实操规则手册 §2 事件类型清单
 */

export type KlineType = 'K_1M' | 'K_5M' | 'K_15M' | 'K_30M' | 'K_60M' | 'K_DAY' | 'K_WEEK' | 'K_MON';

export type EventFeatureId =
  | 'ma_cross'
  | 'ma_align'
  | 'ma_penetrate_3'
  | 'volume_spike'
  | 'consecutive'
  | 'gap'
  | 'rsi_extreme'
  | 'macd_cross'
  | 'kdj_cross'
  | 'limit_move'
  | 'boll_break'
  | 'breakout_high';

/** 单条事件记录 */
export interface FactorEvent {
  id: number;
  code: string;
  kline_type: KlineType;
  feature_id: EventFeatureId;
  sub_type: string;
  direction: -1 | 0 | 1;
  params_hash: string;
  params_json?: Record<string, unknown>;
  time_key: string;
  trigger_price: number | null;
  factor_values?: Record<string, number>;
}

/** 事件列表查询参数 */
export interface ListEventsParams {
  code: string;
  kline_type?: KlineType;
  feature_id?: EventFeatureId;
  sub_type?: string;
  start?: string;
  end?: string;
  limit?: number;
}

/** 事件列表响应 */
export interface ListEventsResponse {
  events: FactorEvent[];
  count: number;
}

/** 事件元信息（10 个事件类型） */
export interface EventFeatureMeta {
  feature_id: EventFeatureId;
  name_zh: string;
  description: string;
  default_sub_types: string[];
  direction_supported: boolean;
  kline_supported: KlineType[];
}

/** K线标记（用于叠加到K线图） */
export interface KLineEventMarker {
  id: string;             // 唯一标识 (event_id 或 time_key+sub_type)
  time: string;           // time_key
  time_lwc?: import('lightweight-charts').Time;
  feature_id: EventFeatureId;
  sub_type: string;
  direction: -1 | 0 | 1;
  price: number;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  /** LWC v5 支持的形状：arrowUp | arrowDown | circle | square */
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
  win?: boolean;          // 历史触发后是否盈利（用于着色）
}

/** WebSocket 推送的 signal_alert 消息 */
export interface SignalAlertMessage {
  type: 'signal_alert';
  data: SignalAlertData;
}

export interface SignalAlertData {
  code: string;
  name?: string;
  kline_type: KlineType;
  feature_id: EventFeatureId;
  sub_type: string;
  direction: -1 | 0 | 1;
  params: Record<string, unknown>;
  time_key: string;
  price: number;
  factor_value: Record<string, number>;
  evaluations: Record<string, EventEvaluationSummary>;
}

/** 单持有期评测摘要 */
export interface EventEvaluationSummary {
  sample_size: number;
  win_count?: number;
  win_rate: number;
  avg_return: number;
  sample_insufficient?: boolean;
}
