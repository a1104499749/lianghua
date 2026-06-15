/**
 * 策略插件接口定义（Phase 4 增强）
 *
 * 设计原则（对齐 docs/ui/03_UI详细设计与实施路线图.md §五）：
 * - 每种策略是一个标准插件，对应 TypeScript 接口 `StrategyPlugin`
 * - 插件自描述：UI / 参数 / 状态 / 后端映射全部内嵌
 * - 通过 `registry` 统一注册和发现
 * - 新增策略只需实现接口 + 注册，UI 自动适配
 */

/** 策略分类（控制 Tab / 颜色 / 默认隐藏） */
export type StrategyCategory = 'technical' | 'fundamental' | 'sentiment' | 'composite';

/** 策略状态 */
export type StrategyStatus = 'available' | 'beta' | 'coming_soon' | 'deprecated';

/** 策略参数规格（单个参数项） */
export interface StrategyParamSpec {
  /** 参数唯一 key（与后端 API 字段名一致） */
  key: string;
  /** 显示名（中文） */
  label: string;
  /** 控件类型 */
  control: 'number' | 'slider' | 'select' | 'switch';
  /** 默认值 */
  default: number | string | boolean;
  /** 最小值（number / slider 必填） */
  min?: number;
  /** 最大值（number / slider 必填） */
  max?: number;
  /** 步长 */
  step?: number;
  /** 候选值（select 必填） */
  options?: Array<{ label: string; value: string | number }>;
  /** 帮助文字 */
  help?: string;
}

/** 策略卡片（UI 元数据 + 业务信息） */
export interface StrategyCard {
  /** 策略 ID（与后端 strategy 字段对应） */
  id: string;
  /** 分类 */
  category: StrategyCategory;
  /** 中文名 */
  name: string;
  /** 简短描述 */
  description: string;
  /** 状态 */
  status: StrategyStatus;
  /** 参数规格列表 */
  params: StrategyParamSpec[];
  /** 最后回测时间（运行时填充） */
  lastRunAt?: string;
  /** 最近收益（运行时填充） */
  lastTotalReturn?: number;
  /** 夏普（运行时填充） */
  lastSharpe?: number;
}

/** 策略运行参数（前端 → 后端） */
export interface StrategyRunParams {
  strategy: string;
  code?: string;
  start_date?: string;
  end_date?: string;
  initial_capital?: number;
  [paramKey: string]: string | number | boolean | undefined;
}

/** 策略注册表 API */
export interface StrategyRegistry {
  /** 列出所有策略 */
  listAll(): StrategyCard[];
  /** 按 ID 查找 */
  get(id: string): StrategyCard | undefined;
  /** 按分类过滤 */
  byCategory(cat: StrategyCategory): StrategyCard[];
  /** 注册新策略 */
  register(card: StrategyCard): void;
  /** 注销策略 */
  unregister(id: string): void;
}

/** 内置策略目录（与后端 strategies/registry.py 同步） */
export const BUILT_IN_STRATEGIES: StrategyCard[] = [
  {
    id: 'ma_cross',
    category: 'technical',
    name: 'MA金叉策略',
    description: '快慢均线金叉死叉信号驱动建仓 / 平仓',
    status: 'available',
    params: [
      { key: 'fast_period', label: '快线周期', control: 'slider', default: 5, min: 3, max: 30, step: 1 },
      { key: 'slow_period', label: '慢线周期', control: 'slider', default: 20, min: 10, max: 120, step: 1 },
      { key: 'ma_type', label: '均线类型', control: 'select', default: 'EMA',
        options: [{ label: 'EMA', value: 'EMA' }, { label: 'SMA', value: 'MA' }] },
    ],
  },
  {
    id: 'macd_cross',
    category: 'technical',
    name: 'MACD策略',
    description: 'DIF / DEA 金叉死叉 + 柱状图方向',
    status: 'available',
    params: [
      { key: 'fast', label: '快 EMA', control: 'number', default: 12, min: 2, max: 60 },
      { key: 'slow', label: '慢 EMA', control: 'number', default: 26, min: 5, max: 120 },
      { key: 'signal', label: '信号线', control: 'number', default: 9, min: 2, max: 60 },
    ],
  },
  {
    id: 'rsi_strategy',
    category: 'technical',
    name: 'RSI策略',
    description: '超买超卖反转信号',
    status: 'available',
    params: [
      { key: 'period', label: 'RSI 周期', control: 'slider', default: 14, min: 5, max: 30, step: 1 },
      { key: 'overbought', label: '超买阈值', control: 'number', default: 70, min: 50, max: 95 },
      { key: 'oversold', label: '超卖阈值', control: 'number', default: 30, min: 5, max: 50 },
    ],
  },
  {
    id: 'multi_ma',
    category: 'technical',
    name: '多周期MA策略',
    description: '日 / 周 / 月多周期 MA 共振信号',
    status: 'available',
    params: [
      { key: 'periods', label: 'MA 周期', control: 'select', default: '5,10,20,60',
        options: [
          { label: '短周期 5/10/20', value: '5,10,20' },
          { label: '中周期 10/20/60', value: '10,20,60' },
          { label: '长周期 20/60/120', value: '20,60,120' },
        ] },
    ],
  },
  {
    id: 'pe_select',
    category: 'fundamental',
    name: 'PE选股策略',
    description: '基于市盈率分位数的选股框架',
    status: 'coming_soon',
    params: [
      { key: 'pe_low', label: 'PE 下限', control: 'number', default: 0, min: 0, max: 100 },
      { key: 'pe_high', label: 'PE 上限', control: 'number', default: 30, min: 5, max: 200 },
    ],
  },
  {
    id: 'news_shock',
    category: 'sentiment',
    name: '新闻冲击策略',
    description: '重大新闻事件驱动的短线策略',
    status: 'coming_soon',
    params: [
      { key: 'shock_threshold', label: '冲击阈值', control: 'slider', default: 0.7, min: 0, max: 1, step: 0.05 },
    ],
  },
];

/** 分类元信息（中文标签 + 颜色 + 排序权重） */
export const STRATEGY_CATEGORY_META: Record<StrategyCategory, { label: string; color: string; order: number }> = {
  technical:   { label: '技术指标', color: '#2962ff', order: 1 },
  fundamental: { label: '基本面',   color: '#8b5cf6', order: 2 },
  sentiment:   { label: '舆情',     color: '#f59e0b', order: 3 },
  composite:   { label: '组合策略', color: '#10b981', order: 4 },
};
