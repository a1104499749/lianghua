// Mock 数据 - 市场数据
export const marketDataMock = {
  indices: [
    { name: '上证指数', price: 4125.76, change: 14.95, changePercent: 0.36, direction: 'up' },
    { name: '创业板指', price: 4336.74, change: 85.32, changePercent: 2.01, direction: 'up' },
    { name: '科创50', price: 2072.50, change: 83.07, changePercent: 4.18, direction: 'up' },
    { name: '沪深300', price: 3892.45, change: 31.82, changePercent: 0.82, direction: 'up' }
  ],
  stockSnapshot: {
    code: 'SZ.000725',
    name: '京东方A',
    price: 7.07,
    changePercent: 4.43,
    direction: 'up',
    volume: '186.5万',
    amount: '13.2亿',
    turnover: '1.84%',
    pe: 18.6
  },
  sectorHeatmap: [
    { name: '半导体', changePercent: 3.42, direction: 'up', tag: '领涨' },
    { name: '白酒', changePercent: 2.18, direction: 'up', tag: null },
    { name: '新能源车', changePercent: 1.85, direction: 'up', tag: null },
    { name: '光伏', changePercent: -0.72, direction: 'down', tag: null },
    { name: '房地产', changePercent: -1.34, direction: 'down', tag: '领跌' }
  ],
  marketSummary: {
    up: 3256,
    down: 1623,
    flat: 387,
    volume: '9,856亿'
  }
}

// Mock 数据 - 股票列表（持仓/自选）
export const stockListMock = {
  indices: [
    { name: '上证指数', price: 4125.76, changePercent: 0.36, direction: 'up' },
    { name: '创业板指', price: 4336.74, changePercent: 2.01, direction: 'up' },
  ],
  holdings: [
    { code: 'SZ.000725', name: '京东方A', price: 7.07, changePercent: 4.43, direction: 'up' },
    { code: 'SZ.300750', name: '宁德时代', price: 218.60, changePercent: 3.67, direction: 'up' },
    { code: 'SZ.002594', name: '比亚迪', price: 256.80, changePercent: 1.45, direction: 'up' },
    { code: 'SZ.159755', name: '电池ETF', price: 2.145, changePercent: 1.43, direction: 'up' },
    { code: 'SZ.300660', name: '江苏雷利', price: 31.20, changePercent: 3.22, direction: 'up' }
  ],
  watchlist: [
    { code: 'SZ.000725', name: '京东方A', price: 7.07, changePercent: 4.43, direction: 'up' },
    { code: 'SH.600519', name: '五粮液', price: 155.20, changePercent: -0.85, direction: 'down' },
    { code: 'SH.601318', name: '中国平安', price: 48.50, changePercent: 0.62, direction: 'up' },
    { code: 'SZ.000858', name: '五粮液', price: 128.30, changePercent: -1.20, direction: 'down' }
  ],
  news: [
    { text: '央行宣布降准0.5个百分点，释放长期资金约1万亿', time: '10:30' },
    { text: '半导体板块集体大涨，科创50涨超4%', time: '09:45' },
    { text: '北向资金净流入超80亿，大幅加仓新能源', time: '09:15' }
  ]
};

// Mock 数据 - 因子研究
export const factorDataMock = {
  summary: {
    icMean: 0.042,
    irRatio: 1.85,
    decayPeriod: 15,
    coverage: 94.2
  },
  factorGroups: [
    {
      name: 'A类 — 价格动量 (8)',
      factors: [
        { name: '动量_20D', ic: 0.058, rating: 3 },
        { name: 'RSI_14', ic: 0.041, rating: 2 },
        { name: '波动率比', ic: 0.035, rating: 2 },
        { name: '收益率偏度', ic: 0.012, rating: 1 }
      ]
    },
    {
      name: 'B类 — K线形态 (5)',
      factors: [
        { name: '锤子线', ic: 0.039, rating: 3 },
        { name: '吞没形态', ic: 0.032, rating: 2 },
        { name: '启明星', ic: 0.025, rating: 2 },
        { name: '十字星', ic: 0.008, rating: 1 }
      ]
    }
  ],
  topFactors: [
    { rank: 1, name: '动量_20D', return: 5.8 },
    { rank: 2, name: 'RSI_14', return: 4.1 },
    { rank: 3, name: '锤子线', return: 3.9 },
    { rank: 4, name: '成交量比', return: 3.2 },
    { rank: 5, name: 'MACD_DIF', return: 2.8 }
  ],
  correlationMatrix: {
    factors: ['MA5', 'RSI', 'MOM', 'VOL'],
    matrix: [
      [1.00, 0.45, 0.72, 0.12],
      [0.45, 1.00, 0.38, -0.21],
      [0.72, 0.38, 1.00, 0.08],
      [0.12, -0.21, 0.08, 1.00]
    ]
  }
}

// Mock 数据 - 策略配置
export const strategyDataMock = {
  current: {
    name: '双均线交叉 v2',
    stockPool: '自选股 (10)',
    status: '运行中'
  },
  parameters: [
    { label: '快线周期', value: 5, type: 'number' },
    { label: '慢线周期', value: 20, type: 'number' },
    { label: '初始资金', value: '1,000,000', type: 'text' }
  ],
  winRateMatrix: {
    headers: ['', 'BUY', 'SELL', 'HOLD'],
    rows: [
      { label: 'BUY', values: ['64.0%', '—', '48.2%'], colors: ['good', 'neutral', 'neutral'] },
      { label: 'SELL', values: ['—', '58.3%', '31.5%'], colors: ['neutral', 'good', 'bad'] },
      { label: 'HOLD', values: ['38.7%', '42.1%', '71.4%'], colors: ['bad', 'bad', 'good'] }
    ]
  },
  keyMetrics: {
    winRate: 62.4,
    profitLossRatio: 1.85,
    annualReturn: 23.4,
    maxDrawdown: -8.7
  },
  recentSignals: [
    { direction: 'BUY', stock: 'SZ.000725 京东方A', time: '14:28' },
    { direction: 'SELL', stock: 'SZ.002594 比亚迪', time: '11:15' },
    { direction: 'BUY', stock: 'SZ.300750 宁德时代', time: '09:45' }
  ]
}

// Mock 数据 - 回测
export const backtestDataMock = {
  parameters: {
    startDate: '2025-01-01',
    endDate: '2025-06-25',
    initialCapital: '1,000,000',
    mode: '全样本'
  },
  metrics: {
    totalReturn: 34.2,
    annualReturn: 23.4,
    maxDrawdown: -8.7,
    sharpe: 1.85,
    winRate: 62.4,
    tradeCount: 48
  },
  recentTrades: [
    { date: '06-24', direction: 'BUY', stock: '京东方A', quantity: 200, price: 7.02 },
    { date: '06-20', direction: 'SELL', stock: '比亚迪', quantity: 100, price: 270.5 },
    { date: '06-18', direction: 'BUY', stock: '宁德时代', quantity: 50, price: 215.0 },
    { date: '06-15', direction: 'SELL', stock: '五粮液', quantity: 80, price: 155.2 }
  ]
}

// Mock 数据 - 组合
export const portfolioDataMock = {
  overview: {
    totalAssets: 1342580,
    todayPnL: 12340,
    positionValue: 986420,
    cash: 356160
  },
  holdings: [
    { stock: '京东方A', quantity: 200, changePercent: 4.43, direction: 'up' },
    { stock: '宁德时代', quantity: 50, changePercent: 3.67, direction: 'up' },
    { stock: '比亚迪', quantity: 100, changePercent: 1.45, direction: 'up' },
    { stock: '电池ETF', quantity: 500, changePercent: 1.43, direction: 'up' },
    { stock: '江苏雷利', quantity: 300, changePercent: 3.22, direction: 'up' }
  ],
  tradeRecords: [
    { date: '06-25', stock: '京东方A', direction: '买', quantity: 200, price: 7.12, pnl: null },
    { date: '06-24', stock: '宁德时代', direction: '买', quantity: 50, price: 218.60, pnl: 405 },
    { date: '06-23', stock: '比亚迪', direction: '买', quantity: 100, price: 256.80, pnl: 1220 },
    { date: '06-20', stock: '电池ETF', direction: '买', quantity: 500, price: 2.145, pnl: 287 },
    { date: '06-18', stock: '江苏雷利', direction: '卖', quantity: -300, price: 31.20, pnl: -1860 },
    { date: '06-15', stock: '江苏雷利', direction: '买', quantity: 300, price: 29.85, pnl: 405 },
    { date: '06-10', stock: '宁德时代', direction: '卖', quantity: -100, price: 205.30, pnl: -2330 },
    { date: '06-05', stock: '比亚迪', direction: '买', quantity: 200, price: 242.10, pnl: 2940 }
  ],
  pnlStats: {
    period: '本月',
    totalPnL: 10267,
    returnRate: 1.47,
    outperformMarket: 0.27
  },
  stockContribution: [
    { stock: '东方财富', pnl: 19646, returnRate: 8.2, contribution: 191 },
    { stock: '京东方A', pnl: 16995, returnRate: 6.8, contribution: 165 },
    { stock: '比亚迪', pnl: -20625, returnRate: -4.2, contribution: -201 },
    { stock: '安踏龙', pnl: 2044, returnRate: 3.1, contribution: 20 },
    { stock: '深科技', pnl: -2044, returnRate: -1.8, contribution: -20 }
  ]
}

// Mock 数据 - K线图表
// @api POST /api/v1/market/kline - 获取K线数据
// @api POST /api/v1/market/indicators - 计算技术指标(MA/MACD/RSI等)

// 生成模拟K线数据
function generateMockKLineData(count: number) {
  const data = [];
  let time = new Date('2025-01-01').getTime() / 1000;
  let close = 300;

  for (let i = 0; i < count; i++) {
    const volatility = 5 + Math.random() * 10;
    const change = (Math.random() - 0.48) * volatility;
    const open = close;
    const high = Math.max(open, open + change) + Math.random() * volatility * 0.5;
    const low = Math.min(open, open + change) - Math.random() * volatility * 0.5;
    close = open + change;

    data.push({
      time: time as any,
      open: Math.round(open * 100) / 100,
      high: Math.round(high * 100) / 100,
      low: Math.round(low * 100) / 100,
      close: Math.round(close * 100) / 100,
    });

    // 跳过周末
    time += 24 * 60 * 60;
    const day = new Date(time * 1000).getDay();
    if (day === 0) time += 24 * 60 * 60;
    if (day === 6) time += 2 * 24 * 60 * 60;
  }

  return data;
}

// 生成模拟成交量数据
function generateMockVolumeData(klineData: typeof mockKLineData) {
  return klineData.map(item => ({
    time: item.time,
    value: item.close >= item.open ? Math.random() * 1000000 : -Math.random() * 1000000,
  }));
}

// 生成模拟均线数据
function generateMockMAData(klineData: typeof mockKLineData) {
  const closes = klineData.map(d => d.close);

  const calculateMA = (period: number) => {
    return klineData.map((item, index) => {
      if (index < period - 1) return null;
      const sum = closes.slice(index - period + 1, index + 1).reduce((a, b) => a + b, 0);
      return {
        time: item.time,
        value: Math.round((sum / period) * 100) / 100,
      };
    }).filter((item): item is { time: number; value: number } => item !== null);
  };

  return {
    ma5: calculateMA(5),
    ma10: calculateMA(10),
    ma20: calculateMA(20),
    ma60: calculateMA(60),
  };
}

// 生成数据（必须在函数定义后调用）
export const mockKLineData = generateMockKLineData(200);
export const mockVolumeData = generateMockVolumeData(mockKLineData);
export const mockMAData = generateMockMAData(mockKLineData);

export default {
  marketDataMock,
  factorDataMock,
  strategyDataMock,
  backtestDataMock,
  portfolioDataMock,
  mockKLineData,
  mockVolumeData,
  mockMAData,
};
