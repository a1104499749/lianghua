/**
 * useSubscriptionStore - 因子系统信号订阅配置 store
 *
 * 职责：
 * - 当前股票的所有订阅配置
 * - 订阅表单（按 feature_id 分组）
 * - 持久化到 signal_subscription 表
 *
 * 数据流：
 * subscriptionService.list/create/remove → store
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type { KlineType, EventFeatureId } from '@/types/event';
import type {
  SignalSubscription,
  CreateSubscriptionRequest,
  SubscriptionFormState,
} from '../types/subscription';

interface SubscriptionState {
  currentCode: string;
  currentKlineType: KlineType;

  /** 原始订阅列表（来自后端） */
  subscriptions: SignalSubscription[];

  /** 表单状态：按 feature_id 索引（允许部分字段缺失） */
  forms: Record<string, SubscriptionFormState>;

  loading: boolean;
  saving: boolean;
  error: string | null;

  setContext: (code: string, kline_type: KlineType) => void;
  setSubscriptions: (subs: SignalSubscription[]) => void;
  upsertForm: (feature_id: EventFeatureId, form: Partial<SubscriptionFormState>) => void;
  removeForm: (feature_id: EventFeatureId) => void;
  buildRequest: (feature_id: EventFeatureId) => CreateSubscriptionRequest | null;
  setSaving: (saving: boolean) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

/** 默认表单模板（每个 feature 的初始形态，feature_id 必填） */
const DEFAULT_FORMS: Record<string, SubscriptionFormState> = {
  ma_cross: {
    feature_id: 'ma_cross',
    enabled: false,
    params: { fast: 5, slow: 10 },
    direction: 'both',
    overlay_to_chart: true,
    alert_enabled: true,
  },
  ma_align: {
    feature_id: 'ma_align',
    enabled: false,
    params: { periods: '5,10,20,60' },
    direction: 'long',
    overlay_to_chart: true,
    alert_enabled: false,
  },
  volume_spike: {
    feature_id: 'volume_spike',
    enabled: false,
    params: { multiplier: 2.0 },
    direction: 'both',
    overlay_to_chart: true,
    alert_enabled: true,
  },
  macd_cross: {
    feature_id: 'macd_cross',
    enabled: false,
    params: {},
    direction: 'both',
    overlay_to_chart: true,
    alert_enabled: true,
  },
  kdj_cross: {
    feature_id: 'kdj_cross',
    enabled: false,
    params: {},
    direction: 'both',
    overlay_to_chart: false,
    alert_enabled: false,
  },
  rsi_extreme: {
    feature_id: 'rsi_extreme',
    enabled: false,
    params: { overbought: 70, oversold: 30 },
    direction: 'both',
    overlay_to_chart: true,
    alert_enabled: true,
  },
  consecutive: {
    feature_id: 'consecutive',
    enabled: false,
    params: { n: 3 },
    direction: 'long',
    overlay_to_chart: true,
    alert_enabled: false,
  },
  gap: {
    feature_id: 'gap',
    enabled: false,
    params: {},
    direction: 'long',
    overlay_to_chart: false,
    alert_enabled: true,
  },
  limit_move: {
    feature_id: 'limit_move',
    enabled: false,
    params: {},
    direction: 'both',
    overlay_to_chart: true,
    alert_enabled: true,
  },
  boll_break: {
    feature_id: 'boll_break',
    enabled: false,
    params: {},
    direction: 'long',
    overlay_to_chart: false,
    alert_enabled: false,
  },
};

export const useSubscriptionStore = create<SubscriptionState>()(
  devtools(
    (set, get) => ({
      currentCode: '',
      currentKlineType: 'K_DAY',
      subscriptions: [],
      forms: { ...DEFAULT_FORMS },
      loading: false,
      saving: false,
      error: null,

      setContext: (code, kline_type) =>
        set(
          (s) =>
            s.currentCode === code && s.currentKlineType === kline_type
              ? s
              : {
                  currentCode: code,
                  currentKlineType: kline_type,
                  subscriptions: [],
                  forms: { ...DEFAULT_FORMS },
                },
          false,
          'setContext',
        ),

      setSubscriptions: (subs) => {
        // 把后端订阅映射回 forms
        const forms: Record<string, SubscriptionFormState> = { ...DEFAULT_FORMS };
        for (const sub of subs) {
          if (sub.code !== get().currentCode) continue;
          forms[sub.feature_id] = {
            feature_id: sub.feature_id,
            enabled: sub.enabled !== false,
            params: sub.params || {},
            direction: sub.direction,
            overlay_to_chart: sub.overlay_to_chart !== false,
            alert_enabled: sub.alert_enabled !== false,
          };
        }
        set({ subscriptions: subs, forms, loading: false, error: null }, false, 'setSubscriptions');
      },

      upsertForm: (feature_id, partial) =>
        set(
          (s) => {
            const cur: SubscriptionFormState = s.forms[feature_id] || {
              feature_id,
              enabled: false,
              params: {},
              direction: 'both',
              overlay_to_chart: true,
              alert_enabled: true,
            };
            return {
              forms: { ...s.forms, [feature_id]: { ...cur, ...partial } as SubscriptionFormState },
            };
          },
          false,
          'upsertForm',
        ),

      removeForm: (feature_id) =>
        set(
          (s) => {
            const cur = s.forms[feature_id];
            if (!cur) return s;
            return {
              forms: {
                ...s.forms,
                [feature_id]: { ...cur, enabled: false },
              },
            };
          },
          false,
          'removeForm',
        ),

      buildRequest: (feature_id) => {
        const { currentCode, currentKlineType, forms } = get();
        const f = forms[feature_id];
        if (!f) return null;
        return {
          code: currentCode,
          kline_type: currentKlineType,
          feature_id,
          // v1.1.1: "*" 让后端按 direction 自动展开为多行（long+short）
          // 例如：gap + both → 写入 up_gap+long 和 down_gap+short 两行
          sub_type: '*',
          params: f.params,
          direction: f.direction,
          alert_enabled: f.alert_enabled,
        };
      },

      setSaving: (saving) => set({ saving }, false, 'setSaving'),
      setError: (error) => set({ error }, false, 'setError'),

      reset: () =>
        set(
          {
            currentCode: '',
            currentKlineType: 'K_DAY',
            subscriptions: [],
            forms: { ...DEFAULT_FORMS },
            loading: false,
            saving: false,
            error: null,
          },
          false,
          'reset',
        ),
    }),
    { name: 'SubscriptionStore' },
  ),
);
