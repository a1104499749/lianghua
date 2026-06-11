/**
 * Indicator Registry - Declarative indicator registration system.
 * Supports client-side calculation for 19 technical indicators.
 */

import type {
  IndicatorDefinition,
  IndicatorType,
  KLineCalcInput,
  IndicatorCalcResult,
  SimpleIndicatorPoint,
} from '../../types/indicator';

/** Simple Moving Average */
const calcMA = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) {
      sum += data[i - j].close;
    }
    result.push({ time_key: data[i].time_key, value: sum / period });
  }
  return result;
};

/** Exponential Moving Average */
const calcEMA = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  const multiplier = 2 / (period + 1);
  // Seed with SMA of first `period` values
  let sum = 0;
  for (let i = 0; i < period && i < data.length; i++) {
    sum += data[i].close;
  }
  if (period <= data.length) {
    let ema = sum / period;
    result.push({ time_key: data[period - 1].time_key, value: ema });
    for (let i = period; i < data.length; i++) {
      ema = (data[i].close - ema) * multiplier + ema;
      result.push({ time_key: data[i].time_key, value: ema });
    }
  }
  return result;
};

/** Relative Strength Index */
const calcRSI = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  if (data.length < period + 1) return result;

  let avgGain = 0;
  let avgLoss = 0;

  // Initial average
  for (let i = 1; i <= period; i++) {
    const change = data[i].close - data[i - 1].close;
    if (change > 0) avgGain += change;
    else avgLoss += Math.abs(change);
  }
  avgGain /= period;
  avgLoss /= period;

  let rsi = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  result.push({ time_key: data[period].time_key, value: rsi });

  // Smoothed RSI
  for (let i = period + 1; i < data.length; i++) {
    const change = data[i].close - data[i - 1].close;
    const gain = change > 0 ? change : 0;
    const loss = change < 0 ? Math.abs(change) : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    rsi = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
    result.push({ time_key: data[i].time_key, value: rsi });
  }
  return result;
};

/** Average True Range */
const calcATR = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  if (data.length < 2) return result;

  const trueRanges: number[] = [];
  for (let i = 1; i < data.length; i++) {
    const tr = Math.max(
      data[i].high - data[i].low,
      Math.abs(data[i].high - data[i - 1].close),
      Math.abs(data[i].low - data[i - 1].close),
    );
    trueRanges.push(tr);
  }

  if (trueRanges.length < period) return result;

  let atr = 0;
  for (let i = 0; i < period; i++) atr += trueRanges[i];
  atr /= period;
  result.push({ time_key: data[period].time_key, value: atr });

  for (let i = period; i < trueRanges.length; i++) {
    atr = (atr * (period - 1) + trueRanges[i]) / period;
    result.push({ time_key: data[i + 1].time_key, value: atr });
  }
  return result;
};

/** MACD (returns structured data with macd, signal, histogram) */
const calcMACD = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const fast = params.fast || 12;
  const slow = params.slow || 26;
  const signalPeriod = params.signal || 9;

  const emaFast = calcEMA(data, fast);
  const emaSlow = calcEMA(data, slow);

  // Build MACD line from EMA difference
  const macdPoints: SimpleIndicatorPoint[] = [];
  const fastMap = new Map(emaFast.map((p) => [p.time_key, p.value]));
  const slowMap = new Map(emaSlow.map((p) => [p.time_key, p.value]));

  for (const point of data) {
    const fv = fastMap.get(point.time_key);
    const sv = slowMap.get(point.time_key);
    if (fv !== undefined && sv !== undefined) {
      macdPoints.push({ time_key: point.time_key, value: fv - sv });
    }
  }

  // Signal line = EMA of MACD line
  const signalData: KLineCalcInput[] = macdPoints.map((p) => ({
    time_key: p.time_key,
    open: p.value,
    high: p.value,
    low: p.value,
    close: p.value,
    volume: 0,
  }));
  const signalPoints = calcEMA(signalData, signalPeriod);

  // Histogram
  const signalMap = new Map(signalPoints.map((p) => [p.time_key, p.value]));
  const histogramPoints: SimpleIndicatorPoint[] = [];
  for (const mp of macdPoints) {
    const sv = signalMap.get(mp.time_key);
    if (sv !== undefined) {
      histogramPoints.push({ time_key: mp.time_key, value: mp.value - sv });
    }
  }

  return {
    macd: macdPoints,
    signal: signalPoints,
    histogram: histogramPoints,
  };
};

/** Bollinger Bands */
const calcBOLL = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const period = params.period || 20;
  const stdDev = params.std_dev || 2;

  const upper: SimpleIndicatorPoint[] = [];
  const middle: SimpleIndicatorPoint[] = [];
  const lower: SimpleIndicatorPoint[] = [];

  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = 0; j < period; j++) sum += data[i - j].close;
    const mean = sum / period;

    let sqDiff = 0;
    for (let j = 0; j < period; j++) sqDiff += Math.pow(data[i - j].close - mean, 2);
    const sd = Math.sqrt(sqDiff / period);

    middle.push({ time_key: data[i].time_key, value: mean });
    upper.push({ time_key: data[i].time_key, value: mean + stdDev * sd });
    lower.push({ time_key: data[i].time_key, value: mean - stdDev * sd });
  }

  return { upper, middle, lower };
};

/** On-Balance Volume */
const calcOBV = (data: KLineCalcInput[]): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  if (data.length === 0) return result;

  let obv = 0;
  result.push({ time_key: data[0].time_key, value: obv });
  for (let i = 1; i < data.length; i++) {
    if (data[i].close > data[i - 1].close) obv += data[i].volume;
    else if (data[i].close < data[i - 1].close) obv -= data[i].volume;
    result.push({ time_key: data[i].time_key, value: obv });
  }
  return result;
};

/** Williams %R */
const calcWR = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  for (let i = period - 1; i < data.length; i++) {
    let highest = -Infinity;
    let lowest = Infinity;
    for (let j = 0; j < period; j++) {
      highest = Math.max(highest, data[i - j].high);
      lowest = Math.min(lowest, data[i - j].low);
    }
    const wr = highest === lowest ? -50 : ((highest - data[i].close) / (highest - lowest)) * -100;
    result.push({ time_key: data[i].time_key, value: wr });
  }
  return result;
};

/** KDJ (Stochastic Oscillator) */
const calcKDJ = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const period = params.period || 9;
  const kSmooth = params.k_smooth || 3;
  const dSmooth = params.d_smooth || 3;

  const kLine: SimpleIndicatorPoint[] = [];
  const dLine: SimpleIndicatorPoint[] = [];
  const jLine: SimpleIndicatorPoint[] = [];

  let prevK = 50;
  let prevD = 50;

  for (let i = period - 1; i < data.length; i++) {
    let highest = -Infinity;
    let lowest = Infinity;
    for (let j = 0; j < period; j++) {
      highest = Math.max(highest, data[i - j].high);
      lowest = Math.min(lowest, data[i - j].low);
    }
    const rsv = highest === lowest ? 50 : ((data[i].close - lowest) / (highest - lowest)) * 100;
    const k = (prevK * (kSmooth - 1) + rsv) / kSmooth;
    const d = (prevD * (dSmooth - 1) + k) / dSmooth;
    const j = 3 * k - 2 * d;

    kLine.push({ time_key: data[i].time_key, value: k });
    dLine.push({ time_key: data[i].time_key, value: d });
    jLine.push({ time_key: data[i].time_key, value: j });

    prevK = k;
    prevD = d;
  }

  return { k: kLine, d: dLine, j: jLine };
};

/** CCI (Commodity Channel Index) */
const calcCCI = (data: KLineCalcInput[], period: number): SimpleIndicatorPoint[] => {
  const result: SimpleIndicatorPoint[] = [];
  if (data.length < period) return result;

  for (let i = period - 1; i < data.length; i++) {
    // Typical price
    const tps: number[] = [];
    for (let j = 0; j < period; j++) {
      tps.push((data[i - j].high + data[i - j].low + data[i - j].close) / 3);
    }
    const mean = tps.reduce((a, b) => a + b, 0) / period;
    const meanDev = tps.reduce((a, b) => a + Math.abs(b - mean), 0) / period;
    const tp = (data[i].high + data[i].low + data[i].close) / 3;
    const cci = meanDev === 0 ? 0 : (tp - mean) / (0.015 * meanDev);
    result.push({ time_key: data[i].time_key, value: cci });
  }
  return result;
};

/** DMI (Directional Movement Index) */
const calcDMI = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const period = params.period || 14;
  const smooth = params.smooth || 14;

  if (data.length < period + 1) return { pdi: [], mdi: [], adx: [] };

  const trList: number[] = [];
  const plusDMList: number[] = [];
  const minusDMList: number[] = [];

  for (let i = 1; i < data.length; i++) {
    const tr = Math.max(
      data[i].high - data[i].low,
      Math.abs(data[i].high - data[i - 1].close),
      Math.abs(data[i].low - data[i - 1].close),
    );
    trList.push(tr);

    const upMove = data[i].high - data[i - 1].high;
    const downMove = data[i - 1].low - data[i].low;
    plusDMList.push(upMove > downMove && upMove > 0 ? upMove : 0);
    minusDMList.push(downMove > upMove && downMove > 0 ? downMove : 0);
  }

  // Smoothed TR, +DM, -DM
  let atr = trList.slice(0, period).reduce((a, b) => a + b, 0);
  let aPlusDM = plusDMList.slice(0, period).reduce((a, b) => a + b, 0);
  let aMinusDM = minusDMList.slice(0, period).reduce((a, b) => a + b, 0);

  const pdiPoints: SimpleIndicatorPoint[] = [];
  const mdiPoints: SimpleIndicatorPoint[] = [];
  const adxPoints: SimpleIndicatorPoint[] = [];
  const dxList: number[] = [];

  for (let i = period; i < trList.length; i++) {
    atr = atr - atr / period + trList[i];
    aPlusDM = aPlusDM - aPlusDM / period + plusDMList[i];
    aMinusDM = aMinusDM - aMinusDM / period + minusDMList[i];

    const pdi = atr === 0 ? 0 : (aPlusDM / atr) * 100;
    const mdi = atr === 0 ? 0 : (aMinusDM / atr) * 100;
    const dx = pdi + mdi === 0 ? 0 : (Math.abs(pdi - mdi) / (pdi + mdi)) * 100;

    pdiPoints.push({ time_key: data[i + 1].time_key, value: pdi });
    mdiPoints.push({ time_key: data[i + 1].time_key, value: mdi });
    dxList.push(dx);

    if (dxList.length >= smooth) {
      const adx = dxList.slice(-smooth).reduce((a, b) => a + b, 0) / smooth;
      adxPoints.push({ time_key: data[i + 1].time_key, value: adx });
    }
  }

  return { pdi: pdiPoints, mdi: mdiPoints, adx: adxPoints };
};

/** BIAS (Bias Ratio) */
const calcBIAS = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const periods = [params.p1 || 6, params.p2 || 12, params.p3 || 24];
  const series: Record<string, SimpleIndicatorPoint[]> = {};

  for (const period of periods) {
    const result: SimpleIndicatorPoint[] = [];
    for (let i = period - 1; i < data.length; i++) {
      let sum = 0;
      for (let j = 0; j < period; j++) sum += data[i - j].close;
      const ma = sum / period;
      const bias = ((data[i].close - ma) / ma) * 100;
      result.push({ time_key: data[i].time_key, value: bias });
    }
    series[`bias${period}`] = result;
  }
  return series;
};

/** TRIX (Triple Exponential Average) */
const calcTRIX = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const period = params.period || 14;
  const signalPeriod = params.signal || 20;

  // Triple EMA
  const ema1 = calcEMA(data, period);
  const emaData1: KLineCalcInput[] = ema1.map((p) => ({
    time_key: p.time_key, open: p.value, high: p.value, low: p.value, close: p.value, volume: 0,
  }));
  const ema2 = calcEMA(emaData1, period);
  const emaData2: KLineCalcInput[] = ema2.map((p) => ({
    time_key: p.time_key, open: p.value, high: p.value, low: p.value, close: p.value, volume: 0,
  }));
  const ema3 = calcEMA(emaData2, period);

  // TRIX = (EMA3[i] - EMA3[i-1]) / EMA3[i-1] * 100
  const trixLine: SimpleIndicatorPoint[] = [];
  for (let i = 1; i < ema3.length; i++) {
    const prev = ema3[i - 1].value;
    const trix = prev === 0 ? 0 : ((ema3[i].value - prev) / prev) * 100;
    trixLine.push({ time_key: ema3[i].time_key, value: trix });
  }

  // Signal = MA of TRIX
  const signalData: KLineCalcInput[] = trixLine.map((p) => ({
    time_key: p.time_key, open: p.value, high: p.value, low: p.value, close: p.value, volume: 0,
  }));
  const signalPoints = calcMA(signalData, signalPeriod);

  return { trix: trixLine, signal: signalPoints };
};

/** DMA (Different of Moving Average) */
const calcDMA = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const shortP = params.short || 10;
  const longP = params.long || 50;
  const signalP = params.signal || 10;

  const maShort = calcMA(data, shortP);
  const maLong = calcMA(data, longP);

  const shortMap = new Map(maShort.map((p) => [p.time_key, p.value]));
  const longMap = new Map(maLong.map((p) => [p.time_key, p.value]));

  const dmaLine: SimpleIndicatorPoint[] = [];
  for (const d of data) {
    const sv = shortMap.get(d.time_key);
    const lv = longMap.get(d.time_key);
    if (sv !== undefined && lv !== undefined) {
      dmaLine.push({ time_key: d.time_key, value: sv - lv });
    }
  }

  const amaData: KLineCalcInput[] = dmaLine.map((p) => ({
    time_key: p.time_key, open: p.value, high: p.value, low: p.value, close: p.value, volume: 0,
  }));
  const amaLine = calcMA(amaData, signalP);

  return { dma: dmaLine, ama: amaLine };
};

/** ROC (Rate of Change) */
const calcROC = (
  data: KLineCalcInput[],
  params: Record<string, number>,
): IndicatorCalcResult => {
  const period = params.period || 12;
  const signalP = params.signal || 6;

  const rocLine: SimpleIndicatorPoint[] = [];
  for (let i = period; i < data.length; i++) {
    const prev = data[i - period].close;
    const roc = prev === 0 ? 0 : ((data[i].close - prev) / prev) * 100;
    rocLine.push({ time_key: data[i].time_key, value: roc });
  }

  const rocmaData: KLineCalcInput[] = rocLine.map((p) => ({
    time_key: p.time_key, open: p.value, high: p.value, low: p.value, close: p.value, volume: 0,
  }));
  const rocmaLine = calcMA(rocmaData, signalP);

  return { roc: rocLine, rocma: rocmaLine };
};

// ========== Registry ==========

class IndicatorRegistryClass {
  private indicators = new Map<string, IndicatorDefinition>();

  register(definition: IndicatorDefinition): void {
    if (!definition.id) {
      console.error('Invalid indicator definition:', definition);
      return;
    }
    this.indicators.set(definition.id, definition);
  }

  get(id: string): IndicatorDefinition | undefined {
    return this.indicators.get(id);
  }

  getAll(): IndicatorDefinition[] {
    return Array.from(this.indicators.values());
  }

  getByType(type: IndicatorType): IndicatorDefinition[] {
    return this.getAll().filter((def) => def.type === type);
  }

  calculate(id: string, data: KLineCalcInput[], params: Record<string, number> = {}): IndicatorCalcResult | null {
    const def = this.indicators.get(id);
    if (!def) return null;
    return def.calculate(data, params);
  }

  /** Initialize built-in indicators */
  init(): void {
    // Overlay indicators
    this.register({
      id: 'MA',
      name: '移动均线',
      type: 'overlay',
      params: [
        { name: 'p1', default: 5, label: 'MA5' },
        { name: 'p2', default: 10, label: 'MA10' },
        { name: 'p3', default: 20, label: 'MA20' },
        { name: 'p4', default: 60, label: 'MA60' },
      ],
      calculate: (data, params) => {
        const series: Record<string, SimpleIndicatorPoint[]> = {};
        for (const [key, period] of Object.entries(params)) {
          series[key] = calcMA(data, period);
        }
        return series;
      },
    });

    this.register({
      id: 'EMA',
      name: '指数均线',
      type: 'overlay',
      params: [
        { name: 'p1', default: 12, label: 'EMA12' },
        { name: 'p2', default: 26, label: 'EMA26' },
      ],
      calculate: (data, params) => {
        const series: Record<string, SimpleIndicatorPoint[]> = {};
        for (const [key, period] of Object.entries(params)) {
          series[key] = calcEMA(data, period);
        }
        return series;
      },
    });

    this.register({
      id: 'BOLL',
      name: '布林带',
      type: 'overlay',
      params: [
        { name: 'period', default: 20, label: '周期' },
        { name: 'std_dev', default: 2, label: '标准差' },
      ],
      calculate: (data, params) => calcBOLL(data, params),
    });

    this.register({
      id: 'VWAP',
      name: '成交量加权均价',
      type: 'overlay',
      params: [],
      calculate: (data) => {
        const result: SimpleIndicatorPoint[] = [];
        let cumVolPrice = 0;
        let cumVol = 0;
        for (const d of data) {
          const typicalPrice = (d.high + d.low + d.close) / 3;
          cumVolPrice += typicalPrice * d.volume;
          cumVol += d.volume;
          result.push({ time_key: d.time_key, value: cumVol === 0 ? typicalPrice : cumVolPrice / cumVol });
        }
        return result;
      },
    });

    this.register({
      id: 'ENE',
      name: 'ENE轨道',
      type: 'overlay',
      params: [
        { name: 'short', default: 6, label: '短期' },
        { name: 'long', default: 24, label: '长期' },
        { name: 'k', default: 6, label: 'K值' },
      ],
      calculate: (data, params) => {
        const shortPeriod = params.short ?? 6;
        const longPeriod = params.long ?? 24;
        const k = params.k ?? 6;
        const maShort = calcMA(data, shortPeriod);
        const maLong = calcMA(data, longPeriod);
        const series: Record<string, SimpleIndicatorPoint[]> = {
          p1: [], // Upper rail
          p2: [], // Middle rail (ENE)
          p3: [], // Lower rail
        };
        const longMap = new Map(maLong.map((p) => [p.time_key, p.value]));
        for (const sp of maShort) {
          const lv = longMap.get(sp.time_key);
          if (lv === undefined) continue;
          const ene = (sp.value + lv) / 2;
          series.p1.push({ time_key: sp.time_key, value: sp.value * (1 + k / 100) });
          series.p2.push({ time_key: sp.time_key, value: ene });
          series.p3.push({ time_key: sp.time_key, value: lv * (1 - k / 100) });
        }
        return series;
      },
    });

    this.register({
      id: 'EXPMA',
      name: '指数平滑均线',
      type: 'overlay',
      params: [
        { name: 'p1', default: 12, label: 'EXPMA12' },
        { name: 'p2', default: 50, label: 'EXPMA50' },
      ],
      calculate: (data, params) => {
        const series: Record<string, SimpleIndicatorPoint[]> = {};
        for (const [key, period] of Object.entries(params)) {
          series[key] = calcEMA(data, period);
        }
        return series;
      },
    });

    // Independent indicators
    this.register({
      id: 'MACD',
      name: 'MACD',
      type: 'independent',
      params: [
        { name: 'fast', default: 12, label: '快线' },
        { name: 'slow', default: 26, label: '慢线' },
        { name: 'signal', default: 9, label: '信号线' },
      ],
      calculate: (data, params) => calcMACD(data, params),
    });

    this.register({
      id: 'RSI',
      name: 'RSI',
      type: 'independent',
      params: [{ name: 'period', default: 14, label: '周期' }],
      calculate: (data, params) => calcRSI(data, params.period || 14),
    });

    this.register({
      id: 'ATR',
      name: 'ATR',
      type: 'independent',
      params: [{ name: 'period', default: 14, label: '周期' }],
      calculate: (data, params) => calcATR(data, params.period || 14),
    });

    this.register({
      id: 'OBV',
      name: 'OBV',
      type: 'independent',
      params: [],
      calculate: (data) => calcOBV(data),
    });

    this.register({
      id: 'WR',
      name: '威廉指标',
      type: 'independent',
      params: [{ name: 'period', default: 14, label: '周期' }],
      calculate: (data, params) => calcWR(data, params.period || 14),
    });

    this.register({
      id: 'KDJ',
      name: '随机指标',
      type: 'independent',
      params: [
        { name: 'period', default: 9, label: '周期' },
        { name: 'k_smooth', default: 3, label: 'K平滑' },
        { name: 'd_smooth', default: 3, label: 'D平滑' },
      ],
      calculate: (data, params) => calcKDJ(data, params),
    });

    this.register({
      id: 'SAR',
      name: '抛物线指标',
      type: 'overlay',
      params: [
        { name: 'af_start', default: 0.02, label: '起始AF' },
        { name: 'af_step', default: 0.02, label: 'AF步长' },
        { name: 'af_max', default: 0.2, label: '最大AF' },
      ],
      calculate: (data, params) => {
        const afStart = params.af_start || 0.02;
        const afStep = params.af_step || 0.02;
        const afMax = params.af_max || 0.2;
        const result: SimpleIndicatorPoint[] = [];
        if (data.length < 2) return result;

        let isLong = data[1].close > data[0].close;
        let af = afStart;
        let ep = isLong ? data[0].high : data[0].low;
        let sar = isLong ? data[0].low : data[0].high;

        result.push({ time_key: data[0].time_key, value: sar });

        for (let i = 1; i < data.length; i++) {
          sar = sar + af * (ep - sar);

          if (isLong) {
            if (data[i].low < sar) {
              isLong = false;
              sar = ep;
              af = afStart;
              ep = data[i].low;
            } else {
              if (data[i].high > ep) {
                ep = data[i].high;
                af = Math.min(af + afStep, afMax);
              }
            }
          } else {
            if (data[i].high > sar) {
              isLong = true;
              sar = ep;
              af = afStart;
              ep = data[i].high;
            } else {
              if (data[i].low < ep) {
                ep = data[i].low;
                af = Math.min(af + afStep, afMax);
              }
            }
          }
          result.push({ time_key: data[i].time_key, value: sar });
        }
        return result;
      },
    });

    this.register({
      id: 'CCI',
      name: '顺势指标',
      type: 'independent',
      params: [{ name: 'period', default: 14, label: '周期' }],
      calculate: (data, params) => calcCCI(data, params.period || 14),
    });

    this.register({
      id: 'DMI',
      name: '趋向指标',
      type: 'independent',
      params: [
        { name: 'period', default: 14, label: '周期' },
        { name: 'smooth', default: 14, label: '平滑' },
      ],
      calculate: (data, params) => calcDMI(data, params),
    });

    this.register({
      id: 'BIAS',
      name: '乖离率',
      type: 'independent',
      params: [
        { name: 'p1', default: 6, label: 'BIAS6' },
        { name: 'p2', default: 12, label: 'BIAS12' },
        { name: 'p3', default: 24, label: 'BIAS24' },
      ],
      calculate: (data, params) => calcBIAS(data, params),
    });

    this.register({
      id: 'TRIX',
      name: '三重指数平均',
      type: 'independent',
      params: [
        { name: 'period', default: 14, label: '周期' },
        { name: 'signal', default: 20, label: '信号线' },
      ],
      calculate: (data, params) => calcTRIX(data, params),
    });

    this.register({
      id: 'DMA',
      name: '平行线差',
      type: 'independent',
      params: [
        { name: 'short', default: 10, label: '短期' },
        { name: 'long', default: 50, label: '长期' },
        { name: 'signal', default: 10, label: '信号' },
      ],
      calculate: (data, params) => calcDMA(data, params),
    });

    this.register({
      id: 'ROC',
      name: '变动速率',
      type: 'independent',
      params: [
        { name: 'period', default: 12, label: '周期' },
        { name: 'signal', default: 6, label: '信号' },
      ],
      calculate: (data, params) => calcROC(data, params),
    });

    console.log(`[IndicatorRegistry] Initialized with ${this.indicators.size} indicators`);
  }
}

/** Singleton registry instance */
export const indicatorRegistry = new IndicatorRegistryClass();

// Auto-initialize on module load
indicatorRegistry.init();
