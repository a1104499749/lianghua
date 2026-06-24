/**
 * LoadingStateBus — 数据加载状态总线（状态驱动 UI）
 *
 * 设计哲学：前端 DDD 管"代码怎么组织"，状态驱动管"UI 怎么变"。
 *
 * 职责：
 *   1. 管理各数据资产的加载状态（idle/loading/ready/error）
 *   2. 订阅 WebSocket 数据事件（asset_ready/asset_stale/loading_progress）
 *   3. 驱动骨架屏显示/隐藏
 *   4. 上报加载进度到状态栏
 *
 * 与 useWsQuerySync 的分工：
 *   - useWsQuerySync：WS 消息 → React Query 缓存刷新（数据层）
 *   - LoadingStateBus：WS 消息 → 加载状态 → 骨架屏（UI 层）
 *
 * asset_id 格式与后端一致：{asset_type}:{symbol}:{period}
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';

/** 数据资产加载状态 */
export type AssetLoadStatus = 'idle' | 'loading' | 'ready' | 'stale' | 'error';

/** 单个资产的加载状态 */
export interface AssetLoadState {
  status: AssetLoadStatus;
  progress: number; // 0.0 ~ 1.0
  message: string;
  error?: string;
  /** 开始加载的时间戳（ms），用于计算耗时 */
  startedAt?: number;
  /** 就绪时间戳（ms） */
  readyAt?: number;
}

/** LoadingStateBus 状态 */
interface LoadingStateBusState {
  /** asset_id → 加载状态 */
  assets: Record<string, AssetLoadState>;
  /** 全局加载计数（>0 时状态栏显示加载中） */
  globalLoadingCount: number;

  // Actions
  setLoading: (assetId: string, message?: string) => void;
  setProgress: (assetId: string, progress: number, message?: string) => void;
  setReady: (assetId: string) => void;
  setStale: (assetId: string) => void;
  setError: (assetId: string, error: string) => void;
  reset: (assetId: string) => void;
  clearAll: () => void;
  getAssetState: (assetId: string) => AssetLoadState | undefined;
  isAnyLoading: () => boolean;
}

/** 默认状态 */
const DEFAULT_STATE: AssetLoadState = {
  status: 'idle',
  progress: 0,
  message: '',
};

export const useLoadingStateBus = create<LoadingStateBusState>()(
  devtools((set, get) => ({
    assets: {},
    globalLoadingCount: 0,

    setLoading: (assetId, message = '加载中...') => {
      set((state) => {
        const prev = state.assets[assetId];
        const wasLoading = prev?.status === 'loading';
        return {
          assets: {
            ...state.assets,
            [assetId]: {
              status: 'loading',
              progress: 0,
              message,
              startedAt: Date.now(),
            },
          },
          globalLoadingCount: state.globalLoadingCount + (wasLoading ? 0 : 1),
        };
      });
    },

    setProgress: (assetId, progress, message) => {
      set((state) => {
        const prev = state.assets[assetId];
        if (!prev || prev.status !== 'loading') return state;
        return {
          assets: {
            ...state.assets,
            [assetId]: {
              ...prev,
              progress: Math.min(progress, 1),
              message: message ?? prev.message,
            },
          },
        };
      });
    },

    setReady: (assetId) => {
      set((state) => {
        const prev = state.assets[assetId];
        const wasLoading = prev?.status === 'loading';
        return {
          assets: {
            ...state.assets,
            [assetId]: {
              status: 'ready',
              progress: 1,
              message: '',
              startedAt: prev?.startedAt,
              readyAt: Date.now(),
            },
          },
          globalLoadingCount: Math.max(0, state.globalLoadingCount - (wasLoading ? 1 : 0)),
        };
      });
    },

    setStale: (assetId) => {
      set((state) => {
        const prev = state.assets[assetId];
        const wasLoading = prev?.status === 'loading';
        return {
          assets: {
            ...state.assets,
            [assetId]: {
              ...DEFAULT_STATE,
              status: 'stale',
            },
          },
          globalLoadingCount: Math.max(0, state.globalLoadingCount - (wasLoading ? 1 : 0)),
        };
      });
    },

    setError: (assetId, error) => {
      set((state) => {
        const prev = state.assets[assetId];
        const wasLoading = prev?.status === 'loading';
        return {
          assets: {
            ...state.assets,
            [assetId]: {
              status: 'error',
              progress: 0,
              message: '',
              error,
              startedAt: prev?.startedAt,
            },
          },
          globalLoadingCount: Math.max(0, state.globalLoadingCount - (wasLoading ? 1 : 0)),
        };
      });
    },

    reset: (assetId) => {
      set((state) => {
        const prev = state.assets[assetId];
        const wasLoading = prev?.status === 'loading';
        const newAssets = { ...state.assets };
        delete newAssets[assetId];
        return {
          assets: newAssets,
          globalLoadingCount: Math.max(0, state.globalLoadingCount - (wasLoading ? 1 : 0)),
        };
      });
    },

    clearAll: () => {
      set({ assets: {}, globalLoadingCount: 0 });
    },

    getAssetState: (assetId) => get().assets[assetId],

    isAnyLoading: () => get().globalLoadingCount > 0,
  })),
);

/**
 * 构造标准 asset_id（与后端 make_asset_id 一致）
 */
export function makeAssetId(
  assetType: string,
  symbol?: string,
  period?: string,
  extra?: string,
): string {
  const parts = [assetType];
  if (symbol) parts.push(symbol);
  if (period) parts.push(period);
  if (extra) parts.push(extra);
  return parts.join(':');
}
