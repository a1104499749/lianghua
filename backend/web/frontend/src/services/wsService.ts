/**
 * WebSocket service - low-level connection management.
 * Higher-level hook (useWebSocket) builds on top of this.
 */

import type { WsStatus } from '../types/common';

/** WebSocket message types */
export type WsMessageType =
  | 'price_update'
  | 'alert_triggered'
  | 'alert'
  | 'backtest_progress'
  | 'backtest_result'
  | 'anomaly_detected'
  | 'anomaly'
  | 'progress'
  | 'system'
  | 'pong';

/** Parsed WebSocket message */
export interface WsMessage {
  type: string;
  data: unknown;
  timestamp: string;
}

export type WsMessageHandler = (message: WsMessage) => void;

const WS_URL =
  (window.location.protocol === 'https:' ? 'wss://' : 'ws://') +
  window.location.host +
  '/ws';

/** Default heartbeat interval in ms */
const HEARTBEAT_INTERVAL = 30_000;

class WsService {
  private socket: WebSocket | null = null;
  private status: WsStatus = 'disconnected';
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 10;
  private baseReconnectDelay = 1000;
  private listeners: Set<WsMessageHandler> = new Set();
  private statusListeners: Set<(status: WsStatus) => void> = new Set();
  private _intentionalDisconnect = false;

  /** Connect to the WebSocket server */
  connect(): void {
    // Guard: if already open or currently connecting, skip to avoid duplicate sockets
    if (this.socket?.readyState === WebSocket.OPEN ||
        this.socket?.readyState === WebSocket.CONNECTING) return;

    // Reset reconnect budget and intentional-disconnect flag so connect always works
    this.maxReconnectAttempts = 10;
    this._intentionalDisconnect = false;
    this.setStatus('connecting');

    try {
      this.socket = new WebSocket(WS_URL);
    } catch {
      this.setStatus('disconnected');
      this.scheduleReconnect();
      return;
    }

    this.socket.onopen = () => {
      this.reconnectAttempts = 0;
      this.setStatus('connected');
      this.startHeartbeat();
      console.log('[WS] Connected');
    };

    this.socket.onmessage = (event: MessageEvent) => {
      try {
        const raw = JSON.parse(event.data);
        // Preserve all top-level fields so progress messages (task_id, progress,
        // detail, etc.) remain accessible at message.data.* level.
        const message: WsMessage = {
          type: raw.type ?? 'system',
          data: { ...raw },
          timestamp: raw.timestamp ?? new Date().toISOString(),
        };
        this.listeners.forEach((handler) => handler(message));
      } catch {
        console.warn('[WS] Failed to parse message:', event.data);
      }
    };

    this.socket.onclose = () => {
      this.stopHeartbeat();
      this.setStatus('disconnected');
      console.log('[WS] Disconnected');
      this.scheduleReconnect();
    };

    this.socket.onerror = () => {
      this.setStatus('disconnected');
    };
  }

  /** Disconnect from the WebSocket server */
  disconnect(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.stopHeartbeat();
    this._intentionalDisconnect = true; // Prevent reconnect in onclose handler
    this.socket?.close();
    this.socket = null;
    this.setStatus('disconnected');
  }

  /** Send a message through the WebSocket */
  send(data: Record<string, unknown>): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(data));
    }
  }

  /** Subscribe to incoming messages */
  onMessage(handler: WsMessageHandler): () => void {
    this.listeners.add(handler);
    return () => this.listeners.delete(handler);
  }

  /** Subscribe to status changes */
  onStatusChange(handler: (status: WsStatus) => void): () => void {
    this.statusListeners.add(handler);
    return () => this.statusListeners.delete(handler);
  }

  /** Get current connection status */
  getStatus(): WsStatus {
    return this.status;
  }

  private setStatus(status: WsStatus): void {
    this.status = status;
    this.statusListeners.forEach((handler) => handler(status));
  }

  private startHeartbeat(): void {
    this.stopHeartbeat();
    this.heartbeatTimer = setInterval(() => {
      this.send({ type: 'ping' });
    }, HEARTBEAT_INTERVAL);
  }

  private stopHeartbeat(): void {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  private scheduleReconnect(): void {
    if (this._intentionalDisconnect) return;
    if (this.reconnectAttempts >= this.maxReconnectAttempts) return;

    const delay = this.baseReconnectDelay * Math.pow(2, this.reconnectAttempts);
    this.reconnectAttempts++;

    this.reconnectTimer = setTimeout(() => {
      console.log(`[WS] Reconnecting (attempt ${this.reconnectAttempts})...`);
      this.connect();
    }, Math.min(delay, 30000));
  }
}

/** Singleton WebSocket service */
export const wsService = new WsService();
