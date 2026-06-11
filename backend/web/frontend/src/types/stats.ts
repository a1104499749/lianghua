/**
 * Statistics analysis types.
 */

import type { GranularityType, TimeRangePreset } from './common';

/** Statistics request parameters */
export interface StatsParams {
  granularity?: GranularityType;
  range?: TimeRangePreset;
  start_date?: string;
  end_date?: string;
}

/** Volume statistics */
export interface VolumeStats {
  avg_volume: number;
  max_volume: number;
  min_volume: number;
  volume_ratio: number;
  total_volume: number;
}

/** Price statistics */
export interface PriceStats {
  current_price: number;
  high_price: number;
  low_price: number;
  avg_price: number;
  price_range: number;
  price_range_pct: number;
}

/** Capital flow data */
export interface CapitalFlowStats {
  main_net_inflow: number;
  retail_net_inflow: number;
  total_inflow: number;
  total_outflow: number;
  inflow_ratio: number;
}

/** Anomaly event stats */
export interface AnomalyStats {
  total_anomalies: number;
  divergence_count: number;
  extreme_volume_count: number;
  price_spike_count: number;
}

/** Combined statistics response */
export interface StatsResponse {
  code: string;
  name: string;
  volume: VolumeStats;
  price: PriceStats;
  capital_flow: CapitalFlowStats;
  anomalies: AnomalyStats;
  bull_signals: string[];
  bear_signals: string[];
}

/** Chart distribution data point */
export interface DistributionPoint {
  label: string;
  value: number;
  count?: number;
}

/** Annotation (user notes on chart) */
export interface Annotation {
  id: string;
  code: string;
  time: string;
  content: string;
  type: 'note' | 'signal' | 'warning';
  created_at: string;
}

/** Create annotation request */
export interface CreateAnnotationRequest {
  code: string;
  time: string;
  content: string;
  type: 'note' | 'signal' | 'warning';
}
