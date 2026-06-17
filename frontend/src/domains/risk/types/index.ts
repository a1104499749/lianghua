/**
 * 风险 领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/risks.py
 */

/** 止损配置 */
export interface StopLossConfig {
  /** 止损百分比（0-1） */
  pct: number;
}

/** 止盈配置 */
export interface TakeProfitConfig {
  /** 止盈百分比（0-1） */
  pct: number;
}

/** 回撤配置 */
export interface DrawdownConfig {
  /** 最大回撤百分比（0-1） */
  max_drawdown_pct: number;
}

/** 集中度配置 */
export interface ConcentrationConfig {
  /** 单一持仓最大占比（0-1） */
  max_single_position: number;
  /** 单一行业最大暴露（0-1） */
  max_sector_exposure: number;
}

/** 风控配置（GET /risk/profile） */
export interface RiskProfile {
  stop_loss: StopLossConfig;
  take_profit: TakeProfitConfig;
  drawdown: DrawdownConfig;
  concentration: ConcentrationConfig;
  [key: string]: unknown;
}

/** 更新风控配置请求（POST /risk/profile） */
export interface UpdateRiskProfileRequest {
  stop_loss_pct?: number;
  take_profit_pct?: number;
  max_drawdown_pct?: number;
  max_single_position?: number;
  max_sector_exposure?: number;
}

/** 开仓风控检查请求（POST /risk/check/entry） */
export interface CheckEntryRequest {
  /** 股票代码 */
  code: string;
  /** 股票名 */
  name?: string;
  /** 价格 */
  price: number;
  /** 股数 */
  shares: number;
}

/** 出场风控检查请求（POST /risk/check/exit） */
export interface CheckExitRequest {
  /** 股票代码 */
  code: string;
  /** 当前价 */
  current_price: number;
}

/** 集中度检查请求（POST /risk/check/concentration） */
export interface CheckConcentrationRequest {
  /** 持仓 {code: market_value, ...} */
  positions: Record<string, number>;
  /** 行业映射 {code: sector, ...} */
  sector_map: Record<string, string>;
}

/** 回撤检查请求（POST /risk/check/drawdown） */
export interface CheckDrawdownRequest {
  /** 权益曲线 [v1, v2, ...] */
  equity_curve: number[];
}

/** 风险指标评估请求（POST /risk/metrics） */
export interface EvaluateRiskMetricsRequest {
  /** 权益曲线 [v1, v2, ...] */
  equity_curve: number[];
}

/** 风控检查结果（通用） */
export interface RiskCheckResult {
  /** 是否通过 */
  passed: boolean;
  /** 检查项 */
  checks?: Array<{
    name: string;
    passed: boolean;
    current: number;
    threshold: number;
    message?: string;
  }>;
  /** 拒绝原因 */
  reason?: string;
  [key: string]: unknown;
}

/** 风险指标评估结果（POST /risk/metrics） */
export interface RiskMetricsResult {
  /** 夏普比率 */
  sharpe?: number;
  /** 最大回撤 */
  max_drawdown?: number;
  /** 年化波动率 */
  volatility?: number;
  /** VaR（95%） */
  var_95?: number;
  /** CVaR（95%） */
  cvar_95?: number;
  /** Calmar 比率 */
  calmar?: number;
  [key: string]: unknown;
}
