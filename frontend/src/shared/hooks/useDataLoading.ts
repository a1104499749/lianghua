/**
 * useDataLoading — 数据加载状态 Hook
 *
 * 职责：
 *   1. 订阅 WebSocket 数据事件（data.asset_ready / data.asset_stale / data.loading_progress）
 *   2. 将事件路由到 LoadingStateBus
 *   3. 提供便捷的资产状态查询
 *
 * 用法：
 *   // 在 AppLayout 顶层挂载一次
 *   useDataLoading();
 *
 *   // 在组件中查询状态
 *   const status = useAssetLoadStatus('kline:SH.600519:K_DAY');
 */

import { useEffect } from 'react';
import { useLoadingStateBus, makeAssetId } from '@shared/store/useLoadingStateBus';
import { wsService } from '@shared/services/wsService';
import type { AssetLoadStatus } from '@shared/store/useLoadingStateBus';

/** WS 数据事件消息类型 */
const DATA_EVENT_TYPES = [
  'data.asset_ready',
  'data.asset_stale',
  'data.asset_updated',
  'data.asset_error',
  'data.loading_progress',
  'data.quality_issue',
] as const;

/**
 * 顶层 Hook：订阅 WS 数据事件，驱动 LoadingStateBus
 * 在 AppLayout 挂载一次即可
 */
export function useDataLoadingSync(): void {
  const setLoading = useLoadingStateBus((s) => s.setLoading);
  const setProgress = useLoadingStateBus((s) => s.setProgress);
  const setReady = useLoadingStateBus((s) => s.setReady);
  const setStale = useLoadingStateBus((s) => s.setStale);
  const setError = useLoadingStateBus((s) => s.setError);

  useEffect(() => {
    const unsubscribe = wsService.onMessage((msg) => {
      const type = msg.type as string;
      if (!DATA_EVENT_TYPES.includes(type as typeof DATA_EVENT_TYPES[number])) return;

      const data = msg.data as Record<string, unknown>;
      const assetId = data.asset_id as string | undefined;
      if (!assetId) return;

      switch (type) {
        case 'data.asset_ready':
          setReady(assetId);
          break;
        case 'data.asset_stale':
          setStale(assetId);
          break;
        case 'data.asset_error':
          setError(assetId, (data.error_message as string) ?? '加载失败');
          break;
        case 'data.loading_progress': {
          const progress = (data.progress as number) ?? 0;
          const message = (data.message as string) ?? undefined;
          setProgress(assetId, progress, message);
          break;
        }
        default:
          break;
      }
    });

    return () => {
      unsubscribe();
    };
  }, [setLoading, setProgress, setReady, setStale, setError]);
}

/**
 * 查询指定资产的加载状态
 */
export function useAssetLoadStatus(assetId: string): AssetLoadStatus {
  return useLoadingStateBus((s) => s.assets[assetId]?.status ?? 'idle');
}

/**
 * 查询指定资产的加载进度
 */
export function useAssetProgress(assetId: string): number {
  return useLoadingStateBus((s) => s.assets[assetId]?.progress ?? 0);
}

/**
 * 查询全局是否有任何资产在加载
 */
export function useIsAnyLoading(): boolean {
  return useLoadingStateBus((s) => s.globalLoadingCount > 0);
}

/**
 * 便捷构造 K 线 asset_id
 */
export function klineAssetId(symbol: string, period: string): string {
  return makeAssetId('kline', symbol, period);
}

/**
 * 便捷构造因子 asset_id
 */
export function factorAssetId(symbol: string, period: string, factorName: string): string {
  return makeAssetId('factor', symbol, period, factorName);
}
