/**
 * KLine period types. Aligned with backend v2 `shared/domain/values.py::KLineType`
 * which mirrors futu.KLType (13 periods).
 *
 * K_TIMESHARING: 分时图（3秒快照，非传统K线周期）
 */
export type KLinePeriod =
  | 'K_TIMESHARING'
  | 'K_1M'
  | 'K_3M'
  | 'K_5M'
  | 'K_10M'
  | 'K_15M'
  | 'K_30M'
  | 'K_60M'
  | 'K_120M'
  | 'K_DAY'
  | 'K_WEEK'
  | 'K_MON'
  | 'K_QUARTER'
  | 'K_YEAR';

/**
 * 完整 K_LINE 周期选项(14 个,含分时)
 * 用作"高级"周期面板/数据 API 调用的事实清单
 */
export const ALL_KLINE_PERIODS: { value: KLinePeriod; label: string }[] = [
  { value: 'K_TIMESHARING', label: '分时' },
  { value: 'K_1M', label: '1分' },
  { value: 'K_3M', label: '3分' },
  { value: 'K_5M', label: '5分' },
  { value: 'K_10M', label: '10分' },
  { value: 'K_15M', label: '15分' },
  { value: 'K_30M', label: '30分' },
  { value: 'K_60M', label: '60分' },
  { value: 'K_120M', label: '120分' },
  { value: 'K_DAY', label: '日' },
  { value: 'K_WEEK', label: '周' },
  { value: 'K_MON', label: '月' },
  { value: 'K_QUARTER', label: '季' },
  { value: 'K_YEAR', label: '年' },
];

/**
 * KLineToolbar 实际展示的周期(12 个,含分时,精简掉 K_10M/K_120M)
 *
 * 不展示 K_10M/K_120M 的原因:
 * 1. K_10M/K_120M 是富途 SDK 提供但实盘分笔极稀,单次 240 根 KLine 跨度大
 *    (10分×240=40 小时 ≈ 5 交易日;120分×240=1200 小时 ≈ 半年),与用户看盘心智不匹配
 * 2. UI 上一行 8-9 个选项已是上限,9 个在 KLineToolbar 宽度内仍可清晰展示
 * 3. 高级用户仍可在 "⚙ 设置 → 周期" 子页选择 K_10M/K_120M(走 ALL_KLINE_PERIODS)
 */
export const KLINE_PERIOD_OPTIONS: { value: KLinePeriod; label: string }[] = [
  { value: 'K_TIMESHARING', label: '分时' },
  { value: 'K_1M', label: '1分' },
  { value: 'K_3M', label: '3分' },
  { value: 'K_5M', label: '5分' },
  { value: 'K_15M', label: '15分' },
  { value: 'K_30M', label: '30分' },
  { value: 'K_60M', label: '60分' },
  { value: 'K_DAY', label: '日' },
  { value: 'K_WEEK', label: '周' },
  { value: 'K_MON', label: '月' },
  { value: 'K_QUARTER', label: '季' },
  { value: 'K_YEAR', label: '年' },
];

// ── 周期类型判断工具函数 ────────────────────────────────────────

/** 判断是否为分时周期 */
export function isTimeSharingPeriod(period: KLinePeriod): boolean {
  return period === 'K_TIMESHARING';
}

/** 所有分钟线级别周期（日内交易使用） */
const INTRADAY_PERIODS: KLinePeriod[] = [
  'K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M',
];

/**
 * 判断是否为日内分钟线周期（含分时）。
 * 用于决定是否启用实时 tick 合并、是否启用视口扩容等。
 */
export function isIntradayPeriod(period: KLinePeriod): boolean {
  return isTimeSharingPeriod(period) || INTRADAY_PERIODS.includes(period);
}

/** 常用周期（用于预取队列优先级调度） */
export const COMMON_PERIODS: KLinePeriod[] = [
  'K_DAY', 'K_WEEK', 'K_MON',
];
