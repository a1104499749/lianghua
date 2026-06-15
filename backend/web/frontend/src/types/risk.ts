/**
 * Risk management types.
 */

/** Stop loss type */
export type StopLossType = 'fixed' | 'trailing' | 'atr' | 'time';

/** Take profit type */
export type TakeProfitType = 'fixed' | 'trailing' | 'partial';

/** Position sizing method */
export type PositionSizerType = 'fixed' | 'kelly' | 'volatility';

/** Risk preset name */
export type RiskPreset = 'conservative' | 'balanced' | 'aggressive' | 'atr_based';

/** Stop loss configuration */
export interface StopLossConfig {
  enabled: boolean;
  type: StopLossType;
  pct: number;
  trailing_pct?: number;
  atr_multiplier?: number;
  time_stop_days?: number;
}

/** Take profit configuration */
export interface TakeProfitConfig {
  enabled: boolean;
  type: TakeProfitType;
  pct: number;
}

/** Position management configuration */
export interface PositionConfig {
  type: PositionSizerType;
  fixed_pct: number;
  max_single_position_pct: number;
}

/** Drawdown control configuration */
export interface DrawdownConfig {
  max_drawdown_pct: number;
  consecutive_loss_limit: number;
  cooldown_days: number;
}

/** Full risk configuration */
export interface RiskConfig {
  stop_loss: StopLossConfig;
  take_profit: TakeProfitConfig;
  position: PositionConfig;
  drawdown: DrawdownConfig;
}

/** Default risk configuration */
export const DEFAULT_RISK_CONFIG: RiskConfig = {
  stop_loss: {
    enabled: true,
    type: 'fixed',
    pct: 5,
    trailing_pct: 3,
    atr_multiplier: 2.0,
    time_stop_days: 10,
  },
  take_profit: {
    enabled: true,
    type: 'fixed',
    pct: 10,
  },
  position: {
    type: 'fixed',
    fixed_pct: 10,
    max_single_position_pct: 30,
  },
  drawdown: {
    max_drawdown_pct: 15,
    consecutive_loss_limit: 3,
    cooldown_days: 5,
  },
};

/** Risk preset configurations */
export const RISK_PRESETS: Record<RiskPreset, RiskConfig> = {
  conservative: {
    stop_loss: { enabled: true, type: 'fixed', pct: 3, trailing_pct: 2, atr_multiplier: 1.5, time_stop_days: 7 },
    take_profit: { enabled: true, type: 'fixed', pct: 6 },
    position: { type: 'fixed', fixed_pct: 5, max_single_position_pct: 20 },
    drawdown: { max_drawdown_pct: 10, consecutive_loss_limit: 2, cooldown_days: 7 },
  },
  balanced: {
    stop_loss: { enabled: true, type: 'fixed', pct: 5, trailing_pct: 3, atr_multiplier: 2.0, time_stop_days: 10 },
    take_profit: { enabled: true, type: 'fixed', pct: 10 },
    position: { type: 'fixed', fixed_pct: 10, max_single_position_pct: 30 },
    drawdown: { max_drawdown_pct: 15, consecutive_loss_limit: 3, cooldown_days: 5 },
  },
  aggressive: {
    stop_loss: { enabled: true, type: 'fixed', pct: 8, trailing_pct: 5, atr_multiplier: 3.0, time_stop_days: 20 },
    take_profit: { enabled: true, type: 'trailing', pct: 20 },
    position: { type: 'fixed', fixed_pct: 20, max_single_position_pct: 50 },
    drawdown: { max_drawdown_pct: 25, consecutive_loss_limit: 5, cooldown_days: 3 },
  },
  atr_based: {
    stop_loss: { enabled: true, type: 'atr', pct: 5, trailing_pct: 3, atr_multiplier: 2.0, time_stop_days: 10 },
    take_profit: { enabled: true, type: 'trailing', pct: 15 },
    position: { type: 'volatility', fixed_pct: 10, max_single_position_pct: 30 },
    drawdown: { max_drawdown_pct: 20, consecutive_loss_limit: 4, cooldown_days: 5 },
  },
};

/** Risk dashboard 4-Gauge response (Phase 4) */
export interface RiskDashboard {
  total_exposure_pct: number;
  concentration_pct: number;
  stop_loss_triggered_pct: number;
  active_alerts: number;
  position_count: number;
  total_market_value: number;
  thresholds: {
    exposure: number;
    concentration: number;
    stop_loss: number;
  };
}
