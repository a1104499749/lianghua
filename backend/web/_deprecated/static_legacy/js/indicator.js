/**
 * 技术指标组件 - indicator.js
 * 负责加载和渲染技术指标
 */

const IndicatorManager = {
    indicatorData: {},
    indicatorCharts: {},

    /**
     * Load indicators from API
     */
    async loadIndicators(code, period) {
        try {
            // Get enabled indicators
            const overlayIndicators = AppState.indicators.overlay;
            const independentIndicators = AppState.indicators.independent;

            if (overlayIndicators.length === 0 && independentIndicators.length === 0) {
                return;
            }

            // Build indicator params string
            const params = {};
            overlayIndicators.forEach(ind => {
                if (AppState.indicatorParams[ind]) {
                    params[ind] = AppState.indicatorParams[ind];
                }
            });
            independentIndicators.forEach(ind => {
                if (AppState.indicatorParams[ind]) {
                    params[ind] = AppState.indicatorParams[ind];
                }
            });

            const indicatorsStr = [...overlayIndicators, ...independentIndicators].join(',');
            const paramsStr = Object.entries(params)
                .map(([key, values]) => `${key}:${values.join(',')}`)
                .join(';');

            // Fetch indicator data
            const data = await Utils.apiRequest(
                `/api/indicator/${code}?type=${period}&indicators=${indicatorsStr}&params=${encodeURIComponent(paramsStr)}`
            );

            if (data.error) {
                console.error('Indicator API error:', data.error);
                return;
            }

            this.indicatorData = data.indicators || {};

            // Render indicators
            this.renderOverlayIndicators(overlayIndicators);
            this.renderIndependentIndicators(independentIndicators);

        } catch (error) {
            console.error('Failed to load indicators:', error);
        }
    },

    /**
     * Render overlay indicators (MA, EMA, BOLL, SAR, VWAP)
     */
    renderOverlayIndicators(indicators) {
        indicators.forEach(indicator => {
            switch (indicator) {
                case 'MA':
                    this.renderMA();
                    break;
                case 'EMA':
                    this.renderEMA();
                    break;
                case 'BOLL':
                    this.renderBOLL();
                    break;
                case 'SAR':
                    this.renderSAR();
                    break;
                case 'VWAP':
                    this.renderVWAP();
                    break;
            }
        });

        // Remove disabled overlay indicators
        ['MA', 'EMA', 'BOLL', 'SAR', 'VWAP'].forEach(ind => {
            if (!indicators.includes(ind)) {
                this.removeOverlayIndicator(ind);
            }
        });
    },

    /**
     * Render MA indicators
     */
    renderMA() {
        const maData = this.indicatorData.MA;
        if (!maData) return;

        const colors = ['#3b82f6', '#f59e0b', '#10b981', '#8b5cf6', '#ef4444'];
        let colorIndex = 0;

        Object.entries(maData).forEach(([period, data]) => {
            const color = colors[colorIndex % colors.length];
            KLineManager.addMAOverlay(data, period, color);
            colorIndex++;
        });
    },

    /**
     * Render EMA indicators
     */
    renderEMA() {
        const emaData = this.indicatorData.EMA;
        if (!emaData) return;

        const colors = ['#f97316', '#06b6d4', '#a855f7', '#ec4899'];
        let colorIndex = 0;

        Object.entries(emaData).forEach(([period, data]) => {
            const color = colors[colorIndex % colors.length];
            KLineManager.addMAOverlay(data, `EMA${period}`, color);
            colorIndex++;
        });
    },

    /**
     * Render BOLL indicator
     */
 renderBOLL() {
        const bollData = this.indicatorData.BOLL;
        if (!bollData) return;

        // Upper band
        if (bollData.upper) {
            KLineManager.addMAOverlay(bollData.upper, 'BOLL_UPPER', '#f59e0b');
        }

        // Middle band
        if (bollData.middle) {
            KLineManager.addMAOverlay(bollData.middle, 'BOLL_MIDDLE', '#3b82f6');
        }

        // Lower band
        if (bollData.lower) {
            KLineManager.addMAOverlay(bollData.lower, 'BOLL_LOWER', '#10b981');
        }
    },

    /**
     * Render SAR indicator (overlay)
     */
    renderSAR() {
        const sarData = this.indicatorData.SAR;
        if (!sarData || !sarData.sar) return;
        KLineManager.addMAOverlay(sarData.sar, 'SAR', '#ec4899');
    },

    /**
     * Render VWAP indicator (overlay)
     */
    renderVWAP() {
        const vwapData = this.indicatorData.VWAP;
        if (!vwapData || !vwapData.vwap) return;
        KLineManager.addMAOverlay(vwapData.vwap, 'VWAP', '#06b6d4');
    },

    /**
     * Remove overlay indicator
     */
    removeOverlayIndicator(indicator) {
        switch (indicator) {
            case 'MA':
                AppState.indicatorParams.MA.forEach(period => {
                    KLineManager.removeMAOverlay(period);
                });
                break;
            case 'EMA':
                AppState.indicatorParams.EMA.forEach(period => {
                    KLineManager.removeMAOverlay(`EMA${period}`);
                });
                break;
            case 'BOLL':
                KLineManager.removeMAOverlay('BOLL_UPPER');
                KLineManager.removeMAOverlay('BOLL_MIDDLE');
                KLineManager.removeMAOverlay('BOLL_LOWER');
                break;
            case 'SAR':
                KLineManager.removeMAOverlay('SAR');
                break;
            case 'VWAP':
                KLineManager.removeMAOverlay('VWAP');
                break;
        }
    },

    /**
     * Render independent indicators (MACD, RSI, KDJ, ATR, OBV, WR, CCI, DMI, BIAS, TRIX, DMA, ROC)
     */
    renderIndependentIndicators(indicators) {
        // Show/hide indicator chart container
        const indicatorChart = document.getElementById('indicatorChart');
        if (indicatorChart) {
            indicatorChart.style.display = indicators.length > 0 ? 'block' : 'none';
        }

        indicators.forEach(indicator => {
            switch (indicator) {
                case 'MACD':
                    this.renderMACD();
                    break;
                case 'RSI':
                    this.renderRSI();
                    break;
                case 'KDJ':
                    this.renderKDJ();
                    break;
                case 'ATR':
                    this.renderSingleLineIndicator('ATR', this.indicatorData.ATR, '#f97316');
                    break;
                case 'OBV':
                    this.renderSingleLineIndicator('OBV', this.indicatorData.OBV, '#3b82f6', 'obv');
                    break;
                case 'WR':
                    this.renderSingleLineIndicator('WR', this.indicatorData.WR, '#a855f7');
                    break;
                case 'CCI':
                    this.renderSingleLineIndicator('CCI', this.indicatorData.CCI, '#ec4899');
                    break;
                case 'DMI':
                    this.renderDMI();
                    break;
                case 'BIAS':
                    this.renderSingleLineIndicator('BIAS', this.indicatorData.BIAS, '#14b8a6');
                    break;
                case 'TRIX':
                    this.renderDualLineIndicator('TRIX', this.indicatorData.TRIX, '#f59e0b', '#3b82f6');
                    break;
                case 'DMA':
                    this.renderDualLineIndicator('DMA', this.indicatorData.DMA, '#3b82f6', '#f59e0b');
                    break;
                case 'ROC':
                    this.renderDualLineIndicator('ROC', this.indicatorData.ROC, '#10b981', '#8b5cf6');
                    break;
            }
        });
    },

    /**
     * Render MACD indicator
     */
    renderMACD() {
        const macdData = this.indicatorData.MACD;
        if (!macdData) return;

        const container = document.getElementById('indicatorChart');
        if (!container) return;

        // Clear existing chart
        if (this.indicatorCharts.MACD) {
            this.indicatorCharts.MACD.remove();
        }

        // Create chart
        const chart = LightweightCharts.createChart(container, {
            width: container.clientWidth,
            height: container.clientHeight,
            layout: {
                background: { color: '#161b22' },
                textColor: '#8b949e',
                fontSize: 11
            },
            grid: {
                vertLines: { color: 'rgba(59, 130, 246, 0.05)' },
                horzLines: { color: 'rgba(59, 130, 246, 0.05)' }
            },
            rightPriceScale: {
                borderColor: 'rgba(59, 130, 246, 0.2)'
            },
            timeScale: {
                visible: false
            },
            crosshair: {
                vertLine: { visible: false },
                horzLine: { visible: false }
            }
        });

        // Add histogram series
        const histogramSeries = chart.addHistogramSeries({
            color: '#3b82f6',
            priceFormat: {
                type: 'price',
                precision: 4,
                minMove: 0.0001
            }
        });

        // Add DIF line
        const difSeries = chart.addLineSeries({
            color: '#3b82f6',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false
        });

        // Add DEA line
        const deaSeries = chart.addLineSeries({
            color: '#f59e0b',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false
        });

        // Set data
        if (macdData.histogram) {
            const histogramFormatted = macdData.histogram.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value,
                color: item.value >= 0 ? 'rgba(248, 81, 73, 0.7)' : 'rgba(63, 185, 80, 0.7)'
            }));
            histogramSeries.setData(histogramFormatted);
        }

        if (macdData.dif) {
            const difFormatted = macdData.dif.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            difSeries.setData(difFormatted);
        }

        if (macdData.dea) {
            const deaFormatted = macdData.dea.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            deaSeries.setData(deaFormatted);
        }

        // Fit content
        chart.timeScale().fitContent();

        this.indicatorCharts.MACD = chart;
    },

    /**
     * Render RSI indicator
     */
    renderRSI() {
        const rsiData = this.indicatorData.RSI;
        if (!rsiData) return;

        const container = document.getElementById('indicatorChart');
        if (!container) return;

        // Clear existing chart
        if (this.indicatorCharts.RSI) {
            this.indicatorCharts.RSI.remove();
        }

        // Create chart
        const chart = LightweightCharts.createChart(container, {
            width: container.clientWidth,
            height: container.clientHeight,
            layout: {
                background: { color: '#161b22' },
                textColor: '#8b949e',
                fontSize: 11
            },
            grid: {
                vertLines: { color: 'rgba(59, 130, 246, 0.05)' },
                horzLines: { color: 'rgba(59, 130, 246, 0.05)' }
            },
            rightPriceScale: {
                borderColor: 'rgba(59, 130, 246, 0.2)',
                scaleMargins: {
                    top: 0.1,
                    bottom: 0.1
                }
            },
            timeScale: {
                visible: false
            },
            crosshair: {
                vertLine: { visible: false },
                horzLine: { visible: false }
            }
        });

        // Add RSI line
        const rsiSeries = chart.addLineSeries({
            color: '#a855f7',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: true
        });

        // Set data
        Object.entries(rsiData).forEach(([period, data]) => {
            const formattedData = data.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            rsiSeries.setData(formattedData);
        });

        // Fit content
        chart.timeScale().fitContent();

        this.indicatorCharts.RSI = chart;
    },

    /**
     * Render KDJ indicator
     */
    renderKDJ() {
        const kdjData = this.indicatorData.KDJ;
        if (!kdjData) return;

        const container = document.getElementById('indicatorChart');
        if (!container) return;

        // Clear existing chart
        if (this.indicatorCharts.KDJ) {
            this.indicatorCharts.KDJ.remove();
        }

        // Create chart
        const chart = LightweightCharts.createChart(container, {
            width: container.clientWidth,
            height: container.clientHeight,
            layout: {
                background: { color: '#161b22' },
                textColor: '#8b949e',
                fontSize: 11
            },
            grid: {
                vertLines: { color: 'rgba(59, 130, 246, 0.05)' },
                horzLines: { color: 'rgba(59, 130, 246, 0.05)' }
            },
            rightPriceScale: {
                borderColor: 'rgba(59, 130, 246, 0.2)',
                scaleMargins: {
                    top: 0.1,
                    bottom: 0.1
                }
            },
            timeScale: {
                visible: false
            },
            crosshair: {
                vertLine: { visible: false },
                horzLine: { visible: false }
            }
        });

        // Add K line
        const kSeries = chart.addLineSeries({
            color: '#3b82f6',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false
        });

        // Add D line
        const dSeries = chart.addLineSeries({
            color: '#f59e0b',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false
        });

        // Add J line
        const jSeries = chart.addLineSeries({
            color: '#10b981',
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false
        });

        // Set data
        if (kdjData.k) {
            const kFormatted = kdjData.k.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            kSeries.setData(kFormatted);
        }

        if (kdjData.d) {
            const dFormatted = kdjData.d.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            dSeries.setData(dFormatted);
        }

        if (kdjData.j) {
            const jFormatted = kdjData.j.map(item => ({
                time: KLineManager.formatTime(item.time_key),
                value: item.value
            }));
            jSeries.setData(jFormatted);
        }

        // Fit content
        chart.timeScale().fitContent();

        this.indicatorCharts.KDJ = chart;
    },

    /**
     * Helper: Create a standard indicator chart container
     */
    _createIndicatorChart(name) {
        const container = document.getElementById('indicatorChart');
        if (!container) return null;

        // Clear existing chart for this indicator
        if (this.indicatorCharts[name]) {
            this.indicatorCharts[name].remove();
        }

        const chart = LightweightCharts.createChart(container, {
            width: container.clientWidth,
            height: container.clientHeight,
            layout: { background: { color: '#161b22' }, textColor: '#8b949e', fontSize: 11 },
            grid: { vertLines: { color: 'rgba(59, 130, 246, 0.05)' }, horzLines: { color: 'rgba(59, 130, 246, 0.05)' } },
            rightPriceScale: { borderColor: 'rgba(59, 130, 246, 0.2)', scaleMargins: { top: 0.1, bottom: 0.1 } },
            timeScale: { visible: false },
            crosshair: { vertLine: { visible: false }, horzLine: { visible: false } }
        });

        return chart;
    },

    /**
     * Helper: Format indicator data for chart
     */
    _formatData(data) {
        return data.map(item => ({
            time: KLineManager.formatTime(item.time_key),
            value: item.value
        }));
    },

    /**
     * Render single-line indicator (ATR, OBV, WR, CCI, BIAS)
     */
    renderSingleLineIndicator(name, data, color, dataKey) {
        if (!data) return;

        const chart = this._createIndicatorChart(name);
        if (!chart) return;

        const series = chart.addLineSeries({
            color: color,
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: true
        });

        // Find the data array
        let seriesData = null;
        if (dataKey && data[dataKey]) {
            seriesData = data[dataKey];
        } else {
            // Try to find the first available data key
            const keys = Object.keys(data);
            for (const key of keys) {
                if (Array.isArray(data[key])) {
                    seriesData = data[key];
                    break;
                }
            }
        }

        if (seriesData) {
            series.setData(this._formatData(seriesData));
        }

        chart.timeScale().fitContent();
        this.indicatorCharts[name] = chart;
    },

    /**
     * Render DMI indicator (three lines: +DI, -DI, ADX)
     */
    renderDMI() {
        const dmiData = this.indicatorData.DMI;
        if (!dmiData) return;

        const chart = this._createIndicatorChart('DMI');
        if (!chart) return;

        const plusDiSeries = chart.addLineSeries({ color: '#3b82f6', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        const minusDiSeries = chart.addLineSeries({ color: '#f59e0b', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        const adxSeries = chart.addLineSeries({ color: '#ef4444', lineWidth: 1, priceLineVisible: false, lastValueVisible: true });

        if (dmiData.plus_di) plusDiSeries.setData(this._formatData(dmiData.plus_di));
        if (dmiData.minus_di) minusDiSeries.setData(this._formatData(dmiData.minus_di));
        if (dmiData.adx) adxSeries.setData(this._formatData(dmiData.adx));

        chart.timeScale().fitContent();
        this.indicatorCharts.DMI = chart;
    },

    /**
     * Render dual-line indicator (TRIX, DMA, ROC)
     */
    renderDualLineIndicator(name, data, color1, color2) {
        if (!data) return;

        const chart = this._createIndicatorChart(name);
        if (!chart) return;

        const keys = Object.keys(data);
        if (keys.length < 2) return;

        const series1 = chart.addLineSeries({ color: color1, lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        const series2 = chart.addLineSeries({ color: color2, lineWidth: 1, priceLineVisible: false, lastValueVisible: true });

        if (data[keys[0]]) series1.setData(this._formatData(data[keys[0]]));
        if (data[keys[1]]) series2.setData(this._formatData(data[keys[1]]));

        chart.timeScale().fitContent();
        this.indicatorCharts[name] = chart;
    },

    /**
     * Destroy all indicator charts
     */
    destroy() {
        Object.values(this.indicatorCharts).forEach(chart => {
            if (chart) chart.remove();
        });
        this.indicatorCharts = {};
        this.indicatorData = {};
    }
};