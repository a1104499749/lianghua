/**
 * useKlineFetchWs — K 线拉取进度 WebSocket 监听 hook
 *
 * 监听后端广播的 kline_fetch_progress 事件，写入 useAppStore.systemProgress。
 * 进度 ID 格式：kline-{code}-{kline_type}
 *
 * 与 useFactorCalcWs 对称设计。
 */
import { type WsMessage, wsService } from '@shared/services/wsService';
import { useAppStore } from '@shared/store/useAppStore';
import { useEffect, useRef } from 'react';

const WS_PROGRESS_EVENT = 'kline_fetch_progress';

export function useKlineFetchWs() {
  const updateSystemProgress = useAppStore((s) => s.updateSystemProgress);
  const removeSystemProgress = useAppStore((s) => s.removeSystemProgress);
  const lastEventTimeRef = useRef<Record<string, number>>({});

  useEffect(() => {
    const unsubscribe = wsService.onMessage((msg: WsMessage) => {
      if (msg.type !== WS_PROGRESS_EVENT) return;

      const data = (msg as unknown as Record<string, unknown>) ?? {};
      const taskId = data.task_id as string;
      if (!taskId) return;

      // 节流：同一 task 每 200ms 最多处理一次（K线拉取段数少，不需要像因子那么频繁）
      const now = Date.now();
      const last = lastEventTimeRef.current[taskId] ?? 0;
      if (now - last < 200) return;
      lastEventTimeRef.current[taskId] = now;

      const code = data.code as string ?? '';
      const klineType = data.kline_type as string ?? '';
      const progressId = `kline-${code}-${klineType}`;

      // v3.9（P1-5）：progress 可能 undefined，防止 NaN 传播到 UI
      const progress = typeof data.progress === 'number' ? data.progress : 0;
      const percent = progress * 100;
      const segmentsDone = data.segments_done as number ?? 0;
      const segmentsTotal = data.segments_total as number ?? 0;

      const detail = {
        code,
        kline_type: klineType,
        segments_done: segmentsDone,
        segments_total: segmentsTotal,
        task_id: taskId,
      };

      const message = (data.message as string) || `K线拉取 ${segmentsDone}/${segmentsTotal} 段`;

      updateSystemProgress(progressId, message, percent, detail);

      // 任务完成 → 3s 后移除（保留可见性，让用户看到完成状态）
      const status = data.status as string;
      if (status === 'done' || status === 'failed') {
        setTimeout(() => removeSystemProgress(progressId), 3000);
      }
    });

    return unsubscribe;
  }, [updateSystemProgress, removeSystemProgress]);
}
