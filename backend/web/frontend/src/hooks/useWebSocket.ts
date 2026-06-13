/**
 * useWebSocket hook - React bindings for the WebSocket service.
 *
 * Bridges wsService (singleton) with the Zustand global store so that
 * UI components can read `wsStatus` / progress from `useAppStore`.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { wsService, type WsMessage, type WsMessageType } from '../services/wsService';
import { useAppStore } from '../stores/useAppStore';
import type { WsStatus } from '../types/common';

interface UseWebSocketOptions {
  autoConnect?: boolean;
  onMessage?: (message: WsMessage) => void;
}

interface UseWebSocketReturn {
  status: WsStatus;
  lastMessage: WsMessage | null;
  send: (data: Record<string, unknown>) => void;
  connect: () => void;
  disconnect: () => void;
  subscribe: (messageType: WsMessageType, handler: (data: unknown) => void) => () => void;
  subscribeByTaskId: (taskId: string, handler: (data: unknown) => void) => () => void;
}

/**
 * Hook for managing WebSocket connection with automatic connect/disconnect lifecycle.
 *
 * Status and progress are synced to the global `useAppStore` so that any
 * component (Header, StatusBar, etc.) can react to connection changes.
 *
 * @example
 * ```tsx
 * const { status, lastMessage, send, subscribe, subscribeByTaskId } = useWebSocket({ autoConnect: true });
 *
 * useEffect(() => {
 *   return subscribe('price_update', (data) => {
 *     setPrices(data);
 *   });
 * }, [subscribe]);
 * ```
 */
export function useWebSocket(options: UseWebSocketOptions = {}): UseWebSocketReturn {
  const { autoConnect = true, onMessage } = options;

  // Read status from the global store (single source of truth for UI)
  const status = useAppStore((s) => s.wsStatus);
  const [lastMessage, setLastMessage] = useState<WsMessage | null>(null);

  // Stable ref for the optional onMessage callback — avoids re-subscribing
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  const taskIdHandlersRef = useRef<Map<string, Set<(data: unknown) => void>>>(new Map());

  // ── Connection lifecycle ──────────────────────────────────────────────
  useEffect(() => {
    // Bridge wsService status → Zustand store
    const unsubStatus = wsService.onStatusChange((newStatus) => {
      useAppStore.getState().setWsStatus(newStatus);
    });

    if (autoConnect) {
      // Small delay to let Vite dev server proxy fully initialize
      const timer = setTimeout(() => wsService.connect(), 500);
      return () => clearTimeout(timer);
    }

    return () => {
      unsubStatus();
      if (autoConnect) {
        wsService.disconnect();
      }
    };
  }, [autoConnect]);

  // ── Unified message listener (single subscription) ────────────────────
  useEffect(() => {
    return wsService.onMessage((message) => {
      // 1. Update lastMessage for hook consumers
      setLastMessage(message);

      // 2. Forward to optional caller callback
      onMessageRef.current?.(message);

      // 3. Dispatch progress events → Zustand store (for WebSocketProgress bar)
      if (message.type === 'progress') {
        const data = message.data as Record<string, unknown> | undefined;
        if (data) {
          useAppStore.getState().setProgress({
            task_id: data.task_id as string | undefined,
            progress: data.progress as number | undefined,
            current: data.current as number | undefined,
            total: data.total as number | undefined,
            status: data.status as string | undefined,
            detail: data.detail as string | undefined,
          });
        }

        // 4. Dispatch to task-specific handlers
        const taskId = data?.task_id as string | undefined;
        if (taskId && taskIdHandlersRef.current.has(taskId)) {
          taskIdHandlersRef.current.get(taskId)!.forEach((handler) => handler(message.data));
        }
      }
    });
  }, []);

  // ── Stable callbacks ──────────────────────────────────────────────────
  const send = useCallback((data: Record<string, unknown>) => {
    wsService.send(data);
  }, []);

  const connect = useCallback(() => {
    wsService.connect();
  }, []);

  const disconnect = useCallback(() => {
    wsService.disconnect();
  }, []);

  const subscribe = useCallback(
    (messageType: WsMessageType, handler: (data: unknown) => void) => {
      return wsService.onMessage((message) => {
        if (message.type === messageType) {
          handler(message.data);
        }
      });
    },
    [],
  );

  /**
   * Subscribe to progress events for a specific task ID.
   * Returns an unsubscribe function.
   */
  const subscribeByTaskId = useCallback(
    (taskId: string, handler: (data: unknown) => void): (() => void) => {
      const handlers = taskIdHandlersRef.current;
      if (!handlers.has(taskId)) {
        handlers.set(taskId, new Set());
      }
      handlers.get(taskId)!.add(handler);

      return () => {
        const taskHandlers = handlers.get(taskId);
        if (taskHandlers) {
          taskHandlers.delete(handler);
          if (taskHandlers.size === 0) {
            handlers.delete(taskId);
          }
        }
      };
    },
    [],
  );

  return { status, lastMessage, send, connect, disconnect, subscribe, subscribeByTaskId };
}
