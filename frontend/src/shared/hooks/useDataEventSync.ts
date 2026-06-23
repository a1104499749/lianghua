/**
 * useDataEventSync — 数据事件 WebSocket 同步
 *
 * Phase 2 数据加载状态同步 hook，类似于 useWsQuerySync，
 * 监听 WebSocket 中的数据事件，同步到 LoadingStateBus 和可观测中心。
 *
 * 监听的事件类型：
 *   - asset_ready:      资产数据就绪 → LoadingStateBus.status = 'ready'
 *   - asset_stale:      资产数据过期 → LoadingStateBus.status = 'loading'（触发刷新）
 *   - quality_issue:    数据质量问题 → LoadingStateBus.status = 'error'（带错误信息）
 *   - loading_progress: 加载进度更新 → LoadingStateBus.progress 更新
 *
 * 工作原理：
 *   1. 订阅 wsService 全局消息流
 *   2. 按 msg.type 路由到对应的数据加载状态更新
 *   3. 通过 loadingStateBus 广播状态变化
 *   4. 同步更新 AppStore 中的系统进度（可选）
 *
 * 在 AppLayout 顶层挂载一次即可。
 */

import { loadingStateBus } from '@shared/hooks/useDataLoading';
import { useAppStore } from '@shared/store/useAppStore';
import { type WsMessage, wsService } from '@shared/services/wsService';
import { useEffect } from 'react';

// ── 事件数据类型 ──────────────────────────────────────────

interface AssetReadyData {
  /** 资产标识（如股票代码 "SH.600519" 或 "kline:SH.600519:K_DAY"） */
  asset_id: string;
  /** 数据类型：'kline' | 'factor' | 'quote' | 'orderbook' */
  data_type?: string;
  /** 数据版本号 */
  version?: string;
}

interface AssetStaleData {
  /** 资产标识 */
  asset_id: string;
  /** 过期原因 */
  reason?: string;
}

interface QualityIssueData {
  /** 资产标识 */
  asset_id: string;
  /** 问题描述 */
  message: string;
  /** 严重程度：'warning' | 'error' */
  severity?: 'warning' | 'error';
  /** 质量评分（0-100） */
  quality_score?: number;
}

interface LoadingProgressData {
  /** 资产标识 */
  asset_id: string;
  /** 进度（0-1） */
  progress: number;
  /** 当前阶段描述 */
  stage?: string;
  /** 进度 ID（用于系统进度条） */
  progress_id?: string;
}

// ── 事件路由 ──────────────────────────────────────────────

/**
 * WS 数据事件 → LoadingStateBus 状态更新路由
 */
function routeDataEvent(msg: WsMessage): void {
  const { type, data } = msg;

  switch (type) {
    // 资产就绪：设置为 ready 状态
    case 'asset_ready': {
      const payload = data as AssetReadyData | undefined;
      const assetId = payload?.asset_id;
      if (assetId) {
        loadingStateBus.setStatus(assetId, 'ready', 1);
      }
      break;
    }

    // 资产过期：设置为 loading 状态，触发刷新
    case 'asset_stale': {
      const payload = data as AssetStaleData | undefined;
      const assetId = payload?.asset_id;
      if (assetId) {
        loadingStateBus.setStatus(assetId, 'loading', 0);
      }
      break;
    }

    // 质量问题：根据严重程度设置 error 或 warning
    case 'quality_issue': {
      const payload = data as QualityIssueData | undefined;
      const assetId = payload?.asset_id;
      if (assetId && payload) {
        const severity = payload.severity ?? 'error';
        if (severity === 'error') {
          loadingStateBus.setStatus(assetId, 'error', 0, payload.message);
        } else {
          // warning 级别不改变状态，仅更新进度/保留当前状态
          const current = loadingStateBus.getStatus(assetId);
          loadingStateBus.setStatus(assetId, current.status, current.progress, payload.message);
        }
      }
      break;
    }

    // 加载进度：更新进度值
    case 'loading_progress': {
      const payload = data as LoadingProgressData | undefined;
      const assetId = payload?.asset_id;
      if (assetId && payload !== undefined) {
        const progress = Math.max(0, Math.min(1, payload.progress));
        loadingStateBus.setStatus(assetId, 'loading', progress);

        // 同步到系统进度条（如果有 progress_id）
        if (payload.progress_id) {
          try {
            const updateSystemProgress = useAppStore.getState().updateSystemProgress;
            updateSystemProgress(
              payload.progress_id,
              payload.stage ?? '加载中…',
              progress * 100,
            );
          } catch {
            // store 未初始化时忽略
          }
        }
      }
      break;
    }

    // 不处理的消息类型：静默忽略
    default:
      break;
  }
}

// ── Hook ──────────────────────────────────────────────────

/**
 * 数据事件 WebSocket 同步 hook
 *
 * 监听数据相关的 WS 事件（asset_ready / asset_stale / quality_issue / loading_progress），
 * 同步到 LoadingStateBus。
 *
 * 在 AppLayout 顶层调用一次即可全局生效。
 */
export function useDataEventSync(): void {
  useEffect(() => {
    // 确保全局 WS 连接已建立（幂等：若已连接则直接返回）
    wsService.connect();

    const unsubscribe = wsService.onMessage((msg) => {
      try {
        routeDataEvent(msg);
      } catch (err) {
        console.error('[useDataEventSync] route error:', err);
      }
    });

    return unsubscribe;
  }, []);
}

// ── 工具函数（导出用于测试或手动触发） ─────────────────

/**
 * 手动标记资产就绪（供业务代码直接调用）
 */
export function markAssetReady(assetId: string, version?: string): void {
  loadingStateBus.setStatus(assetId, 'ready', 1);
  if (import.meta.env.DEV) {
    console.debug('[data-event] asset ready:', assetId, version ?? '');
  }
}

/**
 * 手动标记资产过期（供业务代码直接调用）
 */
export function markAssetStale(assetId: string, reason?: string): void {
  loadingStateBus.setStatus(assetId, 'loading', 0);
  if (import.meta.env.DEV) {
    console.debug('[data-event] asset stale:', assetId, reason ?? '');
  }
}

/**
 * 手动报告质量问题（供业务代码直接调用）
 */
export function reportQualityIssue(
  assetId: string,
  message: string,
  severity: 'warning' | 'error' = 'error',
): void {
  if (severity === 'error') {
    loadingStateBus.setStatus(assetId, 'error', 0, message);
  } else {
    const current = loadingStateBus.getStatus(assetId);
    loadingStateBus.setStatus(assetId, current.status, current.progress, message);
  }
}

/**
 * 手动更新加载进度（供业务代码直接调用）
 */
export function updateLoadingProgress(
  assetId: string,
  progress: number,
  stage?: string,
): void {
  const clamped = Math.max(0, Math.min(1, progress));
  loadingStateBus.setStatus(assetId, 'loading', clamped);
  if (import.meta.env.DEV) {
    console.debug('[data-event] progress:', assetId, `${(clamped * 100).toFixed(0)}%`, stage ?? '');
  }
}

export default useDataEventSync;
