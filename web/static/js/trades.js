/**
 * 交易记录模块
 * 管理真实交易记录的展示和交互
 */

const TradeRecords = {
    // 数据缓存
    trades: [],
    summary: null,
    currentFilter: {
        code: null,
        type: null,
        startDate: null,
        endDate: null
    },
    currentPage: 1,
    pageSize: 50,

    /**
     * 初始化
     */
    init() {
        this.bindEvents();
        this.loadSummary();
        this.loadTrades();
    },

    /**
     * 绑定事件
     */
    bindEvents() {
        // 刷新按钮
        const refreshBtn = document.getElementById('refreshTradesBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.refresh());
        }

        // 同步按钮
        const syncBtn = document.getElementById('syncTradesBtn');
        if (syncBtn) {
            syncBtn.addEventListener('click', () => this.syncFromJson());
        }

        // 筛选按钮
        const filterBtn = document.getElementById('filterTradesBtn');
        if (filterBtn) {
            filterBtn.addEventListener('click', () => this.applyFilter());
        }

        // 筛选类型变化
        const filterType = document.getElementById('tradeFilterType');
        if (filterType) {
            filterType.addEventListener('change', () => this.applyFilter());
        }
    },

    /**
     * 刷新数据
     */
    refresh() {
        this.loadSummary();
        this.loadTrades();
    },

    /**
     * 加载交易摘要
     */
    async loadSummary() {
        try {
            const response = await fetch('/api/trades/summary');
            const result = await response.json();

            if (result.success) {
                this.summary = result.data;
                this.renderSummary();
            }
        } catch (error) {
            console.error('加载交易摘要失败:', error);
        }
    },

    /**
     * 渲染摘要
     */
    renderSummary() {
        if (!this.summary) return;

        // 总交易笔数
        const totalCount = document.getElementById('totalTradeCount');
        if (totalCount) {
            totalCount.textContent = this.summary.total_count || 0;
        }

        // 买入/卖出笔数
        let buyCount = 0, sellCount = 0;
        this.summary.by_type.forEach(item => {
            if (item.type && item.type.includes('买') && !item.type.includes('卖')) {
                buyCount += item.count;
            } else if (item.type && item.type.includes('卖')) {
                sellCount += item.count;
            }
        });

        const buyCountEl = document.getElementById('buyTradeCount');
        if (buyCountEl) buyCountEl.textContent = buyCount;

        const sellCountEl = document.getElementById('sellTradeCount');
        if (sellCountEl) sellCountEl.textContent = sellCount;

        // 日期范围
        const dateRange = document.getElementById('tradeDateRange');
        if (dateRange && this.summary.date_range) {
            const start = this.summary.date_range.start;
            const end = this.summary.date_range.end;
            if (start && end) {
                dateRange.textContent = `${this.formatDate(start)} ~ ${this.formatDate(end)}`;
            }
        }

        // 按股票统计表格
        this.renderByStockTable();
    },

    /**
     * 渲染按股票统计表格
     */
    renderByStockTable() {
        const tbody = document.getElementById('tradesByStockBody');
        if (!tbody || !this.summary) return;

        tbody.innerHTML = '';

        this.summary.by_stock.forEach(stock => {
            const netAmount = (stock.sell_amount || 0) - (stock.buy_amount || 0);
            const row = document.createElement('tr');
            row.innerHTML = `
                <td class="stock-code">${stock.code}</td>
                <td>${stock.name}</td>
                <td>${stock.count}</td>
                <td class="text-red">${this.formatMoney(stock.buy_amount)}</td>
                <td class="text-green">${this.formatMoney(stock.sell_amount)}</td>
                <td class="${netAmount >= 0 ? 'text-green' : 'text-red'}">${this.formatMoney(netAmount)}</td>
                <td>
                    <button class="btn btn-xs btn-outline" onclick="TradeRecords.filterByStock('${stock.code}')">
                        查看明细
                    </button>
                    <button class="btn btn-xs btn-outline" onclick="TradeRecords.viewKline('${stock.code}')">
                        K线叠加
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });
    },

    /**
     * 加载交易记录
     */
    async loadTrades(code = null) {
        try {
            let url = '/api/trades?limit=1000';
            if (code) {
                url += `&code=${code}`;
            }
            if (this.currentFilter.startDate) {
                url += `&start_date=${this.currentFilter.startDate.replace(/-/g, '')}`;
            }
            if (this.currentFilter.endDate) {
                url += `&end_date=${this.currentFilter.endDate.replace(/-/g, '')}`;
            }

            const response = await fetch(url);
            const result = await response.json();

            if (result.success) {
                this.trades = result.data.trades;
                this.renderTradesList();
            }
        } catch (error) {
            console.error('加载交易记录失败:', error);
        }
    },

    /**
     * 渲染交易记录列表
     */
    renderTradesList() {
        const tbody = document.getElementById('tradesDetailBody');
        if (!tbody) return;

        tbody.innerHTML = '';

        let filteredTrades = this.trades;

        // 应用类型筛选
        if (this.currentFilter.type) {
            filteredTrades = filteredTrades.filter(trade => {
                const type = trade.business_type || '';
                if (this.currentFilter.type === 'buy') {
                    return type.includes('买') && !type.includes('卖');
                } else if (this.currentFilter.type === 'sell') {
                    return type.includes('卖');
                } else {
                    return !type.includes('买') && !type.includes('卖');
                }
            });
        }

        // 分页
        const startIdx = (this.currentPage - 1) * this.pageSize;
        const pageTrades = filteredTrades.slice(startIdx, startIdx + this.pageSize);

        pageTrades.forEach(trade => {
            const row = document.createElement('tr');
            const isBuy = trade.business_type && trade.business_type.includes('买') && !trade.business_type.includes('卖');
            const isSell = trade.business_type && trade.business_type.includes('卖');

            row.innerHTML = `
                <td>${this.formatDate(trade.settle_date)}</td>
                <td class="${isBuy ? 'text-red' : isSell ? 'text-green' : ''}">${trade.business_type || '-'}</td>
                <td class="stock-code clickable" onclick="TradeRecords.filterByStock('${trade.code}')">${trade.code || '-'}</td>
                <td>${trade.name || '-'}</td>
                <td>${trade.price ? trade.price.toFixed(2) : '-'}</td>
                <td>${trade.quantity || '-'}</td>
                <td>${trade.amount ? this.formatMoney(trade.amount) : '-'}</td>
                <td>${trade.commission ? trade.commission.toFixed(2) : '-'}</td>
                <td class="text-muted">${trade.source_pdf || '-'}</td>
            `;
            tbody.appendChild(row);
        });

        // 渲染分页
        this.renderPagination(filteredTrades.length);

        // 更新标题
        const title = document.getElementById('tradesListTitle');
        if (title) {
            title.textContent = this.currentFilter.code ? `（${this.currentFilter.code}）` : '（全部）';
        }
    },

    /**
     * 渲染分页
     */
    renderPagination(total) {
        const container = document.getElementById('tradesPagination');
        if (!container) return;

        const totalPages = Math.ceil(total / this.pageSize);
        if (totalPages <= 1) {
            container.innerHTML = '';
            return;
        }

        let html = '<div class="pagination-controls">';
        html += `<span class="pagination-info">共 ${total} 条，第 ${this.currentPage}/${totalPages} 页</span>`;

        if (this.currentPage > 1) {
            html += `<button class="btn btn-xs btn-outline" onclick="TradeRecords.goToPage(${this.currentPage - 1})">上一页</button>`;
        }
        if (this.currentPage < totalPages) {
            html += `<button class="btn btn-xs btn-outline" onclick="TradeRecords.goToPage(${this.currentPage + 1})">下一页</button>`;
        }

        html += '</div>';
        container.innerHTML = html;
    },

    /**
     * 跳转到指定页
     */
    goToPage(page) {
        this.currentPage = page;
        this.renderTradesList();
    },

    /**
     * 按股票筛选
     */
    filterByStock(code) {
        this.currentFilter.code = code;
        this.currentPage = 1;
        this.loadTrades(code);

        // 更新标题
        const title = document.getElementById('tradesListTitle');
        if (title) {
            title.textContent = `（${code}）`;
        }
    },

    /**
     * 应用筛选
     */
    applyFilter() {
        const typeFilter = document.getElementById('tradeFilterType');
        const startFilter = document.getElementById('tradeFilterStart');
        const endFilter = document.getElementById('tradeFilterEnd');

        this.currentFilter.type = typeFilter ? typeFilter.value : null;
        this.currentFilter.startDate = startFilter ? startFilter.value : null;
        this.currentFilter.endDate = endFilter ? endFilter.value : null;
        this.currentPage = 1;

        this.renderTradesList();
    },

    /**
     * 查看K线叠加交易记录
     */
    async viewKline(code) {
        // 切换到K线Tab
        const klineTab = document.querySelector('[data-tab="kline"]');
        if (klineTab) {
            klineTab.click();
        }

        // 选择股票
        if (typeof AppState !== 'undefined' && AppState.selectStock) {
            // 尝试直接选择股票
            const stockItems = document.querySelectorAll('.stock-item');
            stockItems.forEach(item => {
                if (item.dataset.code && item.dataset.code.includes(code)) {
                    item.click();
                }
            });
        }

        // 加载交易标记
        await this.loadKlineMarkers(code);
    },

    /**
     * 加载K线交易标记
     */
    async loadKlineMarkers(code) {
        try {
            const response = await fetch(`/api/trades/kline_markers/${code}`);
            const result = await response.json();

            if (result.success && result.data.markers.length > 0) {
                // 通知K线模块添加标记
                if (typeof KLineManager !== 'undefined' && KLineManager.addTradeMarkers) {
                    KLineManager.addTradeMarkers(result.data.markers);
                }
                this.showToast(`已加载 ${result.data.markers.length} 个交易标记到K线图`);
            } else {
                this.showToast('该股票暂无交易记录');
            }
        } catch (error) {
            console.error('加载K线标记失败:', error);
            this.showToast('加载K线标记失败', 'error');
        }
    },

    /**
     * 按股票代码查询交易记录 (供 KLineManager 调用)
     * @param {string} code - 股票代码
     * @returns {Promise<Array>} 交易记录列表
     */
    async getTradesByCode(code) {
        try {
            const response = await fetch(`/api/trades?code=${encodeURIComponent(code)}&limit=1000`);
            const result = await response.json();
            if (result.success && result.data && result.data.trades) {
                return result.data.trades;
            }
            return [];
        } catch (error) {
            console.error('getTradesByCode error:', error);
            return [];
        }
    },

    /**
     * 从JSON同步到SQLite
     */
    async syncFromJson() {
        try {
            this.showToast('正在同步...', 'info');

            const response = await fetch('/api/trades/sync', {
                method: 'POST'
            });
            const result = await response.json();

            if (result.success) {
                this.showToast('同步完成');
                this.refresh();
            } else {
                this.showToast(`同步失败: ${result.error}`, 'error');
            }
        } catch (error) {
            console.error('同步失败:', error);
            this.showToast('同步失败', 'error');
        }
    },

    /**
     * 格式化日期
     */
    formatDate(dateStr) {
        if (!dateStr) return '-';
        if (dateStr.length === 8) {
            return `${dateStr.slice(0, 4)}-${dateStr.slice(4, 6)}-${dateStr.slice(6, 8)}`;
        }
        return dateStr;
    },

    /**
     * 格式化金额
     */
    formatMoney(amount) {
        if (amount === undefined || amount === null) return '-';
        return amount.toLocaleString('zh-CN', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
    },

    /**
     * 显示提示
     */
    showToast(message, type = 'success') {
        // 使用全局toast或自己实现
        if (typeof showToast === 'function') {
            showToast(message, type);
        } else {
            console.log(`[${type}] ${message}`);
        }
    }
};

// 页面加载后初始化
document.addEventListener('DOMContentLoaded', () => {
    // 延迟初始化，等待其他模块加载完成
    setTimeout(() => {
        TradeRecords.init();
    }, 1000);
});
