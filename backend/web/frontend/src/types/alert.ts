/**
 * Alert system types.
 */

/** Alert condition operators */
export type AlertOperator =
  | '>'
  | '<'
  | '>='
  | '<='
  | '=='
  | 'cross_above'
  | 'cross_below';

/** Alert condition logic */
export type AlertLogic = 'and' | 'or';

/** Single alert condition */
export interface AlertCondition {
  indicator: string;
  operator: AlertOperator;
  value: number;
}

/** Alert rule definition */
export interface AlertRule {
  id?: string;
  code: string;
  name: string;
  period: string;
  conditions: AlertCondition[];
  logic: AlertLogic;
  enabled: boolean;
  created_at?: string;
  updated_at?: string;
}

/** Alert history record */
export interface AlertHistoryRecord {
  id: string;
  rule_id: string;
  rule_name: string;
  code: string;
  triggered_at: string;
  trigger_value: number;
  trigger_detail: string;
  status: 'triggered' | 'acknowledged' | 'expired';
}

/** Alert rule creation request */
export interface CreateAlertRequest {
  code: string;
  name: string;
  period: string;
  conditions: AlertCondition[];
  logic: AlertLogic;
  enabled: boolean;
}
