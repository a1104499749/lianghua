/**
 * Indicator Calculation Cache — 指标计算结果缓存
 *
 * 核心优化（v2 — 频繁切换周期优化）：
 *   1. 多 dataKey 分片缓存：每个 dataKey（code_period_adjust）独立保存转换结果和计算结果
 *   2. LRU 策略：保留最近 N 个 dataKey，来回切换周期不重复计算
 *   3. KLineBars 转换结果缓存：N 个指标共享一次转换
 *   4. 基于 dataKey + 参数哈希的双重缓存键，保证正确性
 *
 * 缓存结构：
 *   Map<dataKey, { convertedBars, calcCache, lastUsedAt }>
 *   - dataKey: 数据分片标识（如 "SH.600000_K_DAY_NONE"）
 *   - convertedBars: KLineBar[] 转换缓存（L1）
 *   - calcCache: 指标计算结果缓存（L2），Map<cacheKey, CalcCacheEntry>
 *   - lastUsedAt: 最后使用时间戳，用于 LRU 淘汰
 *
 * 设计约束：
 *   - 纯工具类，不依赖 React/Zustand
 *   - 不修改 IndicatorRegistry 的 calc 函数签名
 *   - Manager 层通过 cache 实例访问，支持多 Manager 共享同一缓存实例
 */

import { IndicatorRegistry } from './registry';
import type { KLineBar } from './types';
import type { KLineDataPoint } from '../../types';

/** 默认 LRU 容量：最近 5 个 dataKey */
const DEFAULT_LRU_CAPACITY = 5;

/**
 * 将 KLineDataPoint[] 转换为 KLineBar[]。
 * 提取 time_key → time，供指标计算函数使用。
 */
export function toKLineBars(bars: KLineDataPoint[]): KLineBar[] {
  const result: KLineBar[] = new Array(bars.length);
  for (let i = 0; i < bars.length; i++) {
    const b = bars[i]!;
    result[i] = {
      time: b.time_key,
      open: b.open,
      high: b.high,
      low: b.low,
      close: b.close,
      volume: b.volume,
      turnover: b.turnover,
    };
  }
  return result;
}

/**
 * 从 per-bar 指标结果中提取单个 series 的数据点。
 * 过滤掉 NaN 值，只保留有效数值点。
 */
export function extractSeries(
  result: Array<Record<string, number | string>>,
  seriesKey: string,
): Array<{ time: string | number; value: number }> {
  const points: Array<{ time: string | number; value: number }> = [];
  for (const bar of result) {
    const val = bar[seriesKey];
    if (typeof val === 'number' && !Number.isNaN(val)) {
      points.push({ time: bar.time, value: val });
    }
  }
  return points;
}

/**
 * 计算参数数组的哈希值（用于缓存键）。
 * 简单的字符串拼接即可，因为 params 通常只有 2-4 个数字。
 */
function hashParams(params: number[]): string {
  return params.join(',');
}

/**
 * 单个指标的缓存条目。
 * key 格式: `${indicatorId}:${paramsHash}`
 */
interface CalcCacheEntry {
  result: Array<Record<string, number | string>>;
}

/**
 * 单个 dataKey 的缓存分片。
 */
interface DataKeyCacheEntry {
  /** 转换后的 KLineBar[]（L1 缓存） */
  convertedBars: KLineBar[] | null;
  /** 指标计算结果缓存（L2 缓存）：Map<cacheKey, CalcCacheEntry> */
  calcCache: Map<string, CalcCacheEntry>;
  /** 最后使用时间戳，用于 LRU 淘汰 */
  lastUsedAt: number;
}

/**
 * 指标计算缓存管理器（v2 — 多 dataKey LRU 模式）。
 *
 * 支持 OverlayManager 和 IndependentIndicatorManager 共享同一实例，
 * 同一 dataKey 下的指标计算结果互相复用，切换周期时命中缓存。
 */
export class IndicatorCalcCache {
  /** LRU 容量 */
  private _capacity: number;

  /** 多 dataKey 缓存：Map<dataKey, DataKeyCacheEntry> */
  private _cache = new Map<string, DataKeyCacheEntry>();

  /** 当前活跃的 dataKey */
  private _currentDataKey = '';

  constructor(capacity: number = DEFAULT_LRU_CAPACITY) {
    this._capacity = capacity;
  }

  // ── 公共 API ───────────────────────────────────────────────

  /**
   * 设置当前 dataKey 并更新 bars 数据。
   * 若 dataKey 变化且 bars 引用不同，则在该 dataKey 分片内失效缓存。
   * 若 dataKey 已存在且 bars 引用相同，不做任何操作。
   *
   * @param dataKey - 数据分片标识（如 "SH.600000_K_DAY_NONE"）
   * @param bars - 原始 K 线数据
   * @returns true 表示数据变化（缓存已失效），false 表示引用未变
   */
  setData(dataKey: string, bars: KLineDataPoint[]): boolean {
    this._currentDataKey = dataKey;
    const now = performance.now();

    const entry = this._cache.get(dataKey);
    if (entry) {
      // 更新 LRU 时间
      entry.lastUsedAt = now;
      // bars 引用未变，直接返回
      if (entry.convertedBars !== null && entry.convertedBars.length === bars.length) {
        // 引用或长度一致，假设数据未变（上层已通过引用比较保证）
        return false;
      }
      // bars 变化：失效该 dataKey 下的所有缓存
      entry.convertedBars = null;
      entry.calcCache.clear();
      return true;
    }

    // 新 dataKey：创建条目
    this._ensureCapacity();
    this._cache.set(dataKey, {
      convertedBars: null,
      calcCache: new Map(),
      lastUsedAt: now,
    });
    return true;
  }

  /**
   * 获取转换后的 KLineBar[]（带缓存）。
   *
   * @param dataKey - 数据分片标识
   * @param bars - 原始 K 线数据（未命中时用于转换）
   */
  getConvertedBars(dataKey: string, bars: KLineDataPoint[]): KLineBar[] {
    this._currentDataKey = dataKey;
    const now = performance.now();

    let entry = this._cache.get(dataKey);
    if (!entry) {
      this._ensureCapacity();
      entry = {
        convertedBars: null,
        calcCache: new Map(),
        lastUsedAt: now,
      };
      this._cache.set(dataKey, entry);
    }

    entry.lastUsedAt = now;

    if (entry.convertedBars !== null) {
      return entry.convertedBars;
    }

    entry.convertedBars = toKLineBars(bars);
    return entry.convertedBars;
  }

  /**
   * 获取指标计算结果（带缓存）。
   * 如果 dataKey 和参数都命中缓存，直接返回缓存结果。
   *
   * @param dataKey - 数据分片标识（如 "SH.600000_K_DAY_NONE"）
   * @param indicatorId - 指标 ID，用于从注册表查找定义
   * @param params - 指标参数
   * @param bars - 原始 K 线数据（未命中时用于计算）
   * @returns 计算结果数组
   */
  getCalcResult(
    dataKey: string,
    indicatorId: string,
    params: number[],
    bars: KLineDataPoint[],
  ): Array<Record<string, number | string>> {
    this._currentDataKey = dataKey;
    const now = performance.now();

    let entry = this._cache.get(dataKey);
    if (!entry) {
      this._ensureCapacity();
      entry = {
        convertedBars: null,
        calcCache: new Map(),
        lastUsedAt: now,
      };
      this._cache.set(dataKey, entry);
    }

    entry.lastUsedAt = now;

    const cacheKey = `${indicatorId}:${hashParams(params)}`;
    const cached = entry.calcCache.get(cacheKey);
    if (cached) return cached.result;

    // 未命中：计算 + 缓存
    const definition = IndicatorRegistry.get(indicatorId);
    if (!definition) {
      return [];
    }

    const convertedBars = this.getConvertedBars(dataKey, bars);
    const result = definition.calc(convertedBars, params);
    entry.calcCache.set(cacheKey, { result });
    return result;
  }

  /**
   * 失效指定 dataKey 下指定指标的缓存（参数变化时调用）。
   * 不传 dataKey 则使用当前 dataKey。
   */
  invalidateIndicator(indicatorId: string, dataKey?: string): void {
    const key = dataKey ?? this._currentDataKey;
    const entry = this._cache.get(key);
    if (!entry) return;

    const prefix = `${indicatorId}:`;
    for (const cacheKey of entry.calcCache.keys()) {
      if (cacheKey.startsWith(prefix)) {
        entry.calcCache.delete(cacheKey);
      }
    }
  }

  /**
   * 失效指定 dataKey 的所有缓存。
   * 不传 dataKey 则失效所有 dataKey 的缓存。
   */
  invalidate(dataKey?: string): void {
    if (dataKey) {
      const entry = this._cache.get(dataKey);
      if (entry) {
        entry.convertedBars = null;
        entry.calcCache.clear();
      }
    } else {
      // 清空所有
      this._cache.clear();
    }
  }

  /**
   * 获取缓存统计信息（调试用）。
   */
  getStats(): {
    dataKeyCount: number;
    currentDataKey: string;
    perDataKey: Array<{
      dataKey: string;
      calcCacheSize: number;
      hasConvertedBars: boolean;
    }>;
  } {
    const perDataKey: Array<{
      dataKey: string;
      calcCacheSize: number;
      hasConvertedBars: boolean;
    }> = [];

    for (const [key, entry] of this._cache.entries()) {
      perDataKey.push({
        dataKey: key,
        calcCacheSize: entry.calcCache.size,
        hasConvertedBars: entry.convertedBars !== null,
      });
    }

    return {
      dataKeyCount: this._cache.size,
      currentDataKey: this._currentDataKey,
      perDataKey,
    };
  }

  // ── 内部：LRU 淘汰 ─────────────────────────────────────────

  /**
   * 确保缓存容量未满，淘汰最久未使用的 dataKey。
   */
  private _ensureCapacity(): void {
    if (this._cache.size < this._capacity) return;

    // 找到最久未使用的 dataKey
    let oldestKey = '';
    let oldestTime = Infinity;
    for (const [key, entry] of this._cache.entries()) {
      if (entry.lastUsedAt < oldestTime) {
        oldestTime = entry.lastUsedAt;
        oldestKey = key;
      }
    }

    if (oldestKey) {
      this._cache.delete(oldestKey);
    }
  }
}
