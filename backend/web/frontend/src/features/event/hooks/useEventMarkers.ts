/**
 * useEventMarkers - 事件 markers 自动加载 + 转换 hook
 *
 * 职责：
 * - 监听当前股票 + K线周期
 * - 拉取 event_log 中的事件
 * - 写入 useEventStore
 * - 提供 lightweight-charts 格式的 markers
 *
 * 数据流：
 * stockStore.currentStock + currentKlineType
 *   → useListEventsApiEventsGet (orval hook)
 *   → useEventStore.setEvents
 *   → markers 转 LWCMarker
 *   → KLineChart.markers
 */

import { useEffect, useMemo } from 'react';
import { useEventStore } from '@/stores/useEventStore';
import { useStockStore } from '@/stores/useStockStore';
import { useListEventsApiEventsGet } from '@/api/generated';
import { unwrap, type ListEventsResponse } from '@/lib/transforms/event';
import type { KLineEventMarker } from '@/types/event';

/** lightweight-charts 兼容的 marker 格式（LWC v5） */
export interface LWCMarker {
  time: string;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text: string;
}

/** 把 KLineEventMarker[] 转 lightweight-charts 格式 */
export function toLwcEventMarkers(markers: KLineEventMarker[]): LWCMarker[] {
  return markers
    .map((m) => ({
      time: (m.time_lwc || m.time) as string,
      position: m.position,
      color: m.color,
      shape: m.shape,
      text: m.text,
    }))
    .filter((m) => !!m.time);
}

/** 拉取当前股票的事件并写入 store */
export function useEventMarkers() {
  const currentStock = useStockStore((s) => s.currentStock);
  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentKlineType = useStockStore((s) => s.currentKlineType);
  const currentCode = currentStockInfo?.code || currentStock || '';

  const setContext = useEventStore((s) => s.setContext);
  const setEvents = useEventStore((s) => s.setEvents);
  const setError = useEventStore((s) => s.setError);
  const reset = useEventStore((s) => s.reset);
  const markers = useEventStore((s) => s.markers);
  const events = useEventStore((s) => s.events);
  const loading = useEventStore((s) => s.loading);
  const error = useEventStore((s) => s.error);

  // orval hook 拉事件列表
  const eventsQuery = useListEventsApiEventsGet(
    {
      code: currentCode,
      kline_type: currentKlineType as string,
      limit: 500,
    },
    {
      query: {
        enabled: !!currentCode,
        staleTime: 60_000,
        select: (resp) => {
          const data = unwrap<ListEventsResponse>(resp);
          return data?.events ?? [];
        },
      },
    },
  );

  useEffect(() => {
    if (!currentCode) {
      reset();
      return;
    }
    setContext(currentCode, currentKlineType as never);
  }, [currentCode, currentKlineType, setContext, reset]);

  // 把 orval 查询结果写入 store
  useEffect(() => {
    if (eventsQuery.isSuccess && eventsQuery.data) {
      setEvents(eventsQuery.data);
    } else if (eventsQuery.isError) {
      setError((eventsQuery.error as Error)?.message ?? 'load events failed');
    }
  }, [eventsQuery.isSuccess, eventsQuery.isError, eventsQuery.data, eventsQuery.error, setEvents, setError]);

  const lwcMarkers = useMemo(() => toLwcEventMarkers(markers), [markers]);

  const focusEvent = useEventStore((s) => s.focusEvent);
  const focusedEvent = useEventStore((s) => s.focusedEvent);
  const toggleOverlay = useEventStore((s) => s.toggleOverlay);
  const overlayEnabled = useEventStore((s) => s.overlayEnabled);

  return {
    markers: lwcMarkers,
    events,
    loading: loading || eventsQuery.isLoading,
    error: error ?? (eventsQuery.error as Error | null)?.message ?? null,
    focusedEvent,
    focusEvent,
    toggleOverlay,
    overlayEnabled,
  } as const;
}

/** 监听 WebSocket 的 signal_alert 推送，写入 store.alertQueue */
export function useSignalAlertListener() {
  const pushAlert = useEventStore((s) => s.pushAlert);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let retryTimer: number | null = null;

    const connect = () => {
      try {
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const url = `${proto}//${window.location.host}/ws`;
        ws = new WebSocket(url);

        ws.onmessage = (ev) => {
          try {
            const data = JSON.parse(ev.data);
            if (data && data.type === 'signal_alert' && data.data) {
              pushAlert(data.data);
            }
          } catch (e) {
            // ignore
          }
        };

        ws.onclose = () => {
          ws = null;
          // 自动重连（指数退避，5s）
          retryTimer = window.setTimeout(connect, 5000);
        };

        ws.onerror = () => {
          try {
            ws?.close();
          } catch (e) {
            // ignore
          }
        };
      } catch (e) {
        // ignore
      }
    };

    // 延迟 500ms 启动，避免 Vite 代理初始化冲突
    const startTimer = window.setTimeout(connect, 500);

    return () => {
      window.clearTimeout(startTimer);
      if (retryTimer) window.clearTimeout(retryTimer);
      try {
        ws?.close();
      } catch (e) {
        // ignore
      }
    };
  }, [pushAlert]);
}
