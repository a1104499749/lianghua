/**
 * useTaskProgress — Custom hook for subscribing to task-specific progress events.
 *
 * Reads from the global useAppStore (populated by WebSocket progress broadcasts)
 * and provides a convenient API for tracking individual task progress.
 *
 * @example
 * ```tsx
 * const { progress, message, isRunning, percent } = useTaskProgress('data_fetch');
 * ```
 */

import { useCallback, useEffect, useRef } from 'react';
import { useAppStore } from '@/stores/useAppStore';

interface TaskProgressState {
  /** Progress percentage (0-100) */
  percent: number;
  /** Human-readable progress message */
  message: string;
  /** Whether the task is currently running */
  isRunning: boolean;
  /** Raw progress value from store */
  progress: number;
  /** Current task ID */
  taskId: string;
}

interface UseTaskProgressOptions {
  /** Task ID to filter progress events. If empty, reads the global progress. */
  taskId?: string;
  /** Callback when task completes (status === 'done') */
  onComplete?: () => void;
  /** Callback when task errors (status === 'error') */
  onError?: (message: string) => void;
  /** Callback on each progress update */
  onProgress?: (percent: number, message: string) => void;
}

/**
 * Subscribe to task progress from the global store.
 *
 * The store is populated by WebSocket progress broadcasts from the backend.
 * All data-fetching and analysis operations broadcast progress with a task_id
 * (e.g., 'data_fetch', 'fetch_single', 'backtest_all').
 */
export function useTaskProgress(options: UseTaskProgressOptions = {}): TaskProgressState {
  const { taskId = '', onComplete, onError, onProgress } = options;

  const progressPercent = useAppStore((s) => s.progressPercent);
  const progressMessage = useAppStore((s) => s.progressMessage);
  const progressVisible = useAppStore((s) => s.progressVisible);
  const progressTaskId = useAppStore((s) => s.progressTaskId);

  // Stable refs for callbacks to avoid re-subscribing
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;
  const onProgressRef = useRef(onProgress);
  onProgressRef.current = onProgress;

  // Track completion state to fire callbacks only once
  const prevVisibleRef = useRef(false);

  useEffect(() => {
    // Detect transition: visible → hidden (task completed)
    if (prevVisibleRef.current && !progressVisible) {
      if (progressPercent >= 100) {
        onCompleteRef.current?.();
      } else if (progressMessage.toLowerCase().includes('失败') || progressMessage.toLowerCase().includes('error')) {
        onErrorRef.current?.(progressMessage);
      }
    }
    prevVisibleRef.current = progressVisible;
  }, [progressVisible, progressPercent, progressMessage]);

  // Fire onProgress callback
  useEffect(() => {
    if (progressVisible && (!taskId || progressTaskId === taskId)) {
      onProgressRef.current?.(progressPercent, progressMessage);
    }
  }, [progressVisible, progressTaskId, progressPercent, progressMessage, taskId]);

  // If a specific taskId is requested, only show matching progress
  const matchesTask = !taskId || progressTaskId === taskId;

  return {
    percent: matchesTask ? progressPercent : 0,
    message: matchesTask ? progressMessage : '',
    isRunning: matchesTask && progressVisible && progressPercent < 100,
    progress: matchesTask ? progressPercent : 0,
    taskId: progressTaskId,
  };
}

/**
 * Programmatic progress control — for client-side operations that don't
 * go through WebSocket (e.g., local computations, file processing).
 *
 * Directly writes to the global app store.
 */
export function useManualProgress() {
  const setProgress = useAppStore((s) => s.setProgress);
  const hideProgress = useAppStore((s) => s.hideProgress);

  const update = useCallback(
    (percent: number, message: string, taskId = 'manual') => {
      setProgress({
        task_id: taskId,
        progress: percent,
        detail: message,
        status: 'running',
        current: percent,
        total: 100,
      });
    },
    [setProgress],
  );

  const done = useCallback(
    (message = '完成', taskId = 'manual') => {
      setProgress({
        task_id: taskId,
        progress: 100,
        detail: message,
        status: 'done',
      });
      // Auto-hide after 2 seconds
      setTimeout(() => hideProgress(), 2000);
    },
    [setProgress, hideProgress],
  );

  const hide = useCallback(() => {
    hideProgress();
  }, [hideProgress]);

  return { update, done, hide };
}
