/**
 * 因子系统 - 信号订阅类型
 * 对齐实操规则手册 §5 订阅规则
 */

import type { KlineType, EventFeatureId } from './event';

export type SubscriptionDirection = 'long' | 'short' | 'both';
export type AlertType = 'popup' | 'notification' | 'silent';

/** 订阅配置 */
export interface SignalSubscription {
  id?: number;
  code: string;
  kline_type: KlineType;
  feature_id: EventFeatureId;
  sub_type?: string;
  params: Record<string, number | string>;
  params_hash?: string;
  direction: SubscriptionDirection;
  alert_enabled: boolean;
  alert_type?: AlertType;
  overlay_to_chart: boolean;   // 是否叠加到K线（仅UI层）
  enabled?: boolean;
  created_at?: string;
  updated_at?: string;
}

/** 订阅创建请求 */
export interface CreateSubscriptionRequest {
  code: string;
  kline_type: KlineType;
  feature_id: EventFeatureId;
  sub_type?: string;
  params: Record<string, number | string>;
  direction?: SubscriptionDirection;
  alert_enabled?: boolean;
  alert_type?: AlertType;
  overlay_to_chart?: boolean;
}

/** 订阅列表响应 */
export interface ListSubscriptionsResponse {
  subscriptions: SignalSubscription[];
  count: number;
}

/** 订阅表单 UI 状态（前端 useSubscriptionStore 内部） */
export interface SubscriptionFormState {
  feature_id: EventFeatureId;
  enabled: boolean;
  params: Record<string, number | string>;
  direction: SubscriptionDirection;
  overlay_to_chart: boolean;
  alert_enabled: boolean;
}
