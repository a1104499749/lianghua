/**
 * K 线请求队列 Web Worker
 *
 * 职责：
 * - 维护带优先级的请求队列
 * - 串行执行 fetch，避免主线程阻塞
 * - 向主线程回传 progress / complete / error
 *
 * 优先级规则（v2 — 频繁切换周期优化）：
 *   0: 当前活跃周期（用户正在看的，最高优先级）
 *   1: 当前股的日线（常用切换目标，次高优先级）
 *   2: 其他常用周期 / 其他股日线 / 其余所有周期
 */

import { getKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { calcPriority as calcPriorityRaw, sortQueue } from './klineFetchQueue.logic';
import type {
  KLineQueueCompletePayload,
  KLineQueueMessageFromWorker,
  KLineQueueMessageToWorker,
  KLineQueueProgressPayload,
  KLineQueueTask,
  KLineRawRow,
} from './klineFetchQueue.types';

const queue: KLineQueueTask[] = [];
let running = false;
let currentTaskId: string | null = null;
let activeCode = '';
let activePeriod = '';

interface WorkerCtx {
  postMessage(message: KLineQueueMessageFromWorker): void;
  addEventListener(type: 'message', listener: (event: MessageEvent<KLineQueueMessageToWorker>) => void): void;
}

const ctx = self as unknown as WorkerCtx;

function post(message: KLineQueueMessageFromWorker) {
  ctx.postMessage(message);
}

function calcPriority(code: string, klineType: string): 0 | 1 | 2 {
  return calcPriorityRaw(activeCode, activePeriod, code, klineType);
}

function sortInPlace() {
  sortQueue(queue);
}

interface KLineApiResponse {
  code: string;
  kline_type: string;
  rows: KLineRawRow[];
  totalAvailable?: number;
}

async function fetchKLine(task: KLineQueueTask): Promise<KLineQueueCompletePayload> {
  const params: Record<string, unknown> = {
    code: task.code,
    kline_type: task.klineType,
    adjust: task.adjust,
  };
  if (task.count > 0) {
    params.count = task.count;
  }
  if (task.limit !== undefined) {
    params.limit = task.limit;
  }
  if (task.start) {
    params.start = task.start;
  }
  if (task.end) {
    params.end = task.end;
  }

  const response = (await getKlineApiV1MarketDataKlineGet(
    params as Parameters<typeof getKlineApiV1MarketDataKlineGet>[0],
  )) as KLineApiResponse;

  if (!response || !Array.isArray(response.rows)) {
    throw new Error('API 返回格式错误');
  }
  return {
    id: task.id,
    code: task.code,
    klineType: task.klineType,
    adjust: task.adjust,
    count: task.count,
    start: task.start,
    end: task.end,
    limit: task.limit,
    response,
  };
}

function reportProgress(task: KLineQueueTask, status: KLineQueueProgressPayload['status'], progress: number) {
  post({
    type: 'progress',
    payload: {
      id: task.id,
      code: task.code,
      klineType: task.klineType,
      status,
      progress,
    },
  });
}

async function processQueue() {
  if (running) return;
  running = true;

  while (queue.length > 0) {
    sortInPlace();
    const task = queue.shift();
    if (!task) continue;

    currentTaskId = task.id;
    reportProgress(task, 'running', 0.1);

    try {
      const payload = await fetchKLine(task);
      reportProgress(task, 'done', 1);
      post({ type: 'complete', payload });
    } catch (e) {
      const error = e instanceof Error ? e.message : String(e);
      reportProgress(task, 'failed', 0);
      post({
        type: 'error',
        payload: { id: task.id, code: task.code, klineType: task.klineType, error },
      });
    } finally {
      currentTaskId = null;
    }

    await new Promise((resolve) => setTimeout(resolve, 0));
  }

  running = false;
}

function rebalancePriorities() {
  for (const task of queue) {
    if (task.id === currentTaskId) continue;
    task.priority = calcPriority(task.code, task.klineType);
  }
  sortInPlace();
}

ctx.addEventListener('message', (event: MessageEvent<KLineQueueMessageToWorker>) => {
  const message = event.data;

  if (message.type === 'enqueue') {
    for (const task of message.payload) {
      const idx = queue.findIndex(
        (t) => t.code === task.code && t.klineType === task.klineType && t.adjust === task.adjust,
      );
      if (idx >= 0 && queue[idx].id !== currentTaskId) {
        queue.splice(idx, 1);
      }
      const priority = calcPriority(task.code, task.klineType);
      queue.push({ ...task, priority });
    }
    void processQueue();
    return;
  }

  if (message.type === 'setActiveCode') {
    activeCode = message.payload.code;
    rebalancePriorities();
    return;
  }

  if (message.type === 'setActivePeriod') {
    activePeriod = message.payload.klineType;
    rebalancePriorities();
    return;
  }

  if (message.type === 'cancel') {
    const idx = queue.findIndex((t) => t.id === message.payload.id);
    if (idx >= 0) queue.splice(idx, 1);
    return;
  }

  if (message.type === 'clear') {
    queue.length = 0;
    return;
  }

  if (message.type === 'clearExcept') {
    const { code } = message.payload;
    for (let i = queue.length - 1; i >= 0; i--) {
      if (queue[i]!.code !== code && queue[i]!.id !== currentTaskId) {
        queue.splice(i, 1);
      }
    }
    return;
  }
});
