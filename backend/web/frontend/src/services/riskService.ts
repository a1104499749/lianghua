/**
 * Risk management API service.
 *
 * Backend `/api/risk/*` returns standard format: { code: 0, data: {...}, message: "success" }
 * apiClient auto-unwraps to the `data` part.
 * This service transforms the flat config from backend into nested `RiskConfig`.
 */

import apiClient from './apiClient';
import type { RiskConfig, RiskPreset } from '../types/risk';
import { DEFAULT_RISK_CONFIG } from '../types/risk';

/** Convert the backend's flat risk config to the nested RiskConfig shape. */
function transformRiskConfig(raw: Record<string, unknown>): RiskConfig {
  const d = (raw ?? {}) as any;

  return {
    stop_loss: {
      enabled: d.stop_loss_enabled ?? DEFAULT_RISK_CONFIG.stop_loss.enabled,
      type: d.stop_loss_type ?? DEFAULT_RISK_CONFIG.stop_loss.type,
      pct: (d.stop_loss_pct ?? DEFAULT_RISK_CONFIG.stop_loss.pct) * 100,
      trailing_pct: (d.trailing_pct ?? DEFAULT_RISK_CONFIG.stop_loss.trailing_pct!) * 100,
      atr_multiplier: d.atr_multiplier ?? DEFAULT_RISK_CONFIG.stop_loss.atr_multiplier,
      time_stop_days: d.time_stop_days ?? DEFAULT_RISK_CONFIG.stop_loss.time_stop_days,
    },
    take_profit: {
      enabled: d.take_profit_enabled ?? DEFAULT_RISK_CONFIG.take_profit.enabled,
      type: d.take_profit_type ?? DEFAULT_RISK_CONFIG.take_profit.type,
      pct: (d.take_profit_pct ?? DEFAULT_RISK_CONFIG.take_profit.pct) * 100,
    },
    position: {
      type: d.position_sizer_type ?? DEFAULT_RISK_CONFIG.position.type,
      fixed_pct: (d.fixed_position_pct ?? DEFAULT_RISK_CONFIG.position.fixed_pct) * 100,
      max_single_position_pct:
        (d.max_single_position ?? DEFAULT_RISK_CONFIG.position.max_single_position_pct) * 100,
    },
    drawdown: {
      max_drawdown_pct:
        (d.max_drawdown_pct ?? DEFAULT_RISK_CONFIG.drawdown.max_drawdown_pct) * 100,
      consecutive_loss_limit:
        d.consecutive_loss_limit ?? DEFAULT_RISK_CONFIG.drawdown.consecutive_loss_limit,
      cooldown_days: d.cooldown_days ?? DEFAULT_RISK_CONFIG.drawdown.cooldown_days,
    },
  };
}

/** Convert nested RiskConfig back to the flat structure the backend expects. */
function toBackendFormat(config: Partial<RiskConfig>): Record<string, unknown> {
  const flat: Record<string, unknown> = {};
  if (config.stop_loss) {
    flat.stop_loss_enabled = config.stop_loss.enabled;
    flat.stop_loss_type = config.stop_loss.type;
    flat.stop_loss_pct = config.stop_loss.pct / 100;
    if (config.stop_loss.trailing_pct !== undefined) flat.trailing_pct = config.stop_loss.trailing_pct / 100;
    if (config.stop_loss.atr_multiplier !== undefined) flat.atr_multiplier = config.stop_loss.atr_multiplier;
    if (config.stop_loss.time_stop_days !== undefined) flat.time_stop_days = config.stop_loss.time_stop_days;
  }
  if (config.take_profit) {
    flat.take_profit_enabled = config.take_profit.enabled;
    flat.take_profit_type = config.take_profit.type;
    flat.take_profit_pct = config.take_profit.pct / 100;
  }
  if (config.position) {
    flat.position_sizer_type = config.position.type;
    flat.fixed_position_pct = config.position.fixed_pct / 100;
    flat.max_single_position = config.position.max_single_position_pct / 100;
  }
  if (config.drawdown) {
    flat.max_drawdown_pct = config.drawdown.max_drawdown_pct / 100;
    flat.consecutive_loss_limit = config.drawdown.consecutive_loss_limit;
    flat.cooldown_days = config.drawdown.cooldown_days;
  }
  return flat;
}

export const riskService = {
  /** Get current risk configuration */
  getConfig: async (): Promise<RiskConfig> => {
    const raw = await apiClient.get<Record<string, unknown>>('/api/risk/config');
    return transformRiskConfig(raw);
  },

  /** Update risk configuration */
  updateConfig: async (config: Partial<RiskConfig>): Promise<RiskConfig> => {
    const raw = await apiClient.post<Record<string, unknown>>('/api/risk/config', toBackendFormat(config));
    return transformRiskConfig(raw);
  },

  /** Reset to default risk configuration */
  resetConfig: async (): Promise<RiskConfig> => {
    await apiClient.post('/api/risk/reset');
    const raw = await apiClient.get<Record<string, unknown>>('/api/risk/config');
    return transformRiskConfig(raw);
  },

  /** Get available risk presets */
  getPresets: (): Promise<Record<RiskPreset, RiskConfig>> =>
    apiClient.get('/api/risk/presets'),

  /** Apply a risk preset */
  applyPreset: async (preset: RiskPreset): Promise<RiskConfig> => {
    const raw = await apiClient.post<Record<string, unknown>>('/api/risk/apply_preset', { preset });
    return transformRiskConfig(raw);
  },

  // ── Phase 4: dashboard endpoint ──
  getDashboard: async () =>
    (await import('./analysisService')).default.getRiskDashboard(),
};
