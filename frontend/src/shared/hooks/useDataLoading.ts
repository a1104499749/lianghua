/**
 * useDataLoading — 轻量级数据加载状态管理
 *
 * 提供 LoadingStateBus 状态总线 + React hooks，用于统一管理多资产的加载状态。
 * 适用于骨架屏、进度条、错误提示等场景。
 *
 * Phase 1 核心能力：
 *   - 单个资产的加载状态订阅（useDataLoading）
 *   - 多资产的整体加载状态聚合（useMultiDataLoading）
 *   - 发布-订阅模式，支持跨组件状态同步
 */

import { useEffect, useState } from 'react';

// ── 类型定义 ──────────────────────────────────────────────

export type LoadingStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface LoadingState {
  status: LoadingStatus;
  /** 0-1，加载进度。未实现进度的场景恒为 0（loading）或 1（ready） */
  progress: number;
  /** 错误信息，仅 status === 'error' 时有值 */
  error?: string;
}

const DEFAULT_STATE: LoadingState = { status: 'idle', progress: 0 };

// ── LoadingStateBus ──────────────────────────────────────

/**
 * 加载状态总线。
 *
 * 维护 assetId -> LoadingState 的映射，支持订阅单个资产或全部资产的状态变化。
 * 全局单例 loadingStateBus 供应用各处使用。
 */
export class LoadingStateBus {
  private states: Map<string, LoadingState> = new Map();
  private listeners: Map<string, Set<(state: LoadingState) => void>> = new Map();
  private allListeners: Set<(assetId: string, state: LoadingState) => void> = new Set();

  /**
   * 设置某个资产的加载状态。
   * 状态变化时通知所有订阅者。
   */
  setStatus(assetId: string, status: LoadingStatus, progress?: number, error?: string): void {
    const prev = this.states.get(assetId) ?? DEFAULT_STATE;
    const next: LoadingState = {
      status,
      progress: progress ?? (status === 'ready' ? 1 : prev.progress),
      error: status === 'error' ? error : undefined,
    };

    // 状态未变化则跳过，避免不必要的通知
    if (
      prev.status === next.status &&
      prev.progress === next.progress &&
      prev.error === next.error
    ) {
      return;
    }

    this.states.set(assetId, next);
    this.notify(assetId, next);
  }

  /**
   * 获取某个资产的加载状态。
   * 不存在时返回 idle 状态。
   */
  getStatus(assetId: string): LoadingState {
    return this.states.get(assetId) ?? { ...DEFAULT_STATE };
  }

  /**
   * 订阅单个资产的状态变化。
   * 返回取消订阅函数。
   */
  subscribe(assetId: string, callback: (state: LoadingState) => void): () => void {
    if (!this.listeners.has(assetId)) {
      this.listeners.set(assetId, new Set());
    }
    const set = this.listeners.get(assetId)!;
    set.add(callback);

    // 立即推送一次当前状态，保证订阅者有初始值
    const current = this.states.get(assetId);
    if (current) {
      callback(current);
    }

    return () => {
      set.delete(callback);
      if (set.size === 0) {
        this.listeners.delete(assetId);
      }
    };
  }

  /**
   * 订阅所有资产的状态变化。
   * 返回取消订阅函数。
   */
  subscribeAll(callback: (assetId: string, state: LoadingState) => void): () => void {
    this.allListeners.add(callback);

    // 立即推送所有现有状态
    this.states.forEach((state, id) => {
      callback(id, state);
    });

    return () => {
      this.allListeners.delete(callback);
    };
  }

  /** 清空所有状态和监听器（主要用于测试） */
  clear(): void {
    this.states.clear();
    this.listeners.clear();
    this.allListeners.clear();
  }

  // ── 内部方法 ──

  private notify(assetId: string, state: LoadingState): void {
    // 单资产订阅者
    const assetListeners = this.listeners.get(assetId);
    if (assetListeners) {
      assetListeners.forEach((cb) => {
        try {
          cb(state);
        } catch {
          // 忽略单个监听器的错误，不影响其他监听器
        }
      });
    }

    // 全量订阅者
    this.allListeners.forEach((cb) => {
      try {
        cb(assetId, state);
      } catch {
        // 同上
      }
    });
  }
}

/** 全局单例 */
export const loadingStateBus = new LoadingStateBus();

// ── React Hooks ──────────────────────────────────────────

/**
 * 订阅单个资产的加载状态。
 *
 * @param assetId 资产标识
 * @returns 当前加载状态（响应式，状态变化时触发重渲染）
 */
export function useDataLoading(assetId: string): LoadingState {
  const [state, setState] = useState<LoadingState>(() => loadingStateBus.getStatus(assetId));

  useEffect(() => {
    // 订阅前先获取最新状态（防止 bus 在 render 与 effect 之间发生变化）
    setState(loadingStateBus.getStatus(assetId));

    const unsubscribe = loadingStateBus.subscribe(assetId, (s) => {
      setState({ ...s });
    });

    return unsubscribe;
  }, [assetId]);

  return state;
}

/**
 * 订阅多个资产的整体加载状态。
 *
 * 整体状态计算规则：
 *   - 只要有一个 error → overallStatus = 'error'
 *   - 只要有一个 loading → overallStatus = 'loading'
 *   - 全部 ready → overallStatus = 'ready'
 *   - 全部 idle → overallStatus = 'idle'
 *
 * 整体进度 = 所有资产进度的平均值。
 *
 * @param assetIds 资产标识数组
 */
export function useMultiDataLoading(assetIds: string[]): {
  overallStatus: LoadingStatus;
  overallProgress: number;
  states: Record<string, LoadingState>;
} {
  const [states, setStates] = useState<Record<string, LoadingState>>(() => {
    const initial: Record<string, LoadingState> = {};
    for (const id of assetIds) {
      initial[id] = loadingStateBus.getStatus(id);
    }
    return initial;
  });

  useEffect(() => {
    // 重置为当前最新状态
    const current: Record<string, LoadingState> = {};
    for (const id of assetIds) {
      current[id] = loadingStateBus.getStatus(id);
    }
    setStates(current);

    const unsubscribers: Array<() => void> = [];

    for (const id of assetIds) {
      const unsub = loadingStateBus.subscribe(id, (s) => {
        setStates((prev) => {
          // 只有状态真的变化时才更新引用
          const prevState = prev[id];
          if (
            prevState &&
            prevState.status === s.status &&
            prevState.progress === s.progress &&
            prevState.error === s.error
          ) {
            return prev;
          }
          return { ...prev, [id]: { ...s } };
        });
      });
      unsubscribers.push(unsub);
    }

    return () => {
      unsubscribers.forEach((unsub) => unsub());
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assetIds.join('|')]);

  // 计算整体状态和进度
  const overall = computeOverallStatus(assetIds.map((id) => states[id] ?? DEFAULT_STATE));

  return {
    overallStatus: overall.status,
    overallProgress: overall.progress,
    states,
  };
}

// ── 工具函数 ──────────────────────────────────────────────

/**
 * 根据多个加载状态计算整体状态。
 *
 * 优先级：error > loading > idle > ready
 * 进度取所有状态进度的平均值。
 */
export function computeOverallStatus(states: LoadingState[]): LoadingState {
  if (states.length === 0) {
    return { status: 'ready', progress: 1 };
  }

  let hasError = false;
  let hasLoading = false;
  let hasIdle = false;
  let totalProgress = 0;
  let firstError: string | undefined;

  for (const s of states) {
    totalProgress += s.progress;
    if (s.status === 'error') {
      hasError = true;
      if (!firstError && s.error) {
        firstError = s.error;
      }
    } else if (s.status === 'loading') {
      hasLoading = true;
    } else if (s.status === 'idle') {
      hasIdle = true;
    }
  }

  const avgProgress = totalProgress / states.length;

  if (hasError) {
    return { status: 'error', progress: avgProgress, error: firstError };
  }
  if (hasLoading) {
    return { status: 'loading', progress: avgProgress };
  }
  if (hasIdle) {
    return { status: 'idle', progress: avgProgress };
  }
  return { status: 'ready', progress: 1 };
}
