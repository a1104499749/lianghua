/**
 * markerClustering — K 线 markers 聚类/分片（性能优化）
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §10.1
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §5.2
 *
 * 当 markers > 1000 时启用聚类，避免 Lightweight Charts 渲染卡顿。
 *
 * 聚类策略：
 *   1. 按时间排序
 *   2. 相邻时间窗口内的 markers 合并为一个（保留最新/最重要）
 *   3. 不同来源的 markers 不合并（保留来源信息）
 */

import type { KLineMarker } from '@shared/types/kline';

/**
 * 聚类配置
 */
interface ClusterOptions {
  /** 时间窗口大小（毫秒，默认 1 分钟） */
  windowMs?: number;
  /** 每个聚类最多保留的 marker 数（默认 1，只保留最新） */
  maxPerCluster?: number;
}

const DEFAULT_OPTIONS: Required<ClusterOptions> = {
  windowMs: 60_000,
  maxPerCluster: 1,
};

/**
 * 对 markers 进行聚类
 *
 * @param markers 原始 markers
 * @param options 聚类选项
 * @returns 聚类后的 markers（数量减少）
 */
export function clusterMarkers(markers: KLineMarker[], options: ClusterOptions = {}): KLineMarker[] {
  const opts = { ...DEFAULT_OPTIONS, ...options };
  if (markers.length <= 1) return markers;

  // 按时间排序
  const sorted = [...markers].sort((a, b) => toMs(a.time) - toMs(b.time));

  const result: KLineMarker[] = [];
  let currentCluster: KLineMarker[] = [];
  let clusterStartTime = 0;
  let lastSource: string | null = null;

  for (const marker of sorted) {
    const t = toMs(marker.time);

    // 新聚类条件：时间窗口外 或 来源不同
    if (currentCluster.length === 0 || t - clusterStartTime > opts.windowMs || marker.source !== lastSource) {
      // 刷新上一个聚类
      if (currentCluster.length > 0) {
        result.push(...selectFromCluster(currentCluster, opts.maxPerCluster));
      }
      currentCluster = [marker];
      clusterStartTime = t;
      lastSource = marker.source;
    } else {
      currentCluster.push(marker);
    }
  }

  // 刷新最后一个聚类
  if (currentCluster.length > 0) {
    result.push(...selectFromCluster(currentCluster, opts.maxPerCluster));
  }

  return result;
}

/**
 * 从聚类中选择保留的 markers
 * 策略：保留最后 N 个（最新的）
 */
function selectFromCluster(cluster: KLineMarker[], max: number): KLineMarker[] {
  if (cluster.length <= max) return cluster;
  return cluster.slice(-max);
}

/**
 * 将 time 转换为毫秒时间戳
 */
function toMs(time: string | number): number {
  if (typeof time === 'number') return time;
  const parsed = Date.parse(time);
  return Number.isNaN(parsed) ? 0 : parsed;
}

/**
 * 按 source 分组 markers
 */
export function groupMarkersBySource(markers: KLineMarker[]): Record<string, KLineMarker[]> {
  const groups: Record<string, KLineMarker[]> = {};
  for (const m of markers) {
    if (!groups[m.source]) groups[m.source] = [];
    groups[m.source].push(m);
  }
  return groups;
}

/**
 * 统计各来源的 marker 数量
 */
export function countMarkersBySource(markers: KLineMarker[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const m of markers) {
    counts[m.source] = (counts[m.source] ?? 0) + 1;
  }
  return counts;
}
