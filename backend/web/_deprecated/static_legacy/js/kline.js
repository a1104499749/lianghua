/**
 * K线图组件 - kline.js
 * 使用TradingView Lightweight Charts渲染K线图
 * 支持多数据叠加、多粒度切换
 */

const KLineManager = {
    chart: null,
    candleSeries: null,
    volumeSeries: null,
    maSeries: {},
    klineData: [],
    isInitialized: false,
    resizeHandler: null,  // 存储resize监听器引用

    // 多数据叠加相关
    overlayStocks: [], // [{code, name, series, data, color}]
    overlayMode: 'normalized', // absolute | normalized | percent
    overlayColors: ['#f97316', '#8b5cf6', '#06b6d4', '#ec4899', '#14b8a6'],

    /**
     * Initialize K-line chart
     */
    init() {
        if (this.isInitialized) return;

        this.createChart();
        this.bindEvents();
        this.isInitialized = true;
    },

    /**
     * Create TradingView chart
     */
    createChart() {
        const chartContainer = document.getElementById('klineChart');
        if (!chartContainer) return;

        // Clear existing chart
        if (this.chart) {
            this.chart.remove();
        }

        // Create new chart
        this.chart = LightweightCharts.createChart(chartContainer, {
            width: chartContainer.clientWidth,
            height: chartContainer.clientHeight,
            layout: {
                background: { color: '#161b22' },
                textColor: '#8b949e',
                fontSize: 12,
                fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
            },
            grid: {
                vertLines: { color: 'rgba(59, 130, 246, 0.1)' },
                horzLines: { color: 'rgba(59, 130, 246, 0.1)' }
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
                vertLine: {
                    width: 1,
                    color: 'rgba(59, 130, 246, 0.4)',
                    style: LightweightCharts.LineStyle.Dashed,
                    labelBackgroundColor: '#3b82f6'
                },
                horzLine: {
                    width: 1,
                    color: 'rgba(59, 130, 246, 0.4)',
                    style: LightweightCharts.LineStyle.Dashed,
                    labelBackgroundColor: '#3b82f6'
                }
            },
            rightPriceScale: {
                borderColor: 'rgba(59, 130, 246, 0.2)',
                scaleMargins: {
                    top: 0.1,
                    bottom: 0.2
                }
            },
            timeScale: {
                borderColor: 'rgba(59, 130, 246, 0.2)',
                timeVisible: true,
                secondsVisible: false
            }
        });

        // Add candlestick series
        this.candleSeries = this.chart.addCandlestickSeries({
            upColor: '#f85149',
            downColor: '#3fb950',
            borderDownColor: '#3fb950',
            borderUpColor: '#f85149',
            wickDownColor: '#3fb950',
            wickUpColor: '#f85149'
        });

        // Add volume series
        this.volumeSeries = this.chart.addHistogramSeries({
            color: '#3b82f6',
            priceFormat: {
                type: 'volume'
            },
            priceScaleId: 'volume',
            scaleMargins: {
                top: 0.8,
                bottom: 0
            }
        });

        // Handle resize - remove old listener if exists
        if (this.resizeHandler) {
            window.removeEventListener('resize', this.resizeHandler);
        }
        
        const handleResize = () => {
            if (this.chart && chartContainer) {
                this.chart.applyOptions({
                    width: chartContainer.clientWidth,
                    height: chartContainer.clientHeight
                });
            }
        };
        
        this.resizeHandler = Utils.debounce(handleResize, 250);
        window.addEventListener('resize', this.resizeHandler);

        // Crosshair move handler
        this.chart.subscribeCrosshairMove((param) => {
            if (param.time) {
                const data = param.seriesData.get(this.candleSeries);
                if (data) {
                    this.updateDataInfo(data);
                }
            }
        });
    },

    /**
     * Bind chart events
     */
    bindEvents() {
        // Fullscreen button
        document.getElementById('fullscreenBtn')?.addEventListener('click', () => {
            this.toggleFullscreen();
        });

        // Reset zoom button
        document.getElementById('resetZoomBtn')?.addEventListener('click', () => {
            if (this.chart) {
                this.chart.timeScale().fitContent();
            }
        });

        // Add overlay button
        document.getElementById('addOverlayBtn')?.addEventListener('click', () => {
            this.showAddOverlayDialog();
        });

        // Overlay mode select
        document.getElementById('overlayMode')?.addEventListener('change', (e) => {
            this.overlayMode = e.target.value;
            this.updateOverlayData();
        });
    },

    /**
     * Load K-line data from API
     */
    async loadKlineData(code, period) {
        try {
            // Calculate date range
            const endDate = new Date();
            let startDate = new Date();

            switch (period) {
                case '1m':
                case '5m':
                case '15m':
                case '30m':
                case '60m':
                    startDate.setDate(startDate.getDate() - 7); // 1 week for intraday
                    break;
                case 'day':
                    startDate.setFullYear(startDate.getFullYear() - 1); // 1 year for daily
                    break;
                case 'week':
                case 'month':
                    startDate.setFullYear(startDate.getFullYear() - 3); // 3 years for weekly/monthly
                    break;
            }

            const start = Utils.formatDate(startDate);
            const end = Utils.formatDate(endDate);

            // Fetch data from API
            const data = await Utils.apiRequest(
                `/api/kline/${code}?type=${period}&start=${start}&end=${end}`
            );

            // 如果有错误但有数据，仍然继续（可能是部分数据）
            // 如果完全没有数据，返回空数组但不抛出异常
            if (data.error && (!data.data || data.data.length === 0)) {
                console.warn(`No K-line data for ${code}: ${data.error}`);
                this.klineData = [];
                this.updateChart();
                return this.klineData;
            }

            this.klineData = data.data || [];

            // Update chart
            this.updateChart();

            // Update data info
            this.updateDataSource(data);

            // 自动加载交易标记 (T02)
            await this.loadTradeMarkers(code);

            return this.klineData;
        } catch (error) {
            console.error('Failed to load K-line data:', error);
            // 不再抛出异常，返回空数据让调用方处理
            this.klineData = [];
            return this.klineData;
        }
    },

    /**
     * 加载交易记录 markers 叠加到K线图
     * @param {string} code - 股票代码
     */
    async loadTradeMarkers(code) {
        if (!this.candleSeries) return;

        try {
            const res = await Utils.apiRequest(`/api/trades?code=${encodeURIComponent(code)}`);
            if (res && res.success && res.data && res.data.trades && res.data.trades.length > 0) {
                const trades = res.data.trades;
                const markers = this.formatMarkers(trades);
                // markers 必须按 time 升序
                markers.sort((a, b) => {
                    if (a.time < b.time) return -1;
                    if (a.time > b.time) return 1;
                    return 0;
                });
                this.candleSeries.setMarkers(markers);
                console.log(`KLineManager: ${markers.length} trade markers loaded for ${code}`);
            } else {
                // 无交易记录时清除 markers
                this.candleSeries.setMarkers([]);
            }
        } catch (err) {
            console.warn('KLineManager: Failed to load trade markers:', err);
            this.candleSeries.setMarkers([]);
        }
    },

    /**
     * 将交易记录格式化为 TradingView LC Marker 格式
     * @param {Array} trades - 交易记录列表
     * @returns {Array} LC markers 数组
     */
    formatMarkers(trades) {
        return trades.map(trade => {
            const businessType = trade.business_type || '';
            const isBuy = businessType.includes('买');
            const settleDate = trade.settle_date || '';
            // settle_date 格式: "YYYY-MM-DD" 或 "YYYYMMDD"，统一为 "YYYY-MM-DD"
            let time = settleDate;
            if (settleDate && settleDate.length === 8 && !settleDate.includes('-')) {
                time = `${settleDate.slice(0, 4)}-${settleDate.slice(4, 6)}-${settleDate.slice(6, 8)}`;
            }

            return {
                time: time,
                position: isBuy ? 'belowBar' : 'aboveBar',
                color: isBuy ? '#3fb950' : '#f85149',
                shape: isBuy ? 'arrowUp' : 'arrowDown',
                text: isBuy
                    ? `买 ¥${trade.price || 0} ×${trade.quantity || 0}`
                    : `卖 ¥${trade.price || 0} ×${trade.quantity || 0}`
            };
        });
    },

    /**
     * 添加外部提供的交易标记 (供 TradeRecords 模块调用)
     * @param {Array} markers - 格式化好的 markers 数组
     */
    addTradeMarkers(markers) {
        if (!this.candleSeries || !markers) return;
        markers.sort((a, b) => {
            if (a.time < b.time) return -1;
            if (a.time > b.time) return 1;
            return 0;
        });
        this.candleSeries.setMarkers(markers);
    },

    /**
     * 创建副图面板 (T03 - 独立指标)
     * @param {string} type - 指标类型 (MACD, RSI, KDJ, ATR, WR, CCI, DMI, OBV)
     */
    createSubChart(type) {
        const container = document.getElementById('subChartContainer');
        if (!container) return;

        // 移除同类型的旧副图
        const existing = container.querySelector(`[data-indicator="${type}"]`);
        if (existing) existing.remove();

        // 创建副图 wrapper
        const wrapper = document.createElement('div');
        wrapper.className = 'sub-chart-wrapper';
        wrapper.dataset.indicator = type;
        wrapper.innerHTML = `
            <div class="sub-chart-header">
                <span class="sub-chart-title">${type}</span>
                <button class="sub-chart-close" onclick="KLineManager.removeSubChart('${type}')">✕</button>
            </div>
            <div class="sub-chart-canvas" id="subChart-${type}"></div>
        `;
        container.appendChild(wrapper);

        const chartDiv = wrapper.querySelector('.sub-chart-canvas');

        // 创建独立的 LC Chart
        const subChart = LightweightCharts.createChart(chartDiv, {
            width: chartDiv.clientWidth,
            height: chartDiv.clientHeight || 200,
            layout: {
                background: { color: '#0d1117' },
                textColor: '#8b949e',
                fontSize: 11
            },
            grid: {
                vertLines: { color: 'rgba(59, 130, 246, 0.08)' },
                horzLines: { color: 'rgba(59, 130, 246, 0.08)' }
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal
            },
            rightPriceScale: {
                borderColor: 'rgba(59, 130, 246, 0.15)'
            },
            timeScale: {
                borderColor: 'rgba(59, 130, 246, 0.15)',
                visible: true
            }
        });

        // 注册到同步管理器
        if (typeof CanvasSyncManager !== 'undefined') {
            CanvasSyncManager.addChart(subChart);
            if (this.chart) {
                CanvasSyncManager.addChart(this.chart);
            }
        }

        // 计算并渲染指标数据
        this._renderSubChartIndicator(subChart, type);

        // 存储引用
        if (!this._subCharts) this._subCharts = {};
        this._subCharts[type] = subChart;

        // 处理 resize
        const resizeObserver = new ResizeObserver(() => {
            subChart.applyOptions({
                width: chartDiv.clientWidth,
                height: chartDiv.clientHeight
            });
        });
        resizeObserver.observe(chartDiv);

        console.log(`KLineManager: sub-chart ${type} created`);
    },

    /**
     * 移除副图面板
     * @param {string} type - 指标类型
     */
    removeSubChart(type) {
        const container = document.getElementById('subChartContainer');
        if (!container) return;

        const wrapper = container.querySelector(`[data-indicator="${type}"]`);
        if (wrapper) wrapper.remove();

        if (this._subCharts && this._subCharts[type]) {
            if (typeof CanvasSyncManager !== 'undefined') {
                CanvasSyncManager.removeChart(this._subCharts[type]);
            }
            this._subCharts[type].remove();
            delete this._subCharts[type];
        }

        console.log(`KLineManager: sub-chart ${type} removed`);
    },

    /**
     * 渲染副图指标数据
     * @param {Object} chart - LC Chart 实例
     * @param {string} type - 指标类型
     * @private
     */
    _renderSubChartIndicator(chart, type) {
        if (!this.klineData || this.klineData.length === 0) return;

        // 将 klineData 转换为标准格式
        const formattedData = this.klineData.map(item => ({
            time: this.formatTime(item.time_key),
            open: item.open,
            high: item.high,
            low: item.low,
            close: item.close,
            volume: item.volume
        }));

        // 从 IndicatorRegistry 获取指标定义
        if (typeof IndicatorRegistry === 'undefined') return;
        const def = IndicatorRegistry.get(type);
        if (!def) return;

        const result = IndicatorRegistry.calculate(type, formattedData);

        if (type === 'MACD' && result.histogram) {
            // MACD 特殊渲染: 柱状图 + 两条线
            const histogramSeries = chart.addHistogramSeries({
                priceScaleId: 'histogram',
                scaleMargins: { top: 0.6, bottom: 0 }
            });
            histogramSeries.setData(result.histogram);

            const difSeries = chart.addLineSeries({
                color: '#3b82f6',
                lineWidth: 1,
                priceScaleId: 'lines',
                scaleMargins: { top: 0, bottom: 0.5 }
            });
            difSeries.setData(result.dif);

            const deaSeries = chart.addLineSeries({
                color: '#f97316',
                lineWidth: 1,
                priceScaleId: 'lines'
            });
            deaSeries.setData(result.dea);
        } else if (type === 'KDJ' && result.k) {
            // KDJ 三条线
            const kSeries = chart.addLineSeries({ color: '#3b82f6', lineWidth: 1 });
            kSeries.setData(result.k);
            const dSeries = chart.addLineSeries({ color: '#f97316', lineWidth: 1 });
            dSeries.setData(result.d);
            const jSeries = chart.addLineSeries({ color: '#a78bfa', lineWidth: 1 });
            jSeries.setData(result.j);
        } else if (type === 'DMI' && result.pdi) {
            const pdiSeries = chart.addLineSeries({ color: '#3fb950', lineWidth: 1 });
            pdiSeries.setData(result.pdi);
            const mdiSeries = chart.addLineSeries({ color: '#f85149', lineWidth: 1 });
            mdiSeries.setData(result.mdi);
            const adxSeries = chart.addLineSeries({ color: '#3b82f6', lineWidth: 1 });
            adxSeries.setData(result.adx);
        } else if (type === 'BIAS' && typeof result === 'object' && !Array.isArray(result)) {
            const colors = ['#3b82f6', '#f97316', '#a78bfa'];
            Object.keys(result).forEach((key, idx) => {
                const series = chart.addLineSeries({
                    color: colors[idx % colors.length],
                    lineWidth: 1
                });
                series.setData(result[key]);
            });
        } else if (Array.isArray(result) && result.length > 0) {
            // 单线指标 (RSI, ATR, WR, CCI, OBV)
            const series = chart.addLineSeries({
                color: '#3b82f6',
                lineWidth: 1
            });
            series.setData(result);
        }

        chart.timeScale().fitContent();
    },

    /**
     * 添加叠加指标到主图 (T03 - 叠加类指标)
     * @param {string} id - 指标ID (MA, EMA, BOLL, SAR, VWAP)
     * @param {Object} params - 指标参数
     */
    addIndicator(id, params = {}) {
        if (!this.chart || !this.klineData || this.klineData.length === 0) return;
        if (typeof IndicatorRegistry === 'undefined') return;

        const def = IndicatorRegistry.get(id);
        if (!def || def.type !== 'overlay') return;

        const formattedData = this.klineData.map(item => ({
            time: this.formatTime(item.time_key),
            open: item.open,
            high: item.high,
            low: item.low,
            close: item.close,
            volume: item.volume
        }));

        const result = IndicatorRegistry.calculate(id, formattedData, params);

        if (id === 'BOLL' && result.upper) {
            // 布林带: 上下轨 + 中轨
            this._addOverlaySeries('BOLL_upper', result.upper, '#f97316', 1);
            this._addOverlaySeries('BOLL_middle', result.middle, '#a78bfa', 1);
            this._addOverlaySeries('BOLL_lower', result.lower, '#f97316', 1);
        } else if (Array.isArray(result) && result.length > 0) {
            // 单线叠加指标 (MA, EMA, SAR, VWAP)
            const colorMap = {
                'MA': '#f59e0b',
                'EMA': '#3b82f6',
                'SAR': '#a78bfa',
                'VWAP': '#06b6d4'
            };
            const key = `${id}_${params.period || 'default'}`;
            this._addOverlaySeries(key, result, colorMap[id] || '#3b82f6', 1);
        }
    },

    /**
     * 移除叠加指标
     * @param {string} id - 指标ID
     * @param {Object} params - 指标参数
     */
    removeIndicator(id, params = {}) {
        if (!this.chart) return;

        if (id === 'BOLL') {
            ['BOLL_upper', 'BOLL_middle', 'BOLL_lower'].forEach(key => {
                if (this._overlaySeries && this._overlaySeries[key]) {
                    this.chart.removeSeries(this._overlaySeries[key]);
                    delete this._overlaySeries[key];
                }
            });
        } else {
            const key = `${id}_${params.period || 'default'}`;
            if (this._overlaySeries && this._overlaySeries[key]) {
                this.chart.removeSeries(this._overlaySeries[key]);
                delete this._overlaySeries[key];
            }
        }
    },

    /**
     * 内部方法: 添加叠加线系列
     * @private
     */
    _addOverlaySeries(key, data, color, lineWidth) {
        if (!this._overlaySeries) this._overlaySeries = {};

        // 移除已有的同 key 系列
        if (this._overlaySeries[key]) {
            this.chart.removeSeries(this._overlaySeries[key]);
        }

        const series = this.chart.addLineSeries({
            color: color,
            lineWidth: lineWidth,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false
        });
        series.setData(data);
        this._overlaySeries[key] = series;
    },

    /**
     * Update chart with new data
     */
    updateChart() {
        if (!this.chart || !this.klineData.length) return;

        // Format data for chart
        const candleData = this.klineData.map(item => ({
            time: this.formatTime(item.time_key),
            open: item.open,
            high: item.high,
            low: item.low,
            close: item.close
        }));

        const volumeData = this.klineData.map(item => ({
            time: this.formatTime(item.time_key),
            value: item.volume,
            color: item.close >= item.open ? 'rgba(248, 81, 73, 0.5)' : 'rgba(63, 185, 80, 0.5)'
        }));

        // Set data
        this.candleSeries.setData(candleData);
        this.volumeSeries.setData(volumeData);

        // Fit content
        this.chart.timeScale().fitContent();

        // Update data count
        document.getElementById('dataCount').textContent = `数据: ${this.klineData.length}条`;
    },

    /**
     * Add MA overlay to chart
     */
    addMAOverlay(maData, period, color) {
        if (!this.chart) return;

        // Remove existing MA series for this period
        if (this.maSeries[`MA${period}`]) {
            this.chart.removeSeries(this.maSeries[`MA${period}`]);
        }

        // Create new MA series
        const series = this.chart.addLineSeries({
            color: color,
            lineWidth: 1,
            priceLineVisible: false,
            lastValueVisible: false,
            crosshairMarkerVisible: false
        });

        // Format data
        const formattedData = maData.map(item => ({
            time: this.formatTime(item.time_key),
            value: item.value
        })).filter(item => item.value !== null && item.value !== undefined);

        series.setData(formattedData);
        this.maSeries[`MA${period}`] = series;
    },

    /**
     * Remove MA overlay
     */
    removeMAOverlay(period) {
        if (this.maSeries[`MA${period}`]) {
            this.chart.removeSeries(this.maSeries[`MA${period}`]);
            delete this.maSeries[`MA${period}`];
        }
    },

    /**
     * Show dialog to add overlay stock
     */
    showAddOverlayDialog() {
        const code = prompt('请输入要叠加的股票代码 (如 SZ.002594):');
        if (!code) return;

        const name = prompt('请输入股票名称 (如 比亚迪):') || code;
        this.addOverlayStock(code, name);
    },

    /**
     * Add overlay stock to chart
     */
    async addOverlayStock(code, name) {
        // Check if already exists
        if (this.overlayStocks.find(s => s.code === code)) {
            Utils.showToast('该股票已在叠加列表中', 'warning');
            return;
        }

        // Get color for this overlay
        const colorIndex = this.overlayStocks.length % this.overlayColors.length;
        const color = this.overlayColors[colorIndex];

        try {
            Utils.showLoading('加载叠加数据...');

            // Load data for overlay stock
            const period = document.querySelector('.period-btn.active')?.dataset.period || 'day';
            const endDate = new Date();
            let startDate = new Date();

            switch (period) {
                case '1m': case '5m': case '15m': case '30m': case '60m':
                    startDate.setDate(startDate.getDate() - 7);
                    break;
                case 'day':
                    startDate.setFullYear(startDate.getFullYear() - 1);
                    break;
                case 'week': case 'month':
                    startDate.setFullYear(startDate.getFullYear() - 3);
                    break;
            }

            const start = Utils.formatDate(startDate);
            const end = Utils.formatDate(endDate);

            const data = await Utils.apiRequest(
                `/api/kline/${code}?type=${period}&start=${start}&end=${end}`
            );

            if (data.error) throw new Error(data.error);

            const overlayData = data.data || [];

            // Create line series for overlay
            const series = this.chart.addLineSeries({
                color: color,
                lineWidth: 2,
                priceLineVisible: false,
                lastValueVisible: true,
                priceScaleId: code, // Use separate price scale
                title: name
            });

            // Format and set data based on overlay mode
            const formattedData = this.formatOverlayData(overlayData);
            series.setData(formattedData);

            // Store overlay info
            this.overlayStocks.push({
                code,
                name,
                series,
                data: overlayData,
                color
            });

            // Update overlay controls UI
            this.updateOverlayControls();

            Utils.showToast(`已添加 ${name} 到叠加图`, 'success');
        } catch (error) {
            console.error('Failed to add overlay:', error);
            Utils.showToast(`添加叠加失败: ${error.message}`, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    /**
     * Format overlay data based on mode
     */
    formatOverlayData(data) {
        if (!data || data.length === 0) return [];

        switch (this.overlayMode) {
            case 'normalized':
                // Normalize to 0-100 range
                const minPrice = Math.min(...data.map(d => d.low));
                const maxPrice = Math.max(...data.map(d => d.high));
                const range = maxPrice - minPrice || 1;
                return data.map(item => ({
                    time: this.formatTime(item.time_key),
                    value: ((item.close - minPrice) / range) * 100
                }));

            case 'percent':
                // Show as percentage change from first point
                const firstClose = data[0].close;
                return data.map(item => ({
                    time: this.formatTime(item.time_key),
                    value: ((item.close - firstClose) / firstClose) * 100
                }));

            case 'absolute':
            default:
                return data.map(item => ({
                    time: this.formatTime(item.time_key),
                    value: item.close
                }));
        }
    },

    /**
     * Update overlay data when mode changes
     */
    updateOverlayData() {
        this.overlayStocks.forEach(overlay => {
            const formattedData = this.formatOverlayData(overlay.data);
            overlay.series.setData(formattedData);
        });
    },

    /**
     * Remove overlay stock
     */
    removeOverlayStock(code) {
        const index = this.overlayStocks.findIndex(s => s.code === code);
        if (index === -1) return;

        const overlay = this.overlayStocks[index];

        // Remove series from chart
        if (overlay.series) {
            this.chart.removeSeries(overlay.series);
        }

        // Remove from array
        this.overlayStocks.splice(index, 1);

        // Update UI
        this.updateOverlayControls();
        Utils.showToast(`已移除 ${overlay.name}`, 'info');
    },

    /**
     * Update overlay controls UI
     */
    updateOverlayControls() {
        const container = document.getElementById('overlayChips');
        const controls = document.getElementById('overlayControls');

        if (!container || !controls) return;

        if (this.overlayStocks.length === 0) {
            controls.style.display = 'none';
            return;
        }

        controls.style.display = 'flex';

        container.innerHTML = this.overlayStocks.map(overlay => `
            <span class="overlay-chip" style="border-left:3px solid ${overlay.color};">
                ${overlay.name}
                <button class="overlay-remove" onclick="KLineManager.removeOverlayStock('${overlay.code}')">×</button>
            </span>
        `).join('');
    },

    /**
     * Format time string for chart
     */
    formatTime(timeStr) {
        if (!timeStr) return '';

        // Handle different time formats
        if (typeof timeStr === 'number') {
            return timeStr;
        }

        // Try to parse date string
        const date = new Date(timeStr);
        if (isNaN(date.getTime())) {
            return timeStr;
        }

        // Return as YYYY-MM-DD for daily data
        return Utils.formatDate(date);
    },

    /**
     * Update data info display
     */
    updateDataInfo(data) {
        // This will be called when crosshair moves
        // Can be used to update price/volume display
    },

    /**
     * Update data source info
     */
    updateDataSource(data) {
        document.getElementById('dataSource').textContent = `来源: ${data.source || '-'}`;
        document.getElementById('lastUpdate').textContent = `更新: ${new Date().toLocaleTimeString('zh-CN')}`;
    },

    /**
     * Toggle fullscreen mode
     */
    toggleFullscreen() {
        const chartContainer = document.getElementById('klineChart');
        if (!chartContainer) return;

        if (!document.fullscreenElement) {
            chartContainer.requestFullscreen().catch(err => {
                console.error('Failed to enter fullscreen:', err);
            });
        } else {
            document.exitFullscreen();
        }
    },

    /**
     * Update chart with latest data point
     */
    updateLastCandle(candle) {
        if (!this.candleSeries || !candle) return;

        this.candleSeries.update({
            time: this.formatTime(candle.time_key),
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close
        });

        if (this.volumeSeries) {
            this.volumeSeries.update({
                time: this.formatTime(candle.time_key),
                value: candle.volume,
                color: candle.close >= candle.open ? 'rgba(248, 81, 73, 0.5)' : 'rgba(63, 185, 80, 0.5)'
            });
        }
    },

    /**
     * Destroy chart
     */
    destroy() {
        // Remove all overlay series
        this.overlayStocks.forEach(overlay => {
            if (overlay.series) {
                this.chart.removeSeries(overlay.series);
            }
        });
        this.overlayStocks = [];

        if (this.chart) {
            this.chart.remove();
            this.chart = null;
        }
        this.candleSeries = null;
        this.volumeSeries = null;
        this.maSeries = {};
        this.klineData = [];
        this.isInitialized = false;
    }
};