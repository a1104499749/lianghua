/**
 * K 线分级加载策略（RFC-0003）
 *
 * 策略选择：
 * - 周/月/季/年：mode=full，一次性全量拉取（数据量小，< 1000 条）
 * - 日线：mode=viewport，初始 1000 条 + 视口扩容
 * - 分钟线（K_1M ~ K_120M）：mode=viewport，初始 240 条 + 视口扩容
 *
 * 视口扩容阈值：当视口左/右边缘距离已加载边界 < expandThreshold 根时，
 * 触发"加载更早 N 根"或"加载最新 N 根"。
 *
 * v1.0：仅配置表，扩容逻辑在 useViewportExpansion 实现。
 */

import type { KLinePeriod } from '../types/KLinePeriod';

export type LoadMode = 'full' | 'viewport';

export interface LoadConfig {
  /** 加载模式 */
  mode: LoadMode;
  /** 初始 count（0 = 全部） */
  initialCount: number;
  /** 视口扩容粒度（仅 viewport 模式） */
  expandSize: number;
  /** 视口扩容触发阈值（仅 viewport 模式） */
  expandThreshold: number;
}

export const KLINE_LOAD_STRATEGY: Record<KLinePeriod, LoadConfig> = {
  // 分时图：当日数据，初始加载当日全部（约4800根3秒线 = 4小时），暂用viewport模式
  K_TIMESHARING: { mode: 'viewport', initialCount: 5000, expandSize: 0, expandThreshold: 0 },

  // 高级周期：一次性全量
  K_YEAR: { mode: 'full', initialCount: 0, expandSize: 0, expandThreshold: 0 },
  K_QUARTER: { mode: 'full', initialCount: 0, expandSize: 0, expandThreshold: 0 },
  K_MON: { mode: 'full', initialCount: 0, expandSize: 0, expandThreshold: 0 },
  K_WEEK: { mode: 'full', initialCount: 0, expandSize: 0, expandThreshold: 0 },

  // 日线：max(1000 条, 1 年自然日 ~244)，按较大者 = 1000
  K_DAY: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },

  // 分钟线：统一最近 1000 根，视口扩容
  K_120M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_60M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_30M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_15M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_10M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_5M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_3M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
  K_1M: { mode: 'viewport', initialCount: 1000, expandSize: 500, expandThreshold: 100 },
};

/**
 * 获取某周期的加载配置
 */
export function getLoadConfig(period: KLinePeriod): LoadConfig {
  return KLINE_LOAD_STRATEGY[period];
}

/**
 * 判断是否需要全量拉取（用于 /kline count 参数）
 */
export function shouldFullLoad(period: KLinePeriod): boolean {
  return KLINE_LOAD_STRATEGY[period].mode === 'full';
}
