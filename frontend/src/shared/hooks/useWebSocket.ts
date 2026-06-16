/**
 * useWebSocket - React bindings for the WebSocket service.
 *
 * 单一真相源：状态从 useAppStore.wsStatus 读取，
 * 这样所有组件（Header / StatusBar）都能响应连接变化。
 *
 * 用法:
 *   const { status, lastMessage, send, subscribe, subscribeByTaskId } = useWebSocket({ autoConnect: true });
 *   useEffect(() => subscribe('price_update', (data) => setPrices(data)), [subscribe]);
 */

import { useEffect, useState, useCallback } from 'react';
import { wsService, type WsMessage, type WsMessageType } from '@shared/services/wsService';
import { useAppStore } from '@shared/store/useAppStore';
import type { WsStatus } from '@shared/types/common';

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
}

export function useWebSocket(options: UseWebSocketOptions = {}): UseWebSocketReturn {
  const { autoConnect = true, onMessage } = options;

  // Read status from the global store (single source of truth for UI)
  const status = useAppStore((s) => s.wsStatus);
  const [lastMessage, setLastMessage] = useState<WsMessage | null>(null);

  // Auto connect / disconnect on mount
  useEffect(() => {
    if (autoConnect) wsService.connect();
    return () => {
      // Don't auto-disconnect on unmount — other components may still need it
    };
  }, [autoConnect]);

  // Subscribe to all messages for this hook instance
  useEffect(() => {
    if (!onMessage) return;
    return wsService.onMessage((msg) => {
      setLastMessage(msg);
      onMessage(msg);
    });
  }, [onMessage]);

  // Type-based subscription
  const subscribe = useCallback(
    (messageType: WsMessageType, handler: (data: unknown) => void): (() => void) => {
      return wsService.onMessage((msg) => {
        if (msg.type === messageType) handler(msg.data);
      });
    },
    [],
  );

  return {
    status,
    lastMessage,
    send: wsService.send.bind(wsService),
    connect: wsService.connect.bind(wsService),
    disconnect: wsService.disconnect.bind(wsService),
    subscribe,
  };
}
