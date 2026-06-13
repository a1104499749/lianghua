/**
 * Stats Overlay Types - 统计K线图叠加层数据类型定义
 *
 * 用于将统计分析结果叠加到主K线图表上
 * 使用 Lightweight Charts v5 API 渲染：
 * - priceLine: 支撑压力位、均线
 * - markers: 放量信号、资金流异动
 * - overlay series: 自定义指标线
 */

import type { Time } from 'lightweight-charts';
import type { TradeMarker } from '@/types/kline';

// ── 支撑压力位叠加数据 ──

/** 单个支撑/压力价位 */
export interface PriceLevelOverlay {
  /** 价位 */
  price: number;
  /** 类型：支撑或压力 */
  type: 'support' | 'resistance';
  /** 强度等级（基于成交量加权） */
  strength: 'weak' | 'medium' | 'strong';
  /** 显示标签 */
  label: string;
  /** 颜色 */
  color: string;
}

// ── 放量信号叠加数据 ──

/** 单个放量信号点 */
export interface VolumeSpikeMarker {
  /** 时间键（对应K线time_key） */
  time_key: string;
  /** LWC时间格式 */
  time: Time;
  /** 放量倍数 */
  multiplier: number;
  /** 成交量 */
  volume: number;
  /** 当日涨跌幅 */
  changePercent: number;
  /** 信号类型 */
  spikeType: 'mild' | 'moderate' | 'heavy' | 'extreme';
}

// ── 资金流异动叠加数据 ──

/** 资金流异动点 */
export interface CapitalFlowMarker {
  time_key: string;
  time: Time;
  /** 净流入金额 */
  netInflow: number;
  /** 类型 */
  flowType: 'large_inflow' | 'large_outflow';
  /** 金额（万元） */
  amount: number;
}

// ── 均线叠加数据 ──

/** 均线数据点 */
export interface MADataPoint {
  time: Time;
  value: number;
}

/** 均线配置 */
export interface MAOverlay {
  /** 周期：MA5/MA10/MA20/MA60 */
  period: number;
  /** 数据 */
  data: MADataPoint[];
  /** 颜色 */
  color: string;
  /** 线宽 */
  lineWidth: number;
  /** 是否显示 */
  visible: boolean;
}

// ── 完整叠加层数据包 ──

/**
 * 统计叠加层数据包
 * 由 StatsPanel 计算后存入 store，KLineChart 读取并渲染
 */
export interface StatsOverlayData {
  /** 当前股票代码 */
  code: string;
  /** K线粒度 */
  granularity: string;
  /** 时间范围 */
  range: string;

  // ── 支撑压力位（使用 priceLine）──
  /** 支撑位列表 */
  supportLevels: PriceLevelOverlay[];
  /** 压力位列表 */
  resistanceLevels: PriceLevelOverlay[];

  // ── 放量信号（使用 markers）──
  /** 放量信号点列表 */
  volumeSpikeMarkers: VolumeSpikeMarker[];

  // ── 资金流异动（使用 markers）──
  /** 资金流异动点列表 */
  capitalFlowMarkers: CapitalFlowMarker[];

  // ── 均线（使用 overlay Line series）──
  /** 均线列表 */
  maLines: MAOverlay[];

  // ── 控制选项 ──
  /** 是否显示支撑压力位 */
  showSupportResistance: boolean;
  /** 是否显示放量信号 */
  showVolumeSpikes: boolean;
  /** 是否显示资金流异动 */
  showCapitalFlow: boolean;
  /** 是否显示均线 */
  showMALines: boolean;
}

// ── 转换函数类型 ──

/** 将 VolumeSpikeMarker 转换为 TradeMarker（LWC markers格式） */
export function toTradeMarkers(spikeMarkers: VolumeSpikeMarker[]): TradeMarker[] {
  return spikeMarkers.map((m) => ({
    time_key: m.time_key,
    position: m.changePercent >= 0 ? 'aboveBar' : 'belowBar',
    color: m.spikeType === 'extreme' ? '#FF4444' :
           m.spikeType === 'heavy' ? '#FF8800' :
           m.spikeType === 'moderate' ? '#FFAA00' : '#FFCC00',
    shape: m.changePercent >= 0 ? 'arrowUp' : 'arrowDown',
    text: `${m.multiplier}x`,
  }));
}

/** 将 CapitalFlowMarker 转换为 TradeMarker */
export function toCapitalFlowTradeMarkers(flowMarkers: CapitalFlowMarker[]): TradeMarker[] {
  return flowMarkers.map((m) => ({
    time_key: m.time_key,
    position: m.flowType === 'large_inflow' ? 'aboveBar' : 'belowBar',
    color: m.flowType === 'large_inflow' ? '#00C853' : '#FF5252',
    shape: m.flowType === 'large_inflow' ? 'arrowUp' : 'arrowDown',
    text: `${(m.amount / 10000).toFixed(0)}万`,
  }));
}

// ── 默认值 ──

/** 空的叠加层数据 */
export const EMPTY_STATS_OVERLAY: StatsOverlayData = {
  code: '',
  granularity: '',
  range: '',
  supportLevels: [],
  resistanceLevels: [],
  volumeSpikeMarkers: [],
  capitalFlowMarkers: [],
  maLines: [],
  showSupportResistance: true,
  showVolumeSpikes: true,
  showCapitalFlow: false, // 默认关闭，避免过于拥挤
  showMALines: true,
};
