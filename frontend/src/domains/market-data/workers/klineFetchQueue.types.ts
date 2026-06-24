/**
 * K 线请求队列类型（主线程 ↔ Web Worker 共享）
 *
 * 设计目标：
 * - 把网络请求与数据解析放在 Worker，避免阻塞主线程渲染
 * - 支持优先级插队：当前股的日线 > 其他股的日线 > 非日线按 FIFO
 * - 串行处理，天然贴合 Futu 30s/60 次的历史 K 线频率限制
 */

export type KLineQueueTaskPriority = 0 | 1 | 2;

export interface KLineQueueTask {
  /** 任务唯一标识 */
  id: string;
  /** 股票代码 */
  code: string;
  /** K 线周期 */
  klineType: string;
  /** 复权类型 */
  adjust: string;
  /** 请求条数（已离散化，与 useKLineQuery 保持一致；0=全量） */
  count: number;
  /** 开始日期（可选，YYYY-MM-DD） */
  start?: string;
  /** 结束日期（可选，YYYY-MM-DD） */
  end?: string;
  /** 截断上限（与 useKLineQuery 保持一致） */
  limit?: number;
  /** 优先级：0 当前活跃周期，1 当前股日线，2 其他 */
  priority: KLineQueueTaskPriority;
  /** 入队时间戳，同优先级内 FIFO */
  enqueuedAt: number;
}

export type KLineQueueMessageToWorker =
  | { type: 'enqueue'; payload: KLineQueueTask[] }
  | { type: 'setActiveCode'; payload: { code: string } }
  | { type: 'setActivePeriod'; payload: { klineType: string } }
  | { type: 'cancel'; payload: { id: string } }
  | { type: 'clear' }
  | { type: 'clearExcept'; payload: { code: string } };

export type KLineQueueTaskStatus = 'pending' | 'running' | 'done' | 'failed';

export interface KLineQueueProgressPayload {
  id: string;
  code: string;
  klineType: string;
  status: KLineQueueTaskStatus;
  progress: number;
}

export interface KLineRawRow {
  time_key: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  turnover?: number;
  [key: string]: unknown;
}

export interface KLineQueueCompletePayload {
  id: string;
  code: string;
  klineType: string;
  adjust: string;
  count: number;
  start?: string;
  end?: string;
  limit?: number;
  response: {
    code: string;
    kline_type: string;
    rows: KLineRawRow[];
    totalAvailable?: number;
  };
}

export interface KLineQueueErrorPayload {
  id: string;
  code: string;
  klineType: string;
  error: string;
}

export type KLineQueueMessageFromWorker =
  | { type: 'progress'; payload: KLineQueueProgressPayload }
  | { type: 'complete'; payload: KLineQueueCompletePayload }
  | { type: 'error'; payload: KLineQueueErrorPayload };
