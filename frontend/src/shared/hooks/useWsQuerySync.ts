/**
 * useWsQuerySync — WebSocket push → React Query 缓存自动刷新
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §6.2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §4.6
 *
 * 工作原理：
 *   1. 订阅 wsService 全局消息流
 *   2. 按 msg.type 路由到对应 queryKey
 *   3. 触发 queryClient.invalidateQueries 或 setQueryData
 *
 * 消息类型 → 缓存刷新映射：
 *   - price_update        → invalidate quote.realtime / kline（orval key: ['/api/v1/market-data/kline', params]）
 *   - alert_triggered     → invalidate monitor.alerts / monitor.history
 *   - alert               → invalidate monitor.alerts
 *   - backtest_progress   → setQueryData backtest.result（部分更新）
 *   - backtest_result     → invalidate backtest.list / backtest.result
 *   - anomaly_detected    → invalidate monitor.alerts
 *   - anomaly             → invalidate monitor.alerts
 *   - progress            → 通用进度，不触发缓存刷新
 *   - realtime_quote      → 由 useRealtimeQuote 直接订阅，不触发 RQ 缓存刷新
 *   - realtime_orderbook  → 由专用 hook 直接订阅，不触发 RQ 缓存刷新
 *   - signal_alert        → 由因子系统专用 hook 直接订阅，不触发 RQ 缓存刷新
 *
 * 在 AppLayout 顶层挂载一次即可。
 */

import { queryClient } from '@infrastructure/cache/queryClient';
import { queryKeys } from '@infrastructure/cache/queryKeys';
import { type WsMessage, wsService } from '@shared/services/wsService';
import { useEffect } from 'react';

/**
 * WS 消息 → queryClient 缓存刷新路由表
 */
function routeWsMessageToQuery(msg: WsMessage): void {
  const { type, data } = msg;

  switch (type) {
    // 行情更新：刷新实时行情 + K 线数据
    case 'price_update': {
      const symbol = (data as { code?: string })?.code;
      if (symbol) {
        queryClient.invalidateQueries({ queryKey: ['quote', 'realtime'] });
        queryClient.invalidateQueries({ queryKey: ['/api/v1/market-data/kline', { code: symbol }] });
      } else {
        queryClient.invalidateQueries({ queryKey: ['quote'] });
      }
      break;
    }

    // 告警触发：刷新告警列表 + 历史
    case 'alert_triggered':
    case 'alert': {
      queryClient.invalidateQueries({ queryKey: ['monitor', 'alerts'] });
      queryClient.invalidateQueries({ queryKey: ['monitor', 'history'] });
      // 同时刷新 K 线 markers（monitor 来源）
      const code = (data as { code?: string })?.code;
      if (code) {
        queryClient.invalidateQueries({ queryKey: ['kline', 'markers', code] });
      }
      break;
    }

    // 异常检测：刷新告警列表
    case 'anomaly_detected':
    case 'anomaly': {
      queryClient.invalidateQueries({ queryKey: ['monitor', 'alerts'] });
      break;
    }

    // 回测进度：部分更新 result 缓存
    case 'backtest_progress': {
      const runId = (data as { run_id?: string; runId?: string })?.run_id ?? (data as { runId?: string })?.runId;
      if (runId) {
        queryClient.setQueryData(queryKeys.backtest.result(runId), (old: unknown) => {
          const oldObj = (old ?? {}) as Record<string, unknown>;
          const dataObj = (data ?? {}) as Record<string, unknown>;
          return { ...oldObj, ...dataObj };
        });
      }
      break;
    }

    // 回测完成：刷新列表 + 结果
    case 'backtest_result': {
      const runId = (data as { run_id?: string; runId?: string })?.run_id ?? (data as { runId?: string })?.runId;
      queryClient.invalidateQueries({ queryKey: ['backtest', 'list'] });
      if (runId) {
        queryClient.invalidateQueries({ queryKey: queryKeys.backtest.result(runId) });
        queryClient.invalidateQueries({ queryKey: queryKeys.backtest.trades(runId) });
      }
      break;
    }

    // 系统消息 / pong / progress / 因子计算进度：不触发缓存刷新
    case 'system':
    case 'pong':
    case 'progress':
    case 'factor_calc_progress':
      break;

    // 实时行情 / 盘口 / 因子信号：由专用 hook（useRealtimeQuote 等）直接订阅处理，
    // 不需要走 RQ 缓存刷新路径。这里显式声明 no-op 以消除 dev 警告。
    case 'realtime_quote':
    case 'realtime_orderbook':
    case 'signal_alert':
      break;

    default: {
      // 未知类型：开发期打印警告
      if (import.meta.env.DEV) {
        console.warn('[useWsQuerySync] unknown WS message type:', type);
      }
    }
  }
}

/**
 * WebSocket → React Query 缓存同步 hook
 *
 * 在 AppLayout 顶层调用一次即可全局生效。
 */
export function useWsQuerySync(): void {
  useEffect(() => {
    // 确保全局 WS 连接已建立（幂等：若已连接则直接返回）
    wsService.connect();

    const unsubscribe = wsService.onMessage((msg) => {
      try {
        routeWsMessageToQuery(msg);
      } catch (err) {
        console.error('[useWsQuerySync] route error:', err);
      }
    });
    return unsubscribe;
  }, []);
}

export default useWsQuerySync;
