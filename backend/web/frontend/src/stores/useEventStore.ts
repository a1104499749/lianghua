/**
 * useEventStore - 因子系统事件数据 store
 *
 * 职责：
 * - 缓存当前股票的事件列表（来自 event_log 表）
 * - 缓存 K 线 markers（用于叠加显示）
 * - 缓存实时推送的 signal_alert 队列
 * - 提供追溯弹窗所需的"焦点事件"状态
 *
 * 数据流：
 * eventService.listEvents → store → KLineChart.setMarkers()
 * WebSocket 'signal_alert' → store.alertQueue → AlertPanel
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import { toLwcTime } from '@/utils/timeFormat';
import { COLORS } from '@/config/constants';
import type {
  FactorEvent,
  KLineEventMarker,
  KlineType,
  EventFeatureId,
  SignalAlertData,
} from '@/types/event';

interface EventState {
  /** 当前股票+周期 */
  currentCode: string;
  currentKlineType: KlineType;

  /** 事件原始列表 */
  events: FactorEvent[];

  /** K线图 markers（已转 lwc time） */
  markers: KLineEventMarker[];

  /** 实时推送的信号告警队列（最新在前，最多 50 条） */
  alertQueue: SignalAlertData[];

  /** Loading / error */
  loading: boolean;
  error: string | null;

  /** 追溯弹窗焦点事件 */
  focusedEvent: FactorEvent | null;

  /** 标记是否叠加到 K 线（按 feature_id 维度） */
  overlayEnabled: Record<EventFeatureId, boolean>;

  // ── Actions ──
  setContext: (code: string, kline_type: KlineType) => void;
  setEvents: (events: FactorEvent[]) => void;
  appendEvent: (event: FactorEvent) => void;
  setMarkers: (markers: KLineEventMarker[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;

  /** 实时告警 */
  pushAlert: (alert: SignalAlertData) => void;
  clearAlerts: () => void;

  /** 追溯弹窗 */
  focusEvent: (event: FactorEvent | null) => void;

  /** 叠加开关 */
  toggleOverlay: (feature_id: EventFeatureId) => void;
  setOverlayEnabled: (feature_id: EventFeatureId, enabled: boolean) => void;
  setAllOverlayEnabled: (enabled: boolean) => void;

  /** 重置（切换股票时） */
  reset: () => void;
}

const DEFAULT_OVERLAY: Record<EventFeatureId, boolean> = {
  ma_cross: true,
  ma_align: true,
  ma_penetrate_3: true,
  consecutive: true,
  volume_spike: true,
  macd_cross: true,
  rsi_extreme: true,
  kdj_cross: true,
  limit_move: true,
  gap: true,
  breakout_high: true,
  boll_break: true,
};

/** 把 FactorEvent 转成 KLineEventMarker */
export function eventToMarker(ev: FactorEvent): KLineEventMarker {
  const dir = ev.direction;
  let position: KLineEventMarker['position'] = 'inBar';
  let color: string = COLORS.textSecondary;
  // LWC v5 仅支持: 'arrowUp' | 'arrowDown' | 'circle' | 'square'
  let shape: KLineEventMarker['shape'] = 'circle';
  let text = ev.sub_type;

  switch (ev.feature_id) {
    case 'ma_cross':
      shape = dir > 0 ? 'arrowUp' : 'arrowDown';
      position = dir > 0 ? 'belowBar' : 'aboveBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? '金叉' : '死叉';
      break;
    case 'ma_align':
      shape = 'circle';
      position = dir > 0 ? 'belowBar' : 'aboveBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? '多头排列' : '空头排列';
      break;
    case 'volume_spike': {
      shape = 'square';
      position = 'aboveBar';
      const m = (ev.sub_type.match(/(\d+(?:\.\d+)?)x/) || ['', '1'])[1];
      const mul = parseFloat(m);
      color = mul >= 3 ? '#FF5252' : mul >= 2 ? '#FF9800' : mul >= 1.5 ? '#FFC107' : '#FFD54F';
      text = `放量${m}x`;
      break;
    }
    case 'consecutive':
      shape = 'square';
      position = dir > 0 ? 'belowBar' : 'aboveBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = ev.sub_type;
      break;
    case 'gap':
      shape = dir > 0 ? 'arrowUp' : 'arrowDown';
      position = dir > 0 ? 'aboveBar' : 'belowBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? '跳空向上' : '跳空向下';
      break;
    case 'rsi_extreme':
      shape = 'circle';
      position = ev.sub_type === 'oversold' ? 'belowBar' : 'aboveBar';
      color = ev.sub_type === 'oversold' ? COLORS.colorUp : COLORS.colorDown;
      text = ev.sub_type === 'oversold' ? 'RSI超卖' : 'RSI超买';
      break;
    case 'macd_cross':
      shape = dir > 0 ? 'arrowUp' : 'arrowDown';
      position = dir > 0 ? 'belowBar' : 'aboveBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? 'MACD金叉' : 'MACD死叉';
      break;
    case 'kdj_cross':
      shape = dir > 0 ? 'arrowUp' : 'arrowDown';
      position = dir > 0 ? 'belowBar' : 'aboveBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? 'KDJ金叉' : 'KDJ死叉';
      break;
    case 'limit_move':
      shape = 'square';
      position = 'aboveBar';
      color = dir > 0 ? '#FF1744' : '#00C853';
      text = dir > 0 ? '涨停' : '跌停';
      break;
    case 'boll_break':
      shape = dir > 0 ? 'arrowUp' : 'arrowDown';
      position = dir > 0 ? 'aboveBar' : 'belowBar';
      color = dir > 0 ? COLORS.colorUp : COLORS.colorDown;
      text = dir > 0 ? '上轨突破' : '下轨突破';
      break;
    case 'ma_penetrate_3':
    case 'breakout_high':
    default:
      shape = 'circle';
      color = COLORS.textSecondary;
      break;
  }

  return {
    id: `${ev.id || ev.time_key}_${ev.feature_id}_${ev.sub_type}`,
    time: ev.time_key,
    time_lwc: toLwcTime(ev.time_key) as import('lightweight-charts').Time,
    feature_id: ev.feature_id,
    sub_type: ev.sub_type,
    direction: ev.direction,
    price: ev.trigger_price || 0,
    position,
    color,
    shape,
    text,
  };
}

export const useEventStore = create<EventState>()(
  devtools(
    (set, get) => ({
      currentCode: '',
      currentKlineType: 'K_DAY',
      events: [],
      markers: [],
      alertQueue: [],
      loading: false,
      error: null,
      focusedEvent: null,
      overlayEnabled: { ...DEFAULT_OVERLAY },

      setContext: (code, kline_type) =>
        set(
          (s) => {
            if (s.currentCode === code && s.currentKlineType === kline_type) return s;
            return {
              currentCode: code,
              currentKlineType: kline_type,
              events: [],
              markers: [],
              alertQueue: [],
              focusedEvent: null,
            };
          },
          false,
          'setContext',
        ),

      setEvents: (events) => {
        const { overlayEnabled } = get();
        const markers = events
          .filter((e) => overlayEnabled[e.feature_id])
          .map(eventToMarker);
        set({ events, markers, loading: false, error: null }, false, 'setEvents');
      },

      appendEvent: (event) => {
        set(
          (s) => {
            const events = [event, ...s.events];
            const { overlayEnabled } = s;
            const marker = eventToMarker(event);
            const markers = overlayEnabled[event.feature_id] ? [marker, ...s.markers] : s.markers;
            return { events, markers };
          },
          false,
          'appendEvent',
        );
      },

      setMarkers: (markers) => set({ markers }, false, 'setMarkers'),
      setLoading: (loading) => set({ loading }, false, 'setLoading'),
      setError: (error) => set({ error, loading: false }, false, 'setError'),

      pushAlert: (alert) =>
        set(
          (s) => ({
            alertQueue: [alert, ...s.alertQueue].slice(0, 50),
          }),
          false,
          'pushAlert',
        ),
      clearAlerts: () => set({ alertQueue: [] }, false, 'clearAlerts'),

      focusEvent: (event) => set({ focusedEvent: event }, false, 'focusEvent'),

      toggleOverlay: (feature_id) =>
        set(
          (s) => {
            const enabled = !s.overlayEnabled[feature_id];
            const overlayEnabled = { ...s.overlayEnabled, [feature_id]: enabled };
            const markers = s.events
              .filter((e) => overlayEnabled[e.feature_id])
              .map(eventToMarker);
            return { overlayEnabled, markers };
          },
          false,
          'toggleOverlay',
        ),
      setOverlayEnabled: (feature_id, enabled) =>
        set(
          (s) => {
            const overlayEnabled = { ...s.overlayEnabled, [feature_id]: enabled };
            const markers = s.events
              .filter((e) => overlayEnabled[e.feature_id])
              .map(eventToMarker);
            return { overlayEnabled, markers };
          },
          false,
          'setOverlayEnabled',
        ),
      setAllOverlayEnabled: (enabled) =>
        set(
          (s) => {
            const overlayEnabled = Object.keys(s.overlayEnabled).reduce(
              (acc, k) => ({ ...acc, [k]: enabled }),
              {} as Record<EventFeatureId, boolean>,
            );
            const markers = enabled ? s.events.map(eventToMarker) : [];
            return { overlayEnabled, markers };
          },
          false,
          'setAllOverlayEnabled',
        ),

      reset: () =>
        set(
          {
            currentCode: '',
            currentKlineType: 'K_DAY',
            events: [],
            markers: [],
            alertQueue: [],
            loading: false,
            error: null,
            focusedEvent: null,
            overlayEnabled: { ...DEFAULT_OVERLAY },
          },
          false,
          'reset',
        ),
    }),
    { name: 'EventStore' },
  ),
);
