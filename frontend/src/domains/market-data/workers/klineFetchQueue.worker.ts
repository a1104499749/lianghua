/**
 * K 线请求队列 Web Worker
 *
 * 职责：
 * - 维护带优先级的请求队列
 * - 串行执行 fetch，避免主线程阻塞
 * - 向主线程回传 progress / complete / error
 *
 * 优先级规则（与 docs/design/kline-loading-strategy-v3.md 一致）：
 * - 0: 当前选中股票的日线请求（允许插队到队首）
 * - 1: 其他股票的日线请求
 * - 2: 非日线请求（周线/月线/分钟线等），严格 FIFO
 */

import { getKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';

import type {
  KLineQueueCompletePayload,
  KLineQueueMessageFromWorker,
  KLineQueueMessageToWorker,
  KLineQueueProgressPayload,
  KLineQueueTask,
} from './klineFetchQueue.types';
import { calcPriority as calcPriorityRaw, sortQueue } from './klineFetchQueue.logic';

const queue: KLineQueueTask[] = [];
let running = false;
let currentTaskId: string | null = null;
let activeCode = '';

interface WorkerCtx {
  postMessage(message: KLineQueueMessageFromWorker): void;
  addEventListener(
    type: 'message',
    listener: (event: MessageEvent<KLineQueueMessageToWorker>) => void,
  ): void;
}

const ctx = self as unknown as WorkerCtx;

function post(message: KLineQueueMessageFromWorker) {
  ctx.postMessage(message);
}

function calcPriority(code: string, klineType: string): 0 | 1 | 2 {
  return calcPriorityRaw(activeCode, code, klineType);
}

function sortInPlace() {
  sortQueue(queue);
}

interface KLineApiResponse {
  code: string;
  kline_type: string;
  rows: Array<Record<string, unknown>>;
}

async function fetchKLine(task: KLineQueueTask): Promise<KLineQueueCompletePayload> {
  const params = {
    code: task.code,
    kline_type: task.klineType,
    adjust: task.adjust,
    count: task.count > 0 ? task.count : undefined,
  };

  const response = (await getKlineApiV1MarketDataKlineGet(params)) as KLineApiResponse;
  if (!response || !response.rows) {
    throw new Error('API 返回错误');
  }
  return {
    id: task.id,
    code: task.code,
    klineType: task.klineType,
    response,
  };
}

function reportProgress(
  task: KLineQueueTask,
  status: KLineQueueProgressPayload['status'],
  progress: number,
) {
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

    // 让出时间片，避免 Worker 独占 CPU
    await new Promise((resolve) => setTimeout(resolve, 0));
  }

  running = false;
}

ctx.addEventListener('message', (event: MessageEvent<KLineQueueMessageToWorker>) => {
  const message = event.data;

  if (message.type === 'enqueue') {
    for (const task of message.payload) {
      // 去重：同 code + klineType + adjust 的 pending/running 任务只保留最新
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
    for (const task of queue) {
      if (task.id === currentTaskId) continue;
      task.priority = calcPriority(task.code, task.klineType);
    }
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
});
