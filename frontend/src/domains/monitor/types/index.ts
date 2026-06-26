/**
 * 监控（告警）领域类型定义
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 对应后端 backend/presentation/api/v1/alerts.py
 *
 * 前端领域名 monitor ↔ 后端领域名 alert
 */

/** 告警规则列表查询参数（GET /alert/rules） */
export interface ListAlertRulesParams {
  /** 股票代码过滤（空字符串 = 全部） */
  code?: string;
}

/** 告警日志列表查询参数（GET /alert/logs） */
export interface ListAlertLogsParams {
  /** 股票代码过滤 */
  code?: string;
  /** 返回条数，默认 100 */
  limit?: number;
}

/** 告警规则类型 */
export type AlertRuleType =
  | 'price_above'
  | 'price_below'
  | 'pct_change'
  | 'volume_spike'
  | 'rsi_overbought'
  | 'rsi_oversold'
  | 'macd_cross';

/** 告警规则（POST /alert/rules 创建 / GET /alert/rules 查询） */
export interface AlertRule {
  /** 规则 ID（后端生成） */
  rule_id?: string;
  /** 股票代码 */
  code: string;
  /** 规则类型 */
  rule_type: AlertRuleType;
  /** 规则名 */
  rule_name: string;
  /** 阈值（具体含义由 rule_type 决定） */
  threshold: number;
  /** 是否启用 */
  enabled: boolean;
  /** 创建时间 ISO */
  created_at?: string;
  /** 触发后通知渠道 */
  notify_channels?: string[];
  /** 备注 */
  description?: string;
}

/** 创建告警规则请求（POST /alert/rules） */
export type CreateAlertRuleRequest = AlertRule;

/** 告警规则列表响应（GET /alert/rules） */
export interface AlertRuleListResponse {
  rules: AlertRule[];
  count: number;
}

/** 告警日志（GET /alert/logs 元素） */
export interface AlertLog {
  /** 日志 ID */
  log_id?: string;
  /** 规则 ID */
  rule_id: string;
  /** 规则名 */
  rule_name: string;
  /** 股票代码 */
  code: string;
  /** 触发时间 ISO */
  trigger_time: string;
  /** 触发时的价格 */
  trigger_price?: number;
  /** 触发时的指标值 */
  trigger_value?: number;
  /** 触发数据快照 */
  trigger_data?: Record<string, unknown>;
  /** 是否已读 */
  read?: boolean;
}

/** 告警日志列表响应（GET /alert/logs） */
export interface AlertLogListResponse {
  logs: AlertLog[];
  count: number;
}

/** 告警统计（GET /alert/stats） */
export interface AlertStats {
  /** 规则总数 */
  total_rules: number;
  /** 启用规则数 */
  enabled_rules: number;
  /** 今日触发数 */
  today_triggers: number;
  /** 累计触发数 */
  total_triggers: number;
  /** 按规则类型分布 */
  by_type?: Record<string, number>;
  /** 按股票分布 */
  by_code?: Record<string, number>;
  [key: string]: unknown;
}

/** 异常类型（对齐后端 domains/alert/anomaly.py AnomalyDetector 返回值） */
export type AnomalyType = 'VOLUME' | 'PRICE_CHANGE' | 'AMPLITUDE' | 'CAPITAL_FLOW';

/** 异常严重等级 */
export type AnomalySeverity = 'HIGH' | 'MEDIUM';

/** 异常检测结果项（对齐后端 anomaly.py detect_all 返回的 dict） */
export interface AnomalyItem {
  /** 异常类型 */
  type: AnomalyType;
  /** 股票代码 */
  code: string;
  /** 发生时间 */
  time: string;
  /** 异常值 */
  value: number;
  /** 基准阈值 */
  threshold?: number;
  /** 严重等级 */
  severity?: AnomalySeverity;
  /** 描述 */
  description?: string;
  /** 收盘价 */
  close?: number;
  /** 量比（VOLUME 类型） */
  vol_ratio?: number;
  /** Z-Score（VOLUME 类型） */
  z_score?: number;
  /** 涨跌幅（VOLUME/PRICE_CHANGE 类型） */
  change_rate?: number;
  /** K 线类型 */
  kline_type?: string;
}

/** 异常检测请求（POST /alert/anomaly/detect） */
export interface DetectAnomalyRequest {
  code: string;
  kline_type?: string;
}

/** 异常检测响应（POST /alert/anomaly/detect） */
export interface DetectAnomalyResponse {
  anomalies: AnomalyItem[];
  count: number;
}
