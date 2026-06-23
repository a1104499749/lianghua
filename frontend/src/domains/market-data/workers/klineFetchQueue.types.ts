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
  /** 请求条数（0=全量） */
  count: number;
  /** 开始日期（可选，YYYY-MM-DD） */
  start?: string;
  /** 结束日期（可选，YYYY-MM-DD） */
  end?: string;
  /** 优先级：0 当前股日线，1 其他日线，2 非日线 */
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

export interface KLineQueueCompletePayload {
  id: string;
  code: string;
  klineType: string;
  adjust: string;
  count: number;
  start?: string;
  end?: string;
  response: {
    code: string;
    kline_type: string;
    rows: Array<Record<string, unknown>>;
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

/**
 * 构建 React Query 的 K 线缓存 key。
 *
 * 必须与 orval 生成的 getGetKlineApiV1MarketDataKlineGetQueryKey 格式完全一致：
 *   ['/api/v1/market-data/kline', params]
 *
 * 其中 params 是包含 code/kline_type/adjust/count/start/end 等字段的对象。
 * key 不匹配会导致 Worker 预取的数据永远无法被 useKLineQuery 命中。
 */
export function buildKLineQueryKey(params: {
  code: string;
  kline_type?: string;
  adjust?: string;
  count?: number;
  start?: string;
  end?: string;
}): unknown[] {
  return ['/api/v1/market-data/kline', params];
}
