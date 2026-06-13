/**
 * useStatsOverlayStore - 统计K线图叠加层状态管理
 *
 * 职责：
 * - 存储 StatsPanel 计算的统计数据
 * - 提供控制选项（显示/隐藏各类叠加层）
 * - KLineChart 读取并渲染叠加内容
 *
 * 数据流：
 * StatsPanel (计算) → store → KLineChart (渲染)
 */

import { create } from 'zustand';
import { devtools } from 'zustand/middleware';
import type {
  StatsOverlayData,
  PriceLevelOverlay,
  VolumeSpikeMarker,
  MAOverlay,
} from '@/types/statsOverlay';
import { EMPTY_STATS_OVERLAY, toTradeMarkers } from '@/types/statsOverlay';

// Re-export toTradeMarkers for convenience
export { toTradeMarkers };
import type { SupportResistanceStats } from '@/types/stats';
import type { KLineDataPoint } from '@/types/kline';
import { toLwcTime } from '@/utils/timeFormat';
import { COLORS } from '@/config/constants';

interface StatsOverlayState {
  /** 当前叠加层数据 */
  overlayData: StatsOverlayData;

  // ── Actions ──

  /** 更新完整叠加数据 */
  setOverlayData: (data: Partial<StatsOverlayData>) => void;

  /** 清空叠加数据 */
  clearOverlay: () => void;

  // ── 显示控制 ──

  /** 切换支撑压力位显示 */
  toggleSupportResistance: () => void;
  /** 切换放量信号显示 */
  toggleVolumeSpikes: () => void;
  /** 切换资金流异动显示 */
  toggleCapitalFlow: () => void;
  /** 切换均线显示 */
  toggleMALines: () => void;
}

export const useStatsOverlayStore = create<StatsOverlayState>()(
  devtools(
    (set, get) => ({
      overlayData: { ...EMPTY_STATS_OVERLAY },

      setOverlayData: (data) =>
        set(
          (state) => ({
            overlayData: { ...state.overlayData, ...data },
          }),
          false,
          'setOverlayData',
        ),

      clearOverlay: () =>
        set({ overlayData: { ...EMPTY_STATS_OVERLAY } }, false, 'clearOverlay'),

      // ── Toggle actions ──
      toggleSupportResistance: () =>
        set(
          (state) => ({
            overlayData: {
              ...state.overlayData,
              showSupportResistance: !state.overlayData.showSupportResistance,
            },
          }),
          false,
          'toggleSupportResistance',
        ),

      toggleVolumeSpikes: () =>
        set(
          (state) => ({
            overlayData: {
              ...state.overlayData,
              showVolumeSpikes: !state.overlayData.showVolumeSpikes,
            },
          }),
          false,
          'toggleVolumeSpikes',
        ),

      toggleCapitalFlow: () =>
        set(
          (state) => ({
            overlayData: {
              ...state.overlayData,
              showCapitalFlow: !state.overlayData.showCapitalFlow,
            },
          }),
          false,
          'toggleCapitalFlow',
        ),

      toggleMALines: () =>
        set(
          (state) => ({
            overlayData: {
              ...state.overlayData,
              showMALines: !state.overlayData.showMALines,
            },
          }),
          false,
          'toggleMALines',
        ),
    }),
    { name: 'StatsOverlayStore' },
  ),
);

// ── 计算辅助函数 ──

/**
 * 从支撑压力位统计数据计算 priceLine 叠加数据
 */
export function computePriceLevels(
  srData: SupportResistanceStats | undefined,
): { support: PriceLevelOverlay[]; resistance: PriceLevelOverlay[] } {
  if (!srData) return { support: [], resistance: [] };

  // 支撑位：取前3个最强支撑位
  const support: PriceLevelOverlay[] = (srData.support_levels || [])
    .slice(0, 3)
    .sort((a, b) => b.volume - a.volume) // 按成交量排序，越强越靠前
    .map((level, idx) => ({
      price: level.price,
      type: 'support' as const,
      strength: idx === 0 ? 'strong' : idx === 1 ? 'medium' : 'weak',
      label: `支撑${idx + 1}`,
      color: COLORS.colorDown, // 绿色表示支撑
    }));

  // 压力位：取前3个最强压力位
  const resistance: PriceLevelOverlay[] = (srData.resistance_levels || [])
    .slice(0, 3)
    .sort((a, b) => b.volume - a.volume)
    .map((level, idx) => ({
      price: level.price,
      type: 'resistance' as const,
      strength: idx === 0 ? 'strong' : idx === 1 ? 'medium' : 'weak',
      label: `压力${idx + 1}`,
      color: COLORS.colorUp, // 红色表示压力
    }));

  return { support, resistance };
}

/**
 * 从K线数据计算放量信号 markers
 *
 * 检测条件：
 * - mild: 成交量 > 1.5倍均量
 * - moderate: 成交量 > 2倍均量
 * - heavy: 成交量 > 3倍均量
 * - extreme: 成交量 > 5倍均量
 */
export function computeVolumeSpikeMarkers(
  klines: KLineDataPoint[],
  minMultiplier: number = 1.5,
): VolumeSpikeMarker[] {
  if (!klines || klines.length < 20) return [];

  // 计算平均成交量（排除最近5根，避免偏差）
  const volumes = klines.slice(0, -5).map((k) => k.volume);
  const avgVolume = volumes.reduce((sum, v) => sum + v, 0) / volumes.length;

  if (avgVolume <= 0) return [];

  const markers: VolumeSpikeMarker[] = [];

  for (let i = 10; i < klines.length; i++) {
    const kline = klines[i];
    const ratio = kline.volume / avgVolume;

    if (ratio >= minMultiplier) {
      // 计算涨跌幅
      const prevClose = i > 0 ? klines[i - 1].close : kline.open;
      const changePercent = prevClose > 0
        ? ((kline.close - prevClose) / prevClose) * 100
        : 0;

      // 判断放量等级
      let spikeType: VolumeSpikeMarker['spikeType'];
      if (ratio >= 5) spikeType = 'extreme';
      else if (ratio >= 3) spikeType = 'heavy';
      else if (ratio >= 2) spikeType = 'moderate';
      else spikeType = 'mild';

      markers.push({
        time_key: kline.time_key,
        time: toLwcTime(kline.time_key) as import('lightweight-charts').Time,
        multiplier: Math.round(ratio * 10) / 10,
        volume: kline.volume,
        changePercent: Math.round(changePercent * 100) / 100,
        spikeType,
      });
    }
  }

  return markers;
}

/**
 * 计算均线数据
 *
 * 支持 MA5/MA10/MA20/MA60
 */
export function computeMALines(
  klines: KLineDataPoint[],
  periods: number[] = [5, 10, 20, 60],
): MAOverlay[] {
  if (!klines || klines.length < Math.max(...periods)) return [];

  const MA_COLORS: Record<number, string> = {
    5: '#FF6B6B',
    10: '#4ECDC4',
    20: '#45B7D1',
    60: '#96CEB4',
  };

  return periods.map((period) => {
    const data: MAOverlay['data'] = [];

    for (let i = period - 1; i < klines.length; i++) {
      let sum = 0;
      for (let j = i - period + 1; j <= i; j++) {
        sum += klines[j].close;
      }
      data.push({
        time: toLwcTime(klines[i].time_key) as import('lightweight-charts').Time,
        value: sum / period,
      });
    }

    return {
      period,
      data,
      color: MA_COLORS[period] || '#FFFFFF',
      lineWidth: period === 20 || period === 60 ? 2 : 1,
      visible: true,
    };
  });
}
