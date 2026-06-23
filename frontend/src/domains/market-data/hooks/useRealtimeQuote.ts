/**
 * useRealtimeQuote - WebSocket 实时报价 hook(v2.1 方式 C)
 *
 * 复用全局 wsService，监听 realtime_quote 消息，按 code 过滤。
 */

import { type WsMessage, wsService } from '@shared/services/wsService';
import { useEffect, useState } from 'react';
import type { RealtimeTick } from '../types';

export type { RealtimeTick };

export function useRealtimeQuote(codes: string[]) {
  const [quotes, setQuotes] = useState<Record<string, RealtimeTick>>({});

  useEffect(() => {
    if (codes.length === 0) return;
    wsService.connect();
    const unsubscribe = wsService.onMessage((msg: WsMessage) => {
      if (msg.type !== 'realtime_quote') return;
      const data = msg.data as RealtimeTick | undefined;
      if (!data || !codes.includes(data.code)) return;
      setQuotes((prev) => ({ ...prev, [data.code]: data }));
    });
    return () => {
      unsubscribe();
    };
  }, [codes.join(',')]);

  return quotes;
}
