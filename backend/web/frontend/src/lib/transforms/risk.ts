/**
 * Risk data transforms
 *
 * 风险配置相关数据转换工具。
 * 后端 risk 端点返回的 `data` 是扁平字段（如 stop_loss_pct、max_drawdown_pct），
 * 前端 RiskConfig 是嵌套结构（stop_loss.pct、drawdown.max_drawdown_pct），
 * 百分比字段后端以小数（0.05）存储，前端展示为百分数（5）。
 */
import type { RiskConfig } from '@/types/risk';
import { DEFAULT_RISK_CONFIG } from '@/types/risk';

/** 后端扁平响应形状（仅在 transform 时使用） */
interface FlatRiskConfig {
  stop_loss_enabled?: boolean;
  stop_loss_type?: RiskConfig['stop_loss']['type'];
  stop_loss_pct?: number;
  trailing_pct?: number;
  atr_multiplier?: number;
  time_stop_days?: number;
  take_profit_enabled?: boolean;
  take_profit_type?: RiskConfig['take_profit']['type'];
  take_profit_pct?: number;
  position_sizer_type?: RiskConfig['position']['type'];
  fixed_position_pct?: number;
  max_single_position?: number;
  max_drawdown_pct?: number;
  consecutive_loss_limit?: number;
  cooldown_days?: number;
  [k: string]: unknown;
}

/** 把后端扁平响应（百分比为小数）转换为前端嵌套 RiskConfig（百分比为百分数） */
export function transformRiskConfig(raw: unknown): RiskConfig {
  const d = (raw ?? {}) as FlatRiskConfig;
  return {
    stop_loss: {
      enabled: d.stop_loss_enabled ?? DEFAULT_RISK_CONFIG.stop_loss.enabled,
      type: d.stop_loss_type ?? DEFAULT_RISK_CONFIG.stop_loss.type,
      pct: (d.stop_loss_pct ?? DEFAULT_RISK_CONFIG.stop_loss.pct / 100) * 100,
      trailing_pct: (d.trailing_pct ?? DEFAULT_RISK_CONFIG.stop_loss.trailing_pct! / 100) * 100,
      atr_multiplier: d.atr_multiplier ?? DEFAULT_RISK_CONFIG.stop_loss.atr_multiplier,
      time_stop_days: d.time_stop_days ?? DEFAULT_RISK_CONFIG.stop_loss.time_stop_days,
    },
    take_profit: {
      enabled: d.take_profit_enabled ?? DEFAULT_RISK_CONFIG.take_profit.enabled,
      type: d.take_profit_type ?? DEFAULT_RISK_CONFIG.take_profit.type,
      pct: (d.take_profit_pct ?? DEFAULT_RISK_CONFIG.take_profit.pct / 100) * 100,
    },
    position: {
      type: d.position_sizer_type ?? DEFAULT_RISK_CONFIG.position.type,
      fixed_pct: (d.fixed_position_pct ?? DEFAULT_RISK_CONFIG.position.fixed_pct / 100) * 100,
      max_single_position_pct:
        (d.max_single_position ?? DEFAULT_RISK_CONFIG.position.max_single_position_pct / 100) * 100,
    },
    drawdown: {
      max_drawdown_pct:
        (d.max_drawdown_pct ?? DEFAULT_RISK_CONFIG.drawdown.max_drawdown_pct / 100) * 100,
      consecutive_loss_limit:
        d.consecutive_loss_limit ?? DEFAULT_RISK_CONFIG.drawdown.consecutive_loss_limit,
      cooldown_days: d.cooldown_days ?? DEFAULT_RISK_CONFIG.drawdown.cooldown_days,
    },
  };
}

/** 把前端嵌套 RiskConfig 转回后端扁平的字段（百分比变为小数） */
export function toBackendFormat(config: Partial<RiskConfig>): Record<string, unknown> {
  const flat: Record<string, unknown> = {};
  if (config.stop_loss) {
    flat.stop_loss_enabled = config.stop_loss.enabled;
    flat.stop_loss_type = config.stop_loss.type;
    flat.stop_loss_pct = config.stop_loss.pct / 100;
    if (config.stop_loss.trailing_pct !== undefined) {
      flat.trailing_pct = config.stop_loss.trailing_pct / 100;
    }
    if (config.stop_loss.atr_multiplier !== undefined) {
      flat.atr_multiplier = config.stop_loss.atr_multiplier;
    }
    if (config.stop_loss.time_stop_days !== undefined) {
      flat.time_stop_days = config.stop_loss.time_stop_days;
    }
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
