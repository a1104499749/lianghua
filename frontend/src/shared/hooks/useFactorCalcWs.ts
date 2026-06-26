/**
 * useFactorCalc — 因子异步计算客户端 hook
 *
 * 触发时机：
 *  1. 切换股票时（K线加载完成后） → 后台补算因子
 *  2. 持仓变化时
 *  3. 用户主动点击"重算因子"按钮
 *
 * 关键设计：
 *  - K线 API 不再直接触发因子计算（解耦）
 *  - 因子计算走 POST /api/v1/factor/calc-async，结果通过 WebSocket 推送
 *  - 已计算过的因子跳过（幂等）
 *  - P0 修复：所有 HTTP 调用走 orval 生成函数（customInstance → apiClient），禁止手写 fetch
 */

import { type WsMessage, wsService } from '@shared/services/wsService';
import { useAppStore } from '@shared/store/useAppStore';
import { useEffect, useRef } from 'react';
import {
  submitFactorCalcApiV1FactorCalcAsyncPost,
  listActiveFactorTasksApiV1FactorActiveTasksGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';

interface FactorCalcApiResponse {
  task_id: string;
  code: string;
  kline_type: string;
  status: string;
  progress: number;
  factors_done: string[];
  factors_pending: string[];
  factors_failed: Record<string, string>;
  current_factor?: string;
  message?: string;
  rows_computed?: number;
}

const WS_PROGRESS_EVENT = 'factor_calc_progress';

export function useFactorCalcWs() {
  // 订阅 WebSocket factor_calc_progress 事件 → 写入 systemProgress
  const updateSystemProgress = useAppStore((s) => s.updateSystemProgress);
  const removeSystemProgress = useAppStore((s) => s.removeSystemProgress);
  const lastEventTimeRef = useRef<Record<string, number>>({});

  useEffect(() => {
    // 复用全局 wsService，避免与 useWebSocket 重复创建连接
    const unsubscribe = wsService.onMessage((msg: WsMessage) => {
      if (msg.type !== WS_PROGRESS_EVENT) return;

      const data = (msg as unknown as Record<string, unknown>) ?? {};
      const taskId = data.task_id as string;
      if (!taskId) return;

      // 节流：同一 task 每 100ms 最多处理一次
      const now = Date.now();
      const last = lastEventTimeRef.current[taskId] ?? 0;
      if (now - last < 100) return;
      lastEventTimeRef.current[taskId] = now;

      const progressId = `factor-${data.code}-${data.kline_type}`;

      const factorsDone: string[] = (data.factors_done as string[]) ?? [];
      const factorsPending: string[] = (data.factors_pending as string[]) ?? [];
      const factorsTotal = factorsDone.length + factorsPending.length;
      const percent = (data.progress as number) * 100;

      const detail = {
        code: data.code as string,
        kline_type: data.kline_type as string,
        factors_total: factorsTotal,
        factors_done: factorsDone.length,
        factors_pending: factorsPending,
        current_factor: data.current_factor as string | undefined,
        task_id: taskId,
        rows_computed: data.rows_computed as number | undefined,
      };

      const message = (data.message as string) || `计算 ${factorsDone.length}/${factorsTotal} 因子`;

      updateSystemProgress(progressId, message, percent, detail);

      // 任务完成 → 1.5s 后从状态栏移除（保留可见性）
      if (data.status === 'done' || data.status === 'failed' || data.status === 'skipped') {
        setTimeout(() => removeSystemProgress(progressId), 1500);
      }
    });

    return unsubscribe;
  }, [updateSystemProgress, removeSystemProgress]);
}

/**
 * 主动提交一次因子计算任务（走 orval 生成函数，不再手写 fetch）
 */
export async function submitFactorCalc(
  code: string,
  kline_type: string = 'K_DAY',
  factor_names?: string[],
  force: boolean = false,
): Promise<FactorCalcApiResponse | null> {
  try {
    const data = await submitFactorCalcApiV1FactorCalcAsyncPost({
      code,
      kline_type,
      factor_names,
      force,
    });
    return data as FactorCalcApiResponse;
  } catch {
    return null;
  }
}

/**
 * 拉取一次 active 任务列表（走 orval 生成函数，不再手写 fetch）
 */
export async function fetchActiveFactorTasks(): Promise<{
  active_tasks: FactorCalcApiResponse[];
  involved_codes: Array<{
    code: string;
    kline_type: string;
    task_id: string;
    status: string;
    progress: number;
    current_factor: string;
    factors_done: string[];
    factors_pending: string[];
  }>;
} | null> {
  try {
    const data = await listActiveFactorTasksApiV1FactorActiveTasksGet();
    return data as {
      active_tasks: FactorCalcApiResponse[];
      involved_codes: Array<{
        code: string;
        kline_type: string;
        task_id: string;
        status: string;
        progress: number;
        current_factor: string;
        factors_done: string[];
        factors_pending: string[];
      }>;
    };
  } catch {
    return null;
  }
}
