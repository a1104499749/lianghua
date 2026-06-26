/**
 * WebSocket service — low-level connection management.
 * Higher-level hook (useWebSocket) builds on top of this.
 *
 * 关键能力：
 * - 自动重连（指数退避，上限 10 次）
 * - 心跳（30s ping/pong，掉线自动重连）
 * - 多订阅者（handlers Set）
 * - 状态广播（status listeners）
 *
 * V3 §6.2: 多个 WebSocket 事件类型（price_update / alert_triggered / backtest_progress / ...）
 *          通过本服务的消息分发 + 业务 hook 订阅
 */

import { useAppStore } from '@shared/store/useAppStore';

export type WsStatus = 'connected' | 'disconnected' | 'connecting';

export type WsMessageType =
  | 'price_update'
  | 'alert_triggered'
  | 'alert'
  | 'backtest_progress'
  | 'backtest_result'
  | 'anomaly_detected'
  | 'anomaly'
  | 'progress'
  | 'factor_calc_progress'
  | 'realtime_quote'
  | 'realtime_orderbook'
  | 'signal_alert'
  | 'system'
  | 'pong';

export interface WsMessage {
  type: string;
  data: unknown;
  timestamp: string;
}

export type WsMessageHandler = (message: WsMessage) => void;

const HEARTBEAT_INTERVAL = 30_000;
const MAX_RECONNECT_ATTEMPTS = 10;
const BASE_RECONNECT_DELAY = 1_000;
const MAX_RECONNECT_DELAY = 30_000;

function getDefaultWsUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/ws`;
}

class WsService {
  private socket: WebSocket | null = null;
  private status: WsStatus = 'disconnected';
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private reconnectAttempts = 0;
  private listeners: Set<WsMessageHandler> = new Set();
  private statusListeners: Set<(status: WsStatus) => void> = new Set();
  private _intentionalDisconnect = false;
  private url: string;

  constructor(url: string = getDefaultWsUrl()) {
    this.url = url;
  }

  /** Connect to the WebSocket server */
  connect(): void {
    // Guard: if already open/connecting, skip
    if (this.socket?.readyState === WebSocket.OPEN || this.socket?.readyState === WebSocket.CONNECTING) return;

    this._intentionalDisconnect = false;
    this.setStatus('connecting');

    try {
      this.socket = new WebSocket(this.url);
    } catch (err) {
      console.error('[WS] Failed to construct WebSocket:', err);
      this.scheduleReconnect();
      return;
    }

    this.socket.addEventListener('open', () => this.handleOpen());
    this.socket.addEventListener('message', (ev) => this.handleMessage(ev));
    this.socket.addEventListener('close', () => this.handleClose());
    this.socket.addEventListener('error', (ev) => this.handleError(ev));
  }

  /** Send a JSON message */
  send(data: Record<string, unknown>): void {
    if (this.socket?.readyState !== WebSocket.OPEN) {
      console.warn('[WS] send() called while not OPEN; dropping message:', data);
      return;
    }
    this.socket.send(JSON.stringify(data));
  }

  /** Manually disconnect (no auto-reconnect) */
  disconnect(): void {
    this._intentionalDisconnect = true;
    this.clearTimers();
    if (this.socket) {
      this.socket.close();
      this.socket = null;
    }
    this.setStatus('disconnected');
  }

  /** Subscribe to all messages */
  onMessage(handler: WsMessageHandler): () => void {
    this.listeners.add(handler);
    return () => this.listeners.delete(handler);
  }

  /** Subscribe to status changes */
  onStatusChange(handler: (status: WsStatus) => void): () => void {
    this.statusListeners.add(handler);
    return () => this.statusListeners.delete(handler);
  }

  /** Get current status (sync) */
  getStatus(): WsStatus {
    return this.status;
  }

  // ----- Internal handlers -----

  private handleOpen(): void {
    this.reconnectAttempts = 0;
    this.setStatus('connected');
    this.startHeartbeat();
  }

  private handleMessage(ev: MessageEvent): void {
    try {
      const msg: WsMessage = JSON.parse(ev.data);
      // 业务分发
      for (const handler of this.listeners) {
        try {
          handler(msg);
        } catch (err) {
          console.error('[WS] handler threw:', err);
        }
      }
      // 兼容服务端的 pong 消息
      if (msg.type === 'pong') {
        // heartbeat ack - just keep timer alive
      }
    } catch (err) {
      console.warn('[WS] Failed to parse message:', ev.data, err);
    }
  }

  private handleClose(): void {
    this.clearTimers();
    this.socket = null;
    if (this._intentionalDisconnect) {
      this.setStatus('disconnected');
      return;
    }
    this.scheduleReconnect();
  }

  private handleError(ev: Event): void {
    // Most error events are followed by close; suppress noisy log
    if (import.meta.env.DEV) {
      console.warn('[WS] error event (likely transient):', ev);
    }
  }

  // ----- Reconnect (exponential backoff) -----

  private scheduleReconnect(): void {
    if (this.reconnectAttempts >= MAX_RECONNECT_ATTEMPTS) {
      console.error('[WS] max reconnect attempts reached; giving up');
      this.setStatus('disconnected');
      return;
    }
    const delay = Math.min(BASE_RECONNECT_DELAY * 2 ** this.reconnectAttempts, MAX_RECONNECT_DELAY);
    this.reconnectAttempts += 1;
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }

  // ----- Heartbeat -----

  private startHeartbeat(): void {
    this.clearHeartbeat();
    this.heartbeatTimer = setInterval(() => {
      if (this.socket?.readyState === WebSocket.OPEN) {
        this.send({ type: 'ping' });
      }
    }, HEARTBEAT_INTERVAL);
  }

  private clearHeartbeat(): void {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  private clearTimers(): void {
    this.clearHeartbeat();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  // ----- Status broadcast -----

  private setStatus(s: WsStatus): void {
    if (this.status === s) return;
    this.status = s;
    // 同步到全局 AppStore，供 StatusBar / Header 统一显示
    try {
      useAppStore.getState().setWsStatus(s);
    } catch (err) {
      // store 尚未初始化时忽略，但记录警告便于排查
      console.warn('[WS] AppStore setWsStatus 同步失败:', err);
    }
    for (const handler of this.statusListeners) {
      try {
        handler(s);
      } catch (err) {
        console.error('[WS] status handler threw:', err);
      }
    }
  }
}

/** Singleton — shared across the app */
export const wsService = new WsService();

export default wsService;
