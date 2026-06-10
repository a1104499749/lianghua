/**
 * 仪表盘组件 - dashboard.js
 * 负责显示市场概览、持仓监控、预警和回测统计
 */

const DashboardManager = {
    recentAlerts: [],
    backtestHistory: [],
    isInitialized: false,

    /**
     * Initialize dashboard
     */
    init() {
        if (this.isInitialized) return;

        this.bindEvents();
        this.loadData();
        this.isInitialized = true;
    },

    /**
     * Bind events
     */
    bindEvents() {
        // Watchlist item click
        document.querySelectorAll('.watchlist-item').forEach(item => {
            item.addEventListener('click', () => {
                const code = item.dataset.code;
                if (code) {
                    NavigationManager.showPage('kline');
                    StockSelector.loadStock(code);
                }
            });
        });
    },

    /**
     * Load dashboard data
     */
    async loadData() {
        try {
            // Load data in parallel
            await Promise.all([
                this.loadMarketOverview(),
                this.loadWatchlistData(),
                this.loadBacktestSummary()
            ]);
        } catch (error) {
            console.error('Failed to load dashboard data:', error);
        }
    },

    /**
     * Load market overview
     */
    async loadMarketOverview() {
        // Since we don't have a market index API, we'll show placeholder data
        // In a real application, you would fetch this from a market data API
        const marketData = {
            'SH': { name: '上证指数', value: 3200.50, change: 0.015 },
            'SZ': { name: '深证成指', value: 10500.80, change: -0.008 },
            'CY': { name: '创业板指', value: 2100.30, change: 0.025 }
        };

        // Update UI
        document.getElementById('shIndex').textContent = marketData.SH.value.toFixed(2);
        document.getElementById('shChange').textContent = (marketData.SH.change * 100).toFixed(2) + '%';
        document.getElementById('shChange').className = 'market-change ' + (marketData.SH.change >= 0 ? 'up' : 'down');

        document.getElementById('szIndex').textContent = marketData.SZ.value.toFixed(2);
        document.getElementById('szChange').textContent = (marketData.SZ.change * 100).toFixed(2) + '%';
        document.getElementById('szChange').className = 'market-change ' + (marketData.SZ.change >= 0 ? 'up' : 'down');

        document.getElementById('cyIndex').textContent = marketData.CY.value.toFixed(2);
        document.getElementById('cyChange').textContent = (marketData.CY.change * 100).toFixed(2) + '%';
        document.getElementById('cyChange').className = 'market-change ' + (marketData.CY.change >= 0 ? 'up' : 'down');
    },

    /**
     * Load watchlist data
     */
    async loadWatchlistData() {
        const codes = ['SH.601138', 'SZ.002594', 'SZ.300059', 'SH.600905'];

        for (const code of codes) {
            try {
                // Get latest K-line data
                const data = await Utils.apiRequest(`/api/kline/${code}?type=day`);

                if (data.data && data.data.length > 0) {
                    const latest = data.data[data.data.length - 1];
                    const previous = data.data.length > 1 ? data.data[data.data.length - 2] : latest;

                    const price = latest.close;
                    const change = (latest.close - previous.close) / previous.close;

                    // Update UI
                    const priceElement = document.getElementById(`price-${code}`);
                    const changeElement = document.getElementById(`change-${code}`);

                    if (priceElement) {
                        priceElement.textContent = price.toFixed(2);
                    }

                    if (changeElement) {
                        changeElement.textContent = (change * 100).toFixed(2) + '%';
                        changeElement.className = 'watchlist-change ' + (change >= 0 ? 'up' : 'down');
                    }
                }
            } catch (error) {
                console.error(`Failed to load data for ${code}:`, error);
            }
        }
    },

    /**
     * Load backtest summary
     */
    async loadBacktestSummary() {
        try {
            const data = await Utils.apiRequest('/api/backtest_results');

            if (data.results && data.results.length > 0) {
                this.backtestHistory = data.results;
                this.updateBacktestSummary();
            }
        } catch (error) {
            console.error('Failed to load backtest results:', error);
        }
    },

    /**
     * Update backtest summary
     */
    updateBacktestSummary() {
        const totalBacktests = this.backtestHistory.length;
        const avgReturn = this.backtestHistory.reduce((sum, r) => sum + (r.total_return || 0), 0) / totalBacktests;
        const bestResult = this.backtestHistory.reduce((best, r) => 
            (r.total_return || 0) > (best.total_return || 0) ? r : best, this.backtestHistory[0]);

        document.getElementById('totalBacktests').textContent = totalBacktests;
        document.getElementById('avgReturn').textContent = (avgReturn * 100).toFixed(2) + '%';
        document.getElementById('bestStrategy').textContent = bestResult?.strategy || '-';
    },

    /**
     * Add recent alert
     */
    addRecentAlert(alertData) {
        const alert = {
            id: Date.now().toString(),
            code: alertData.code || '-',
            rule_name: alertData.rule_name || '未知规则',
            trigger_time: alertData.trigger_time || new Date().toISOString()
        };

        this.recentAlerts.unshift(alert);

        // Keep only last 10 alerts
        if (this.recentAlerts.length > 10) {
            this.recentAlerts = this.recentAlerts.slice(0, 10);
        }

        this.renderRecentAlerts();
    },

    /**
     * Render recent alerts
     */
    renderRecentAlerts() {
        const container = document.getElementById('recentAlerts');
        if (!container) return;

        if (this.recentAlerts.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">🔕</span>
                    <p>暂无预警</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.recentAlerts.map(alert => `
            <div class="alert-item">
                <div class="alert-item-info">
                    <div class="alert-item-title">${alert.rule_name}</div>
                    <div class="alert-item-code">${alert.code}</div>
                </div>
                <div class="alert-item-time">${this.formatTime(alert.trigger_time)}</div>
            </div>
        `).join('');
    },

    /**
     * Format time
     */
    formatTime(dateStr) {
        if (!dateStr) return '-';
        const date = new Date(dateStr);
        return date.toLocaleString('zh-CN', {
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
    },

    /**
     * Update stock price in watchlist
     */
    updateStockPrice(code, price, change) {
        const priceElement = document.getElementById(`price-${code}`);
        const changeElement = document.getElementById(`change-${code}`);

        if (priceElement) {
            priceElement.textContent = price.toFixed(2);
        }

        if (changeElement) {
            changeElement.textContent = (change * 100).toFixed(2) + '%';
            changeElement.className = 'watchlist-change ' + (change >= 0 ? 'up' : 'down');
        }
    },

    /**
     * Destroy component
     */
    destroy() {
        this.recentAlerts = [];
        this.backtestHistory = [];
        this.isInitialized = false;
    }
};