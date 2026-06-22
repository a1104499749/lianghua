/**
 * RealtimeTick - WebSocket 实时行情 tick 的领域类型。
 *
 * 由 useRealtimeQuote 从 WebSocket 消息中解析，供 RealtimeTickAggregator
 * 合并到最后一根 K 线。
 */
export interface RealtimeTick {
  code: string;
  price: number;
  volume: number;
  turnover: number;
  timestamp_ms: number;
  open_price: number;
  high_price: number;
  low_price: number;
  prev_close: number;
}
