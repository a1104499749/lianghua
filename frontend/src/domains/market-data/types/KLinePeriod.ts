/**
 * KLine period types. Aligned with backend v2 `domains/market_data/values.py::KLineType`.
 */
export type KLinePeriod =
  | 'K_1M' | 'K_5M' | 'K_15M' | 'K_30M' | 'K_60M'
  | 'K_DAY' | 'K_WEEK' | 'K_MONTH';

export const KLINE_PERIOD_OPTIONS: { value: KLinePeriod; label: string }[] = [
  { value: 'K_1M', label: '1分' },
  { value: 'K_5M', label: '5分' },
  { value: 'K_15M', label: '15分' },
  { value: 'K_30M', label: '30分' },
  { value: 'K_60M', label: '60分' },
  { value: 'K_DAY', label: '日' },
  { value: 'K_WEEK', label: '周' },
  { value: 'K_MONTH', label: '月' },
];
