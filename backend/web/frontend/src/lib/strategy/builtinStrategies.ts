/**
 * 内置策略静态目录
 *
 * 与后端 strategies/registry.py 同步。
 * 这是 fetchStrategies() 的本地兜底（当 /api/strategies/list 不可用时）。
 */
import type { StrategyInfo } from '@/types/strategy';

export const BUILTIN_STRATEGIES: StrategyInfo[] = [
  {
    id: 'ma_cross',
    name: '均线交叉',
    description: '短期均线上穿/下穿长期均线产生买卖信号',
    category: 'trend',
    params: { short_period: 5, long_period: 20 },
  },
  {
    id: 'multi_ma',
    name: '多均线系统',
    description: '多条均线排列组合判断趋势方向',
    category: 'trend',
    params: { periods: [5, 10, 20, 60] },
  },
];

export default BUILTIN_STRATEGIES;
