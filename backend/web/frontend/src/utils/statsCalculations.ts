/**
 * 前端统计计算工具函数
 * 
 * 【重要约定】
 * - 所有收益率计算在前端完成
 * - 后端不返回 daily_returns / monthly_returns 数组
 * - 前端基于原始K线数据实时计算
 */

import type { KLineDataPoint } from '@/types/kline';

/**
 * 计算日收益率序列
 * @param klines K线数据数组
 * @returns 日收益率数组（百分比）
 */
export function computeDailyReturns(klines: KLineDataPoint[]): number[] {
  if (!klines || klines.length < 2) return [];

  const returns: number[] = [];
  for (let i = 1; i < klines.length; i++) {
    const prevClose = klines[i - 1].close;
    const currClose = klines[i].close;
    if (prevClose > 0) {
      const dailyReturn = ((currClose - prevClose) / prevClose) * 100;
      returns.push(Number(dailyReturn.toFixed(4)));
    }
  }
  return returns;
}

/**
 * 计算累计收益率
 * @param klines K线数据数组
 * @returns 累计收益率数据
 */
export function computeCumulativeReturns(klines: KLineDataPoint[]): {
  labels: string[];
  values: number[];
  maxDrawdown: { start: number; end: number; value: number };
} {
  if (!klines || klines.length < 2) {
    return { labels: [], values: [], maxDrawdown: { start: 0, end: 0, value: 0 } };
  }

  const labels: string[] = [];
  const values: number[] = [];
  let cumulative = 0;
  let peak = 0;
  let peakIdx = 0;
  let maxDD = 0;
  let ddPeakIdx = 0;
  let ddTroughIdx = 0;

  for (let i = 0; i < klines.length; i++) {
    // 格式化日期标签
    const date = new Date(klines[i].time_key);
    labels.push(`${date.getMonth() + 1}/${date.getDate()}`);

    // 计算累计收益率
    if (i > 0) {
      const prevClose = klines[i - 1].close;
      const currClose = klines[i].close;
      if (prevClose > 0) {
        cumulative += ((currClose - prevClose) / prevClose) * 100;
      }
    }

    const pctVal = Number(cumulative.toFixed(2));
    values.push(pctVal);

    // 计算最大回撤
    if (pctVal > peak) {
      peak = pctVal;
      peakIdx = i;
    }
    const dd = peak - pctVal;
    if (dd > maxDD) {
      maxDD = dd;
      ddPeakIdx = peakIdx;
      ddTroughIdx = i;
    }
  }

  return {
    labels,
    values,
    maxDrawdown: {
      start: ddPeakIdx,
      end: ddTroughIdx,
      value: Number(maxDD.toFixed(2)),
    },
  };
}

/**
 * 计算月度收益率
 * @param klines K线数据数组
 * @returns 月度收益率数据
 */
export function computeMonthlyReturns(klines: KLineDataPoint[]): {
  labels: string[];
  values: number[];
} {
  if (!klines || klines.length < 2) {
    return { labels: [], values: [] };
  }

  // 按月分组
  const monthlyData: Record<string, { first: number; last: number }> = {};

  for (const kline of klines) {
    const date = new Date(kline.time_key);
    const key = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;

    if (!monthlyData[key]) {
      monthlyData[key] = { first: kline.close, last: kline.close };
    } else {
      monthlyData[key].last = kline.close;
    }
  }

  const labels: string[] = [];
  const values: number[] = [];

  // 按月份排序
  const sortedKeys = Object.keys(monthlyData).sort();
  for (const key of sortedKeys) {
    const [year, month] = key.split('-');
    labels.push(`${parseInt(month)}月`);
    const { first, last } = monthlyData[key];
    const monthlyReturn = first > 0 ? ((last - first) / first) * 100 : 0;
    values.push(Number(monthlyReturn.toFixed(1)));
  }

  return { labels, values };
}

/**
 * 计算波动率
 * @param returns 收益率序列
 * @param annualize 是否年化
 * @returns 波动率（百分比）
 */
export function computeVolatility(returns: number[], annualize: boolean = true): number {
  if (returns.length < 2) return 0;

  const mean = returns.reduce((a, b) => a + b, 0) / returns.length;
  const variance = returns.reduce((acc, r) => acc + Math.pow(r - mean, 2), 0) / returns.length;
  const stdDev = Math.sqrt(variance);

  if (annualize) {
    return Number((stdDev * Math.sqrt(252)).toFixed(2));
  }
  return Number(stdDev.toFixed(2));
}

/**
 * 计算最大回撤
 * @param values 净值序列
 * @returns 最大回撤百分比
 */
export function computeMaxDrawdown(values: number[]): number {
  if (values.length < 2) return 0;

  let peak = values[0];
  let maxDD = 0;

  for (const val of values) {
    if (val > peak) {
      peak = val;
    }
    const dd = (peak - val) / peak;
    if (dd > maxDD) {
      maxDD = dd;
    }
  }

  return Number((maxDD * 100).toFixed(2));
}

/**
 * 计算夏普比率
 * @param returns 日收益率序列
 * @param riskFreeAnnual 年化无风险收益率（默认2%）
 * @returns 夏普比率
 */
export function computeSharpeRatio(returns: number[], riskFreeAnnual: number = 2): number {
  if (returns.length < 10) return 0;

  const riskFreeDaily = riskFreeAnnual / 252 / 100; // 日化无风险收益率
  const dailyReturns = returns.map(r => r / 100); // 转换为小数

  const excessReturns = dailyReturns.map(r => r - riskFreeDaily);
  const meanExcess = excessReturns.reduce((a, b) => a + b, 0) / excessReturns.length;
  const stdExcess = Math.sqrt(
    excessReturns.reduce((acc, r) => acc + Math.pow(r - meanExcess, 2), 0) / excessReturns.length
  );

  if (stdExcess === 0) return 0;

  const sharpe = (meanExcess / stdExcess) * Math.sqrt(252);
  return Number(sharpe.toFixed(3));
}

export default {
  computeDailyReturns,
  computeCumulativeReturns,
  computeMonthlyReturns,
  computeVolatility,
  computeMaxDrawdown,
  computeSharpeRatio,
};