/**
 * 回测组件 - backtest.js
 * 负责运行回测和展示结果
 */

const BacktestManager = {
    equityChart: null,
    currentResults: null,
    isInitialized: false,

    /**
     * Initialize backtest component
     */
    init() {
        if (this.isInitialized) return;

        this.bindEvents();
        this.setDefaultDates();
        this.isInitialized = true;
    },

    /**
     * Bind events
     */
    bindEvents() {
        // Run backtest button
        document.getElementById('runBacktestBtn')?.addEventListener('click', () => {
            this.runBacktest();
        });

        // Strategy change
        document.getElementById('btStrategy')?.addEventListener('change', (e) => {
            this.updateStrategyUI(e.target.value);
        });
    },

    /**
     * Set default dates
     */
    setDefaultDates() {
        const endDate = new Date();
        const startDate = new Date();
        startDate.setFullYear(startDate.getFullYear() - 1);

        document.getElementById('btStartDate').value = Utils.formatDate(startDate);
        document.getElementById('btEndDate').value = Utils.formatDate(endDate);
    },

    /**
     * Update strategy UI based on selection
     */
    updateStrategyUI(strategy) {
        const fastPeriod = document.getElementById('btFastPeriod');
        const slowPeriod = document.getElementById('btSlowPeriod');
        const maType = document.getElementById('btMaType');

        switch (strategy) {
            case 'ma_cross':
                fastPeriod.parentElement.style.display = 'block';
                slowPeriod.parentElement.style.display = 'block';
                maType.parentElement.style.display = 'block';
                break;

            case 'multi_ma':
                fastPeriod.parentElement.style.display = 'none';
                slowPeriod.parentElement.style.display = 'none';
                maType.parentElement.style.display = 'block';
                break;

            default:
                break;
        }
    },

    /**
     * Run backtest
     */
    async runBacktest() {
        // Get form values
        const code = document.getElementById('btStockCode').value.trim();
        const strategy = document.getElementById('btStrategy').value;
        const fastPeriod = parseInt(document.getElementById('btFastPeriod').value);
        const slowPeriod = parseInt(document.getElementById('btSlowPeriod').value);
        const maType = document.getElementById('btMaType').value;
        const klineType = document.getElementById('btKlineType').value;
        const startDate = document.getElementById('btStartDate').value;
        const endDate = document.getElementById('btEndDate').value;
        const capital = parseFloat(document.getElementById('btCapital').value);

        // Validate inputs
        if (!code) {
            Utils.showToast('请输入股票代码', 'error');
            return;
        }

        if (!startDate || !endDate) {
            Utils.showToast('请选择日期范围', 'error');
            return;
        }

        if (fastPeriod >= slowPeriod) {
            Utils.showToast('快线周期必须小于慢线周期', 'error');
            return;
        }

        // Show progress
        const progressDiv = document.getElementById('backtestProgress');
        const resultsDiv = document.getElementById('backtestResults');
        const progressFill = document.getElementById('progressFill');
        const progressText = document.getElementById('progressText');

        progressDiv.style.display = 'flex';
        resultsDiv.style.display = 'none';
        progressFill.style.width = '0%';
        progressText.textContent = '0%';

        Utils.showLoading('正在运行回测...');

        try {
            // Build API URL
            let url = `/api/backtest/${code}?strategy=${strategy}&type=${klineType}`;
            url += `&fast=${fastPeriod}&slow=${slowPeriod}&ma_type=${maType}`;
            url += `&start=${startDate}&end=${endDate}`;

            // Run backtest
            const data = await Utils.apiRequest(url);

            if (data.error) {
                throw new Error(data.error);
            }

            // Update results
            this.currentResults = data;
            this.updateResults(data);

            Utils.showToast('回测完成', 'success');

        } catch (error) {
            console.error('Backtest failed:', error);
            Utils.showToast(`回测失败: ${error.message}`, 'error');
            progressDiv.style.display = 'none';
        } finally {
            Utils.hideLoading();
        }
    },

    /**
     * Update backtest results display
     */
 updateResults(data) {
        if (!data) return;

        // Hide progress, show results
        document.getElementById('backtestProgress').style.display = 'none';
        document.getElementById('backtestResults').style.display = 'block';

        // Update metrics
        this.updateMetric('resultReturn', data.total_return, true);
        this.updateMetric('resultWinRate', data.win_rate, true);
        this.updateMetric('resultDrawdown', data.max_drawdown, true);
        this.updateMetric('resultSharpe', data.sharpe_ratio, false);
        this.updateMetric('resultTrades', data.total_trades, false);
        this.updateMetric('resultWinTrades', data.win_trades, false);

        // Update equity curve
        if (data.equity_curve) {
            this.renderEquityCurve(data.equity_curve);
        }

        // Update trade history
        if (data.trades) {
            this.renderTradeHistory(data.trades);
        }

        // Store results
        this.currentResults = data;
    },

    /**
     * Update metric display
     */
    updateMetric(elementId, value, isPercent) {
        const element = document.getElementById(elementId);
        if (!element) return;

        if (value === null || value === undefined) {
            element.textContent = '-';
            element.className = 'result-value';
            return;
        }

        if (isPercent) {
            element.textContent = (value * 100).toFixed(2) + '%';
            element.className = 'result-value ' + (value >= 0 ? 'positive' : 'negative');
        } else {
            element.textContent = typeof value === 'number' ? value.toFixed(2) : value;
            element.className = 'result-value';
        }
    },

    /**
     * Render equity curve chart
     */
    renderEquityCurve(equityData) {
        const canvas = document.getElementById('equityCurveChart');
        if (!canvas) return;

        // Destroy existing chart
        if (this.equityChart) {
            this.equityChart.destroy();
        }

        // Prepare data
        const labels = equityData.map(item => item.date || item.time || '');
        const values = equityData.map(item => item.equity || item.value || 0);

        // Create chart
        this.equityChart = new Chart(canvas, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: '权益曲线',
                    data: values,
                    borderColor: '#3b82f6',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.1,
                    pointRadius: 0,
                    pointHoverRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false,
                        callbacks: {
                            label: function(context) {
                                return '¥' + context.parsed.y.toFixed(2);
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        grid: {
                            color: 'rgba(59, 130, 246, 0.1)'
                        },
                        ticks: {
                            color: '#8b949e',
                            maxTicksLimit: 10
                        }
                    },
                    y: {
                        grid: {
                            color: 'rgba(59, 130, 246, 0.1)'
                        },
                        ticks: {
                            color: '#8b949e',
                            callback: function(value) {
                                return '¥' + value.toLocaleString();
                            }
                        }
                    }
                },
                interaction: {
                    mode: 'nearest',
                    axis: 'x',
                    intersect: false
                }
            }
        });
    },

    /**
     * Render trade history table
     */
    renderTradeHistory(trades) {
        const tbody = document.getElementById('tradeTableBody');
        if (!tbody) return;

        tbody.innerHTML = '';

        if (!trades || trades.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align: center; color: var(--text-muted);">
                        暂无交易记录
                    </td>
                </tr>
            `;
            return;
        }

        trades.forEach(trade => {
            const row = document.createElement('tr');
            const pnlClass = trade.pnl >= 0 ? 'positive' : 'negative';

            row.innerHTML = `
                <td>${trade.time || '-'}</td>
                <td>${trade.type || '-'}</td>
                <td>¥${(trade.price || 0).toFixed(2)}</td>
                <td>${trade.quantity || 0}</td>
                <td>¥${(trade.amount || 0).toFixed(2)}</td>
                <td class="${pnlClass}">¥${(trade.pnl || 0).toFixed(2)}</td>
            `;

            tbody.appendChild(row);
        });
    },

    /**
     * Export backtest results
     */
    exportResults() {
        if (!this.currentResults) {
            Utils.showToast('没有可导出的结果', 'warning');
            return;
        }

        const dataStr = JSON.stringify(this.currentResults, null, 2);
        const blob = new Blob([dataStr], { type: 'application/json' });
        const url = URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = `backtest_${AppState.currentStock}_${Utils.formatDate(new Date())}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        Utils.showToast('结果已导出', 'success');
    },

    /**
     * Clear results
     */
    clearResults() {
        document.getElementById('backtestResults').style.display = 'none';
        document.getElementById('backtestProgress').style.display = 'none';

        if (this.equityChart) {
            this.equityChart.destroy();
            this.equityChart = null;
        }

        this.currentResults = null;
    },

    /**
     * Destroy component
     */
    destroy() {
        if (this.equityChart) {
            this.equityChart.destroy();
            this.equityChart = null;
        }
        this.currentResults = null;
        this.isInitialized = false;
    }
};