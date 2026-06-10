/**
 * 指标注册表 - indicator_registry.js
 * 声明式指标注册管理器
 * 预注册 MA/EMA/BOLL/MACD/RSI/KDJ 等技术指标的计算函数
 * 
 * 每个指标定义包含:
 * - id: 指标唯一标识
 * - name: 显示名称
 * - type: 'overlay' (叠加主图) | 'independent' (独立副图)
 * - params: 参数定义 [{name, default, label}]
 * - calculate(data, params): 计算函数, 返回 [{time, value}] 或结构化数据
 */

const IndicatorRegistry = {
    /** @type {Map<string, Object>} 指标定义映射 */
    indicators: new Map(),

    /**
     * 初始化 - 注册所有内置指标
     */
    init() {
        this.registerBuiltinIndicators();
        console.log(`IndicatorRegistry initialized with ${this.indicators.size} indicators`);
    },

    /**
     * 注册指标定义
     * @param {Object} definition - 指标定义对象
     */
    register(definition) {
        if (!definition || !definition.id) {
            console.error('Invalid indicator definition:', definition);
            return;
        }
        this.indicators.set(definition.id, definition);
    },

    /**
     * 注销指标
     * @param {string} id - 指标ID
     */
    unregister(id) {
        this.indicators.delete(id);
    },

    /**
     * 获取指标定义
     * @param {string} id - 指标ID
     * @returns {Object|undefined} 指标定义
     */
    get(id) {
        return this.indicators.get(id);
    },

    /**
     * 获取所有指标定义
     * @returns {Object[]} 指标定义数组
     */
    getAll() {
        return Array.from(this.indicators.values());
    },

    /**
     * 获取指定类型的所有指标
     * @param {string} type - 'overlay' 或 'independent'
     * @returns {Object[]}
     */
    getByType(type) {
        return this.getAll().filter(def => def.type === type);
    },

    /**
     * 计算指定指标
     * @param {string} id - 指标ID
     * @param {Array} data - K线数据 [{time, open, high, low, close, volume}]
     * @param {Object} params - 计算参数 (可选，使用默认值)
     * @returns {Array} 计算结果
     */
    calculate(id, data, params = {}) {
        const def = this.indicators.get(id);
        if (!def) {
            console.warn(`Indicator ${id} not found`);
            return [];
        }

        // 合并默认参数
        const mergedParams = {};
        if (def.params) {
            def.params.forEach(p => {
                mergedParams[p.name] = params[p.name] !== undefined ? params[p.name] : p.default;
            });
        }

        try {
            return def.calculate(data, mergedParams);
        } catch (error) {
            console.error(`Error calculating indicator ${id}:`, error);
            return [];
        }
    },

    /**
     * 注册所有内置技术指标
     */
    registerBuiltinIndicators() {
        // ===== 叠加类指标 (Overlay) =====

        // MA - 简单移动平均线
        this.register({
            id: 'MA',
            name: '移动平均线 (MA)',
            type: 'overlay',
            params: [
                { name: 'period', default: 20, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                const result = [];
                for (let i = 0; i < data.length; i++) {
                    if (i < period - 1) {
                        result.push({ time: data[i].time, value: null });
                        continue;
                    }
                    let sum = 0;
                    for (let j = 0; j < period; j++) {
                        sum += data[i - j].close;
                    }
                    result.push({ time: data[i].time, value: sum / period });
                }
                return result.filter(item => item.value !== null);
            }
        });

        // EMA - 指数移动平均线
        this.register({
            id: 'EMA',
            name: '指数移动平均 (EMA)',
            type: 'overlay',
            params: [
                { name: 'period', default: 20, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                const multiplier = 2 / (period + 1);
                const result = [];

                if (data.length < period) return result;

                // 计算第一个 EMA (用 SMA)
                let sum = 0;
                for (let i = 0; i < period; i++) {
                    sum += data[i].close;
                }
                let ema = sum / period;
                result.push({ time: data[period - 1].time, value: ema });

                // 计算后续 EMA
                for (let i = period; i < data.length; i++) {
                    ema = (data[i].close - ema) * multiplier + ema;
                    result.push({ time: data[i].time, value: ema });
                }
                return result;
            }
        });

        // BOLL - 布林带
        this.register({
            id: 'BOLL',
            name: '布林带 (BOLL)',
            type: 'overlay',
            params: [
                { name: 'period', default: 20, label: '周期' },
                { name: 'stddev', default: 2, label: '标准差倍数' }
            ],
            calculate(data, params) {
                const period = params.period;
                const stddev = params.stddev;
                const result = { upper: [], middle: [], lower: [] };

                for (let i = 0; i < data.length; i++) {
                    if (i < period - 1) continue;

                    // 计算中轨 (SMA)
                    let sum = 0;
                    for (let j = 0; j < period; j++) {
                        sum += data[i - j].close;
                    }
                    const middle = sum / period;

                    // 计算标准差
                    let squaredDiffSum = 0;
                    for (let j = 0; j < period; j++) {
                        squaredDiffSum += Math.pow(data[i - j].close - middle, 2);
                    }
                    const stdDeviation = Math.sqrt(squaredDiffSum / period);

                    const time = data[i].time;
                    result.upper.push({ time, value: middle + stddev * stdDeviation });
                    result.middle.push({ time, value: middle });
                    result.lower.push({ time, value: middle - stddev * stdDeviation });
                }

                return result;
            }
        });

        // SAR - 抛物线指标
        this.register({
            id: 'SAR',
            name: '抛物线 (SAR)',
            type: 'overlay',
            params: [
                { name: 'af_start', default: 0.02, label: '起始AF' },
                { name: 'af_step', default: 0.02, label: 'AF步长' },
                { name: 'af_max', default: 0.2, label: 'AF最大值' }
            ],
            calculate(data, params) {
                if (data.length < 2) return [];
                const afStart = params.af_start;
                const afStep = params.af_step;
                const afMax = params.af_max;

                let isLong = data[1].close > data[0].close;
                let sar = isLong ? data[0].low : data[0].high;
                let extremePoint = isLong ? data[0].high : data[0].low;
                let af = afStart;
                const result = [{ time: data[0].time, value: sar }];

                for (let i = 1; i < data.length; i++) {
                    const prevSar = sar;
                    sar = prevSar + af * (extremePoint - prevSar);

                    if (isLong) {
                        sar = Math.min(sar, data[i - 1].low, i > 1 ? data[i - 2].low : data[i - 1].low);
                        if (data[i].high > extremePoint) {
                            extremePoint = data[i].high;
                            af = Math.min(af + afStep, afMax);
                        }
                        if (data[i].low < sar) {
                            isLong = false;
                            sar = extremePoint;
                            extremePoint = data[i].low;
                            af = afStart;
                        }
                    } else {
                        sar = Math.max(sar, data[i - 1].high, i > 1 ? data[i - 2].high : data[i - 1].high);
                        if (data[i].low < extremePoint) {
                            extremePoint = data[i].low;
                            af = Math.min(af + afStep, afMax);
                        }
                        if (data[i].high > sar) {
                            isLong = true;
                            sar = extremePoint;
                            extremePoint = data[i].high;
                            af = afStart;
                        }
                    }

                    result.push({ time: data[i].time, value: sar });
                }
                return result;
            }
        });

        // VWAP - 成交量加权平均价
        this.register({
            id: 'VWAP',
            name: '成交量加权 (VWAP)',
            type: 'overlay',
            params: [],
            calculate(data) {
                const result = [];
                let cumVolume = 0;
                let cumTypicalVolume = 0;

                for (let i = 0; i < data.length; i++) {
                    const typicalPrice = (data[i].high + data[i].low + data[i].close) / 3;
                    cumVolume += data[i].volume || 0;
                    cumTypicalVolume += typicalPrice * (data[i].volume || 0);

                    if (cumVolume > 0) {
                        result.push({
                            time: data[i].time,
                            value: cumTypicalVolume / cumVolume
                        });
                    }
                }
                return result;
            }
        });

        // ===== 独立指标 (Independent) =====

        // MACD
        this.register({
            id: 'MACD',
            name: 'MACD',
            type: 'independent',
            params: [
                { name: 'fast', default: 12, label: '快线周期' },
                { name: 'slow', default: 26, label: '慢线周期' },
                { name: 'signal', default: 9, label: '信号线周期' }
            ],
            calculate(data, params) {
                const fast = params.fast;
                const slow = params.slow;
                const signal = params.signal;

                if (data.length < slow) return { dif: [], dea: [], histogram: [] };

                // 计算 EMA
                const calcEMA = (values, period) => {
                    const k = 2 / (period + 1);
                    const result = [values[0]];
                    for (let i = 1; i < values.length; i++) {
                        result.push(values[i] * k + result[i - 1] * (1 - k));
                    }
                    return result;
                };

                const closes = data.map(d => d.close);
                const emaFast = calcEMA(closes, fast);
                const emaSlow = calcEMA(closes, slow);

                // DIF = EMA(fast) - EMA(slow)
                const difArr = emaFast.map((f, i) => f - emaSlow[i]);

                // DEA = EMA(DIF, signal)
                const deaArr = calcEMA(difArr, signal);

                const result = { dif: [], dea: [], histogram: [] };
                for (let i = slow - 1; i < data.length; i++) {
                    const dif = difArr[i];
                    const dea = deaArr[i];
                    const histogram = (dif - dea) * 2;
                    result.dif.push({ time: data[i].time, value: dif });
                    result.dea.push({ time: data[i].time, value: dea });
                    result.histogram.push({
                        time: data[i].time,
                        value: histogram,
                        color: histogram >= 0 ? '#f85149' : '#3fb950'
                    });
                }
                return result;
            }
        });

        // RSI - 相对强弱指数
        this.register({
            id: 'RSI',
            name: 'RSI 相对强弱',
            type: 'independent',
            params: [
                { name: 'period', default: 14, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                if (data.length < period + 1) return [];

                const result = [];
                let avgGain = 0;
                let avgLoss = 0;

                // 计算初始平均涨跌
                for (let i = 1; i <= period; i++) {
                    const change = data[i].close - data[i - 1].close;
                    if (change > 0) avgGain += change;
                    else avgLoss += Math.abs(change);
                }
                avgGain /= period;
                avgLoss /= period;

                let rsi = avgLoss === 0 ? 100 : 100 - (100 / (1 + avgGain / avgLoss));
                result.push({ time: data[period].time, value: rsi });

                // 后续使用平滑方法计算
                for (let i = period + 1; i < data.length; i++) {
                    const change = data[i].close - data[i - 1].close;
                    const gain = change > 0 ? change : 0;
                    const loss = change < 0 ? Math.abs(change) : 0;

                    avgGain = (avgGain * (period - 1) + gain) / period;
                    avgLoss = (avgLoss * (period - 1) + loss) / period;

                    rsi = avgLoss === 0 ? 100 : 100 - (100 / (1 + avgGain / avgLoss));
                    result.push({ time: data[i].time, value: rsi });
                }

                return result;
            }
        });

        // KDJ
        this.register({
            id: 'KDJ',
            name: 'KDJ 随机指标',
            type: 'independent',
            params: [
                { name: 'period', default: 9, label: 'RSV周期' },
                { name: 'k', default: 3, label: 'K平滑' },
                { name: 'd', default: 3, label: 'D平滑' }
            ],
            calculate(data, params) {
                const period = params.period;
                const kFactor = params.k;
                const dFactor = params.d;
                if (data.length < period) return { k: [], d: [], j: [] };

                const result = { k: [], d: [], j: [] };
                let prevK = 50, prevD = 50;

                for (let i = period - 1; i < data.length; i++) {
                    // 计算 RSV
                    let highest = -Infinity, lowest = Infinity;
                    for (let j = 0; j < period; j++) {
                        highest = Math.max(highest, data[i - j].high);
                        lowest = Math.min(lowest, data[i - j].low);
                    }
                    const rsv = highest === lowest ? 50 : ((data[i].close - lowest) / (highest - lowest)) * 100;

                    // 计算 K, D, J
                    const kVal = (2 * prevK + rsv) / kFactor;
                    const dVal = (2 * prevD + kVal) / dFactor;
                    const jVal = 3 * kVal - 2 * dVal;

                    result.k.push({ time: data[i].time, value: kVal });
                    result.d.push({ time: data[i].time, value: dVal });
                    result.j.push({ time: data[i].time, value: jVal });

                    prevK = kVal;
                    prevD = dVal;
                }

                return result;
            }
        });

        // ATR - 平均真实波幅
        this.register({
            id: 'ATR',
            name: 'ATR 波动率',
            type: 'independent',
            params: [
                { name: 'period', default: 14, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                if (data.length < period + 1) return [];

                // 计算真实波幅
                const trArr = [];
                for (let i = 1; i < data.length; i++) {
                    const tr = Math.max(
                        data[i].high - data[i].low,
                        Math.abs(data[i].high - data[i - 1].close),
                        Math.abs(data[i].low - data[i - 1].close)
                    );
                    trArr.push({ time: data[i].time, value: tr });
                }

                // 计算 ATR (SMA of TR)
                const result = [];
                for (let i = period - 1; i < trArr.length; i++) {
                    let sum = 0;
                    for (let j = 0; j < period; j++) {
                        sum += trArr[i - j].value;
                    }
                    result.push({ time: trArr[i].time, value: sum / period });
                }

                return result;
            }
        });

        // WR - 威廉指标
        this.register({
            id: 'WR',
            name: 'WR 威廉指标',
            type: 'independent',
            params: [
                { name: 'period', default: 14, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                const result = [];

                for (let i = period - 1; i < data.length; i++) {
                    let highest = -Infinity, lowest = Infinity;
                    for (let j = 0; j < period; j++) {
                        highest = Math.max(highest, data[i - j].high);
                        lowest = Math.min(lowest, data[i - j].low);
                    }
                    const wr = highest === lowest ? 0 : ((highest - data[i].close) / (highest - lowest)) * -100;
                    result.push({ time: data[i].time, value: wr });
                }

                return result;
            }
        });

        // CCI - 商品通道指数
        this.register({
            id: 'CCI',
            name: 'CCI 商品通道',
            type: 'independent',
            params: [
                { name: 'period', default: 14, label: '周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                const result = [];

                for (let i = period - 1; i < data.length; i++) {
                    // 计算典型价格
                    const tpArr = [];
                    for (let j = 0; j < period; j++) {
                        const idx = i - j;
                        tpArr.push((data[idx].high + data[idx].low + data[idx].close) / 3);
                    }

                    const tpMean = tpArr.reduce((a, b) => a + b, 0) / period;
                    const tpMad = tpArr.reduce((a, b) => a + Math.abs(b - tpMean), 0) / period;
                    const currentTP = (data[i].high + data[i].low + data[i].close) / 3;

                    const cci = tpMad === 0 ? 0 : (currentTP - tpMean) / (0.015 * tpMad);
                    result.push({ time: data[i].time, value: cci });
                }

                return result;
            }
        });

        // OBV - 能量潮
        this.register({
            id: 'OBV',
            name: 'OBV 能量潮',
            type: 'independent',
            params: [],
            calculate(data) {
                if (data.length === 0) return [];

                const result = [];
                let obv = 0;
                result.push({ time: data[0].time, value: obv });

                for (let i = 1; i < data.length; i++) {
                    if (data[i].close > data[i - 1].close) {
                        obv += data[i].volume || 0;
                    } else if (data[i].close < data[i - 1].close) {
                        obv -= data[i].volume || 0;
                    }
                    result.push({ time: data[i].time, value: obv });
                }

                return result;
            }
        });

        // DMI - 趋向指标
        this.register({
            id: 'DMI',
            name: 'DMI 趋向指标',
            type: 'independent',
            params: [
                { name: 'period', default: 14, label: '周期' },
                { name: 'adxPeriod', default: 14, label: 'ADX周期' }
            ],
            calculate(data, params) {
                const period = params.period;
                if (data.length < period + 1) return { pdi: [], mdi: [], adx: [] };

                const trArr = [], plusDM = [], minusDM = [];
                for (let i = 1; i < data.length; i++) {
                    const tr = Math.max(
                        data[i].high - data[i].low,
                        Math.abs(data[i].high - data[i - 1].close),
                        Math.abs(data[i].low - data[i - 1].close)
                    );
                    trArr.push(tr);

                    const upMove = data[i].high - data[i - 1].high;
                    const downMove = data[i - 1].low - data[i].low;
                    plusDM.push(upMove > downMove && upMove > 0 ? upMove : 0);
                    minusDM.push(downMove > upMove && downMove > 0 ? downMove : 0);
                }

                const result = { pdi: [], mdi: [], adx: [] };

                // 平滑计算
                let sumTR = trArr.slice(0, period).reduce((a, b) => a + b, 0);
                let sumPDM = plusDM.slice(0, period).reduce((a, b) => a + b, 0);
                let sumMDM = minusDM.slice(0, period).reduce((a, b) => a + b, 0);

                const smoothedTR = [sumTR];
                const smoothedPDM = [sumPDM];
                const smoothedMDM = [sumMDM];

                for (let i = period; i < trArr.length; i++) {
                    sumTR = sumTR - sumTR / period + trArr[i];
                    sumPDM = sumPDM - sumPDM / period + plusDM[i];
                    sumMDM = sumMDM - sumMDM / period + minusDM[i];
                    smoothedTR.push(sumTR);
                    smoothedPDM.push(sumPDM);
                    smoothedMDM.push(sumMDM);
                }

                const adxArr = [];
                for (let i = 0; i < smoothedTR.length; i++) {
                    const pdi = (smoothedPDM[i] / smoothedTR[i]) * 100;
                    const mdi = (smoothedMDM[i] / smoothedTR[i]) * 100;
                    const time = data[i + period].time;
                    result.pdi.push({ time, value: pdi });
                    result.mdi.push({ time, value: mdi });

                    const dx = pdi + mdi === 0 ? 0 : Math.abs(pdi - mdi) / (pdi + mdi) * 100;
                    adxArr.push(dx);

                    // ADX is smoothed DX
                    if (adxArr.length >= period) {
                        let adxSum = 0;
                        for (let j = 0; j < period; j++) {
                            adxSum += adxArr[adxArr.length - 1 - j];
                        }
                        result.adx.push({ time, value: adxSum / period });
                    }
                }

                return result;
            }
        });

        // BIAS - 乖离率
        this.register({
            id: 'BIAS',
            name: 'BIAS 乖离率',
            type: 'independent',
            params: [
                { name: 'periods', default: [6, 12, 24], label: '周期列表' }
            ],
            calculate(data, params) {
                const periods = Array.isArray(params.periods) ? params.periods : [6, 12, 24];
                const result = {};

                periods.forEach(period => {
                    result[`bias${period}`] = [];
                    for (let i = period - 1; i < data.length; i++) {
                        let sum = 0;
                        for (let j = 0; j < period; j++) {
                            sum += data[i - j].close;
                        }
                        const ma = sum / period;
                        const bias = ((data[i].close - ma) / ma) * 100;
                        result[`bias${period}`].push({ time: data[i].time, value: bias });
                    }
                });

                return result;
            }
        });

        console.log('Builtin indicators registered');
    }
};
