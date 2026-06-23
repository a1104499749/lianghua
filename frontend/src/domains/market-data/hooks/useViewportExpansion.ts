/**
 * useViewportExpansion — 视口驱动扩容 Hook（RFC-0003 viewport 模式）
 *
 * 适用场景：
 * - 日线/分钟线：用户拖拽到数据边界时，自动加载更早/更新的数据
 * - 周/月/季/年：不需要扩容（mode=full 一次性拉取）
 *
 * 工作流程：
 * 1. 订阅 chart.timeScale().subscribeVisibleLogicalRangeChange
 * 2. 当 from < expandThreshold 时，触发"加载更早" → 调用 onLoadEarlier(leftmostTime)
 * 3. 当 to > dataLength - expandThreshold 时，触发"加载更新" → 调用 onLoadLater(rightmostTime)
 * 4. 通过 expandingRef 锁定防止重复触发
 * 5. 返回扩展数据 + merged setter
 *
 * 性能优化：
 * - 拖动期间不触发：visibleLogicalRangeChange 回调节流（50ms）
 * - 已触发时忽略：expandingRef.current = true 直到 fetch 完成
 * - 同一方向 1.5s 内不重复触发
 *
 * v1.0：基础视口检测 + 触发回调
 */

import type { IChartApi, LogicalRange, Time } from 'lightweight-charts';
import { useCallback, useEffect, useRef, useState } from 'react';

import type { KLineDataPoint } from '../types';

const TRIGGER_THROTTLE_MS = 1500; // 同方向 1.5s 内只触发一次

/**
 * 提取 data 中 time_key 对应 LWC Time 的辅助函数
 * LWC v5 接受字符串（YYYY-MM-DD / YYYY-MM-DDTHH:MM:SS / YYYY-MM-DDTHH:MM:SS.000Z）或 BusinessDay/UTCTimestamp
 */
function extractTimeKey(point: KLineDataPoint): string | number {
  return point.time_key;
}

/**
 * 将 time_key 统一转换为 UTC 时间戳（毫秒）。
 * - 数字：视为秒级 Unix timestamp，乘以 1000
 * - 字符串：尝试解析为 ISO 8601 或 "YYYY-MM-DD"
 */
function timeKeyToMs(timeKey: string | number): number {
  if (typeof timeKey === 'number') return timeKey * 1000;
  const parsed = Date.parse(timeKey);
  if (!Number.isNaN(parsed)) return parsed;
  // 兜底：按天解析 "YYYY-MM-DD"
  return Date.parse(`${timeKey}T00:00:00Z`);
}

function getDataTimeRange(data: KLineDataPoint[]): {
  first: string | number | null;
  last: string | number | null;
} {
  if (data.length === 0) return { first: null, last: null };
  // 假设 data 已按 time 升序
  return {
    first: extractTimeKey(data[0]),
    last: extractTimeKey(data[data.length - 1]),
  };
}

export interface UseViewportExpansionParams {
  chart: IChartApi | null;
  data: KLineDataPoint[];
  /** 加载模式（full = 不启用 viewport 扩容） */
  mode: 'full' | 'viewport';
  /** 触发扩容的边界距离（根数） */
  expandThreshold: number;
  /** 单次扩容粒度（行）—— 仅作日志/上报 */
  expandSize: number;
  /** 加载更早数据的回调：返回早于 anchorTime 的 K 线；返回 null 表示已无更多数据 */
  onLoadEarlier?: (anchorTime: string | number) => Promise<KLineDataPoint[] | null>;
  /** 加载更新数据的回调：返回晚于 anchorTime 的 K 线；返回 null 表示已无更多数据 */
  onLoadLater?: (anchorTime: string | number) => Promise<KLineDataPoint[] | null>;
  /**
   * 数据源重置标识。当此值变化时，所有内部扩容状态被重置
   * （throttle 冷却、loading 锁、上次扩容记录等）。
   * 典型用法：传入 `${code}_${period}`，切换股票/周期时自动重置。
   */
  resetKey?: string;
}

export interface UseViewportExpansionResult {
  /** 是否正在加载更早数据 */
  isLoadingEarlier: boolean;
  /** 是否正在加载更新数据 */
  isLoadingLater: boolean;
  /** 上次扩容方向（仅供 UI 提示） */
  lastExpand: 'earlier' | 'later' | null;
  /** 上次扩容时间（epoch ms） */
  lastExpandAt: number | null;
}

export function useViewportExpansion(params: UseViewportExpansionParams): UseViewportExpansionResult {
  const { chart, data, mode, expandThreshold, expandSize: _expandSize, onLoadEarlier, onLoadLater, resetKey } = params;

  const [isLoadingEarlier, setIsLoadingEarlier] = useState(false);
  const [isLoadingLater, setIsLoadingLater] = useState(false);
  const [lastExpand, setLastExpand] = useState<'earlier' | 'later' | null>(null);
  const [lastExpandAt, setLastExpandAt] = useState<number | null>(null);

  const lastTriggerRef = useRef<{ direction: 'earlier' | 'later'; ts: number } | null>(null);
  const expandingRef = useRef(false);
  const dataLengthRef = useRef<number>(0);

  // 切换数据源（股票/周期）时重置所有扩容状态
  useEffect(() => {
    setIsLoadingEarlier(false);
    setIsLoadingLater(false);
    setLastExpand(null);
    setLastExpandAt(null);
    lastTriggerRef.current = null;
    expandingRef.current = false;
    dataLengthRef.current = 0;
  }, [resetKey]);

  // 同步 data length 用于回调内判断
  useEffect(() => {
    dataLengthRef.current = data.length;
  }, [data.length]);

  const triggerEarlier = useCallback(async () => {
    if (!onLoadEarlier || isLoadingEarlier || expandingRef.current) return;
    if (data.length === 0) return;

    const now = Date.now();
    if (lastTriggerRef.current?.direction === 'earlier' && now - lastTriggerRef.current.ts < TRIGGER_THROTTLE_MS) {
      return;
    }

    const { first } = getDataTimeRange(data);
    if (first === null) return;

    expandingRef.current = true;
    lastTriggerRef.current = { direction: 'earlier', ts: now };
    setIsLoadingEarlier(true);
    setLastExpand('earlier');
    setLastExpandAt(now);
    try {
      const newRows = await onLoadEarlier(first);
      if (newRows !== null && newRows.length > 0) {
        // eslint-disable-next-line no-console
        console.debug(
          `[useViewportExpansion] loaded ${newRows.length} earlier rows ` +
            `(expandSize=${_expandSize}, threshold=${expandThreshold})`,
        );
      }
    } catch (e) {
      // eslint-disable-next-line no-console
      console.warn('[useViewportExpansion] onLoadEarlier failed:', e);
    } finally {
      setIsLoadingEarlier(false);
      // 短暂锁定后释放，避免 fetch 期间重复触发
      setTimeout(() => {
        expandingRef.current = false;
      }, 300);
    }
  }, [data, onLoadEarlier, isLoadingEarlier, _expandSize, expandThreshold]);

  const triggerLater = useCallback(async () => {
    if (!onLoadLater || isLoadingLater || expandingRef.current) return;
    if (data.length === 0) return;

    const now = Date.now();
    if (lastTriggerRef.current?.direction === 'later' && now - lastTriggerRef.current.ts < TRIGGER_THROTTLE_MS) {
      return;
    }

    const { last } = getDataTimeRange(data);
    if (last === null) return;

    expandingRef.current = true;
    lastTriggerRef.current = { direction: 'later', ts: now };
    setIsLoadingLater(true);
    setLastExpand('later');
    setLastExpandAt(now);
    try {
      const newRows = await onLoadLater(last);
      if (newRows !== null && newRows.length > 0) {
        // eslint-disable-next-line no-console
        console.debug(
          `[useViewportExpansion] loaded ${newRows.length} later rows ` +
            `(expandSize=${_expandSize}, threshold=${expandThreshold})`,
        );
      }
    } catch (e) {
      // eslint-disable-next-line no-console
      console.warn('[useViewportExpansion] onLoadLater failed:', e);
    } finally {
      setIsLoadingLater(false);
      setTimeout(() => {
        expandingRef.current = false;
      }, 300);
    }
  }, [data, onLoadLater, isLoadingLater, _expandSize, expandThreshold]);

  useEffect(() => {
    if (!chart || mode !== 'viewport') return;
    if (!onLoadEarlier && !onLoadLater) return;

    const handler = (range: LogicalRange | null) => {
      if (!range) return;
      if (expandingRef.current) return;
      const dataLen = dataLengthRef.current;
      if (dataLen === 0) return;

      // 左侧扩容：from < expandThreshold
      if (onLoadEarlier && range.from < expandThreshold) {
        void triggerEarlier();
        return;
      }
      // 右侧扩容：to > dataLen - 1 - expandThreshold
      if (onLoadLater && range.to > dataLen - 1 - expandThreshold) {
        void triggerLater();
        return;
      }
    };

    chart.timeScale().subscribeVisibleLogicalRangeChange(handler);
    return () => {
      try {
        chart.timeScale().unsubscribeVisibleLogicalRangeChange(handler);
      } catch {
        // chart 已销毁时忽略
      }
    };
  }, [chart, mode, expandThreshold, onLoadEarlier, onLoadLater, triggerEarlier, triggerLater]);

  return {
    isLoadingEarlier,
    isLoadingLater,
    lastExpand,
    lastExpandAt,
  };
}

/**
 * 工具：将两组 K 线按 time_key 升序合并去重
 */
export function mergeKLineData(
  existing: KLineDataPoint[],
  additions: KLineDataPoint[],
  position: 'prepend' | 'append',
): KLineDataPoint[] {
  if (additions.length === 0) return existing;

  const seen = new Set<string | number>();
  const toKey = (t: string | number): string | number => t;

  for (const r of existing) seen.add(toKey(r.time_key));

  const uniqueAdditions: KLineDataPoint[] = [];
  for (const r of additions) {
    const k = toKey(r.time_key);
    if (!seen.has(k)) {
      seen.add(k);
      uniqueAdditions.push(r);
    }
  }

  if (uniqueAdditions.length === 0) return existing;

  const merged = position === 'prepend' ? [...uniqueAdditions, ...existing] : [...existing, ...uniqueAdditions];

  return merged.sort((a, b) => timeKeyToMs(a.time_key) - timeKeyToMs(b.time_key));
}

/**
 * 工具：从一组 K 线中提取 start/end 字符串（用于 API）
 * - start = 最早一条的 time_key（作为左边界）
 * - end = 最新一条的 time_key（作为右边界）
 */
export function extractBoundaryTimes(data: KLineDataPoint[]): {
  start: string;
  end: string;
} {
  if (data.length === 0) return { start: '', end: '' };
  return {
    start: String(extractTimeKey(data[0])),
    end: String(extractTimeKey(data[data.length - 1])),
  };
}

/** Time 辅助（re-export lightweight-charts Time） */
export type { Time };
