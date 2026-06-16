/**
 * 财务数据模块 - finance.js
 * 负责财务数据的加载、渲染和同步
 * 使用 Chart.js 绘制趋势图
 */

const FinanceManager = {
    // 当前股票代码
    currentCode: null,
    // 缓存的概览数据
    overviewData: null,
    // Chart.js 实例
    charts: {},
    // 是否已初始化
    isInitialized: false,
    // 当前激活的报表标签
    activeTab: 'income',

    /**
     * 初始化财务模块
     */
    init() {
        if (this.isInitialized) return;
        this.bindEvents();
        this.isInitialized = true;
        console.log('FinanceManager initialized');
    },

    /**
     * 绑定事件
     */
    bindEvents() {
        // 同步按钮
        const syncBtn = document.getElementById('financeSyncBtn');
        if (syncBtn) {
            syncBtn.addEventListener('click', () => this.syncFinancials());
        }

        // 刷新按钮
        const refreshBtn = document.getElementById('financeRefreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadOverview());
        }

        // 报表标签切换
        const tabBtns = document.querySelectorAll('.finance-tab-btn');
        tabBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                this.switchTab(btn.dataset.tab);
            });
        });

        // 图表类型切换
        const chartTypeSelect = document.getElementById('financeChartType');
        if (chartTypeSelect) {
            chartTypeSelect.addEventListener('change', () => {
                this.renderFinanceChart(chartTypeSelect.value);
            });
        }
    },

    /**
     * 切换报表标签
     * @param {string} tab - 标签名称 (income/balance/cashflow/profile)
     */
    switchTab(tab) {
        this.activeTab = tab;
        // 更新标签按钮状态
        document.querySelectorAll('.finance-tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tab);
        });
        // 切换内容显示
        document.querySelectorAll('.finance-tab-content').forEach(content => {
            content.classList.toggle('active', content.id === `finance-${tab}`);
        });
        // 重新渲染当前标签对应的图表
        if (this.overviewData) {
            this.renderFinanceChart(document.getElementById('financeChartType')?.value || 'revenue');
        }
    },

    /**
     * 加载财务概览数据
     * @param {string} code - 股票代码 (可选，默认使用当前选中的股票)
     */
    async loadOverview(code) {
        this.currentCode = code || AppState.currentStock;
        if (!this.currentCode) {
            Utils.showToast('请先选择一只股票', 'warning');
            return;
        }

        Utils.showLoading('正在加载财务数据...');
        try {
            const res = await Utils.apiRequest(`/api/finance/${this.currentCode}/overview`);
            if (res.code === 0 && res.data) {
                this.overviewData = res.data;
                this.renderAll();
                Utils.showToast('财务数据加载成功', 'success');
            } else {
                this.overviewData = null;
                this.renderEmptyState();
                Utils.showToast(res.message || '暂无财务数据，请先同步', 'warning');
            }
        } catch (error) {
            console.error('Failed to load finance overview:', error);
            this.renderEmptyState();
            Utils.showToast('加载财务数据失败: ' + error.message, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    /**
     * 同步财务数据
     */
    async syncFinancials() {
        if (!this.currentCode && !AppState.currentStock) {
            Utils.showToast('请先选择一只股票', 'warning');
            return;
        }
        const code = this.currentCode || AppState.currentStock;

        Utils.showLoading('正在同步财务数据，可能需要几分钟...');
        const syncBtn = document.getElementById('financeSyncBtn');
        if (syncBtn) {
            syncBtn.disabled = true;
            syncBtn.textContent = '同步中...';
        }

        try {
            const res = await Utils.apiRequest(`/api/finance/${code}/sync`, { method: 'POST' });
            if (res.code === 0) {
                Utils.showToast('财务数据同步成功', 'success');
                // 同步完成后自动加载概览
                await this.loadOverview(code);
            } else {
                Utils.showToast(res.message || '同步失败', 'error');
            }
        } catch (error) {
            console.error('Failed to sync financials:', error);
            Utils.showToast('同步财务数据失败: ' + error.message, 'error');
        } finally {
            Utils.hideLoading();
            if (syncBtn) {
                syncBtn.disabled = false;
                syncBtn.textContent = '📥 同步财务数据';
            }
        }
    },

    /**
     * 渲染所有财务数据
     */
    renderAll() {
        if (!this.overviewData) {
            this.renderEmptyState();
            return;
        }

        this.renderIncomeTable(this.overviewData.income || []);
        this.renderBalanceTable(this.overviewData.balance || []);
        this.renderCashflowTable(this.overviewData.cashflow || []);
        this.renderProfileCard(this.overviewData.profile || {});
        this.renderFinanceChart('revenue');
    },

    /**
     * 渲染空状态提示
     */
    renderEmptyState() {
        const containers = ['incomeTableBody', 'balanceTableBody', 'cashflowTableBody'];
        containers.forEach(id => {
            const tbody = document.getElementById(id);
            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="10" class="empty-hint">暂无数据，请点击「同步财务数据」按钮获取</td></tr>';
            }
        });

        const profileContainer = document.getElementById('financeProfileCard');
        if (profileContainer) {
            profileContainer.innerHTML = '<div class="empty-hint">暂无公司概况数据</div>';
        }

        this.destroyCharts();
    },

    /**
     * 渲染利润表
     * @param {Array} data - 利润表数据列表
     */
    renderIncomeTable(data) {
        const tbody = document.getElementById('incomeTableBody');
        if (!tbody) return;

        tbody.innerHTML = '';

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="10" class="empty-hint">暂无利润表数据</td></tr>';
            return;
        }

        data.forEach(row => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${this.formatPeriod(row.report_date)}</td>
                <td>${this.formatMoney(row.revenue)}</td>
                <td>${this.formatMoney(row.cost_of_revenue)}</td>
                <td>${this.formatMoney(row.gross_profit)}</td>
                <td>${this.formatMoney(row.operating_profit)}</td>
                <td>${this.formatMoney(row.total_profit)}</td>
                <td>${this.formatMoney(row.net_profit)}</td>
                <td>${this.formatMoney(row.net_profit_deducted)}</td>
                <td>${this.formatNum(row.eps_basic)}</td>
                <td>${this.formatNum(row.eps_diluted)}</td>
            `;
            tbody.appendChild(tr);
        });
    },

    /**
     * 渲染资产负债表
     * @param {Array} data - 资产负债表数据列表
     */
    renderBalanceTable(data) {
        const tbody = document.getElementById('balanceTableBody');
        if (!tbody) return;

        tbody.innerHTML = '';

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="10" class="empty-hint">暂无资产负债表数据</td></tr>';
            return;
        }

        data.forEach(row => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${this.formatPeriod(row.report_date)}</td>
                <td>${this.formatMoney(row.total_assets)}</td>
                <td>${this.formatMoney(row.total_liabilities)}</td>
                <td>${this.formatMoney(row.total_equity)}</td>
                <td>${this.formatMoney(row.current_assets)}</td>
                <td>${this.formatMoney(row.current_liabilities)}</td>
                <td>${this.formatMoney(row.cash_and_equivalents)}</td>
                <td>${this.formatMoney(row.fixed_assets)}</td>
                <td>${this.formatNum(row.debt_to_equity_ratio)}</td>
                <td>${this.formatNum(row.current_ratio)}</td>
            `;
            tbody.appendChild(tr);
        });
    },

    /**
     * 渲染现金流量表
     * @param {Array} data - 现金流量表数据列表
     */
    renderCashflowTable(data) {
        const tbody = document.getElementById('cashflowTableBody');
        if (!tbody) return;

        tbody.innerHTML = '';

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="empty-hint">暂无现金流量表数据</td></tr>';
            return;
        }

        data.forEach(row => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${this.formatPeriod(row.report_date)}</td>
                <td>${this.formatMoney(row.operating_cashflow)}</td>
                <td>${this.formatMoney(row.investing_cashflow)}</td>
                <td>${this.formatMoney(row.financing_cashflow)}</td>
                <td>${this.formatMoney(row.net_cashflow)}</td>
                <td>${this.formatMoney(row.capex)}</td>
                <td>${this.formatMoney(row.free_cashflow)}</td>
                <td>${this.formatMoney(row.cash_end)}</td>
            `;
            tbody.appendChild(tr);
        });
    },

    /**
     * 渲染公司概况卡片
     * @param {Object} profile - 公司概况数据
     */
    renderProfileCard(profile) {
        const container = document.getElementById('financeProfileCard');
        if (!container) return;

        if (!profile || !profile.code) {
            container.innerHTML = '<div class="empty-hint">暂无公司概况数据</div>';
            return;
        }

        container.innerHTML = `
            <div class="profile-grid">
                <div class="profile-item">
                    <span class="profile-label">股票代码</span>
                    <span class="profile-value">${profile.code || '-'}</span>
                </div>
                <div class="profile-item">
                    <span class="profile-label">公司名称</span>
                    <span class="profile-value">${profile.name || '-'}</span>
                </div>
                <div class="profile-item">
                    <span class="profile-label">英文名称</span>
                    <span class="profile-value">${profile.name_en || '-'}</span>
                </div>
                <div class="profile-item">
                    <span class="profile-label">所属行业</span>
                    <span class="profile-value">${profile.industry || '-'}</span>
                </div>
                <div class="profile-item">
                    <span class="profile-label">所属板块</span>
                    <span class="profile-value">${profile.sector || '-'}</span>
                </div>
                <div class="profile-item">
                    <span class="profile-label">总市值</span>
                    <span class="profile-value">${this.formatMarketCap(profile.market_cap)}</span>
                </div>
                <div class="profile-item profile-item-full">
                    <span class="profile-label">公司简介</span>
                    <span class="profile-value profile-desc">${profile.description || '-'}</span>
                </div>
            </div>
        `;
    },

    /**
     * 渲染财务趋势图表
     * @param {string} type - 图表类型 (revenue/profit/cashflow/eps)
     */
    renderFinanceChart(type) {
        this.destroyCharts();

        const chartContainer = document.getElementById('financeChart');
        if (!chartContainer || !this.overviewData) return;

        const ctx = chartContainer.getContext('2d');
        let datasets = [];
        let labels = [];

        const incomeData = this.overviewData.income || [];

        switch (type) {
            case 'revenue':
                labels = incomeData.map(d => this.formatPeriod(d.report_date));
                datasets = [
                    {
                        label: '营业收入',
                        data: incomeData.map(d => d.revenue ? d.revenue / 100000000 : 0),
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        fill: true,
                        tension: 0.3
                    },
                    {
                        label: '营业成本',
                        data: incomeData.map(d => d.cost_of_revenue ? d.cost_of_revenue / 100000000 : 0),
                        borderColor: '#f85149',
                        backgroundColor: 'rgba(248, 81, 73, 0.1)',
                        fill: true,
                        tension: 0.3
                    }
                ];
                break;

            case 'profit':
                labels = incomeData.map(d => this.formatPeriod(d.report_date));
                datasets = [
                    {
                        label: '净利润',
                        data: incomeData.map(d => d.net_profit ? d.net_profit / 100000000 : 0),
                        borderColor: '#3fb950',
                        backgroundColor: 'rgba(63, 185, 80, 0.1)',
                        fill: true,
                        tension: 0.3
                    },
                    {
                        label: '毛利润',
                        data: incomeData.map(d => d.gross_profit ? d.gross_profit / 100000000 : 0),
                        borderColor: '#d29922',
                        backgroundColor: 'rgba(210, 153, 34, 0.1)',
                        fill: true,
                        tension: 0.3
                    }
                ];
                break;

            case 'cashflow':
                const cfData = this.overviewData.cashflow || [];
                labels = cfData.map(d => this.formatPeriod(d.report_date));
                datasets = [
                    {
                        label: '经营活动现金流',
                        data: cfData.map(d => d.operating_cashflow ? d.operating_cashflow / 100000000 : 0),
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        fill: true,
                        tension: 0.3
                    },
                    {
                        label: '自由现金流',
                        data: cfData.map(d => d.free_cashflow ? d.free_cashflow / 100000000 : 0),
                        borderColor: '#a78bfa',
                        backgroundColor: 'rgba(167, 139, 250, 0.1)',
                        fill: true,
                        tension: 0.3
                    }
                ];
                break;

            case 'eps':
                labels = incomeData.map(d => this.formatPeriod(d.report_date));
                datasets = [
                    {
                        label: '基本EPS',
                        data: incomeData.map(d => d.eps_basic || 0),
                        borderColor: '#f97316',
                        backgroundColor: 'rgba(249, 115, 22, 0.1)',
                        fill: true,
                        tension: 0.3
                    }
                ];
                break;

            default:
                return;
        }

        this.charts.main = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: datasets
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            color: '#8b949e',
                            font: { size: 12 }
                        }
                    },
                    tooltip: {
                        backgroundColor: '#21262d',
                        titleColor: '#e6edf3',
                        bodyColor: '#8b949e',
                        borderColor: 'rgba(59, 130, 246, 0.3)',
                        borderWidth: 1,
                        callbacks: {
                            label: function(context) {
                                return `${context.dataset.label}: ${context.parsed.y.toFixed(2)} 亿元`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        ticks: { color: '#6e7681', font: { size: 11 } },
                        grid: { color: 'rgba(59, 130, 246, 0.05)' }
                    },
                    y: {
                        ticks: {
                            color: '#6e7681',
                            font: { size: 11 },
                            callback: function(value) { return value.toFixed(1) + '亿'; }
                        },
                        grid: { color: 'rgba(59, 130, 246, 0.05)' }
                    }
                }
            }
        });
    },

    /**
     * 销毁所有图表
     */
    destroyCharts() {
        Object.keys(this.charts).forEach(key => {
            if (this.charts[key]) {
                this.charts[key].destroy();
                delete this.charts[key];
            }
        });
    },

    /**
     * 格式化报告期
     * @param {string} dateStr - 日期字符串
     * @returns {string} 格式化后的日期
     */
    formatPeriod(dateStr) {
        if (!dateStr) return '-';
        // 兼容 "2024-12-31" 或 "20241231" 格式
        const str = String(dateStr);
        if (str.length === 8) {
            return `${str.slice(0, 4)}-${str.slice(4, 6)}-${str.slice(6, 8)}`;
        }
        return str.slice(0, 10); // 只取日期部分
    },

    /**
     * 格式化金额 (亿元)
     * @param {number} amount - 金额
     * @returns {string} 格式化后的字符串
     */
    formatMoney(amount) {
        if (amount === undefined || amount === null || isNaN(amount)) return '-';
        const yi = amount / 100000000;
        if (Math.abs(yi) >= 1) {
            return yi.toFixed(2) + '亿';
        }
        const wan = amount / 10000;
        return wan.toFixed(2) + '万';
    },

    /**
     * 格式化数字
     * @param {number} num - 数字
     * @returns {string} 格式化后的字符串
     */
    formatNum(num) {
        if (num === undefined || num === null || isNaN(num)) return '-';
        return Number(num).toFixed(2);
    },

    /**
     * 格式化市值
     * @param {number} cap - 市值 (原始数值)
     * @returns {string} 格式化后的字符串
     */
    formatMarketCap(cap) {
        if (!cap || isNaN(cap)) return '-';
        const yi = cap / 100000000;
        if (yi >= 10000) {
            return (yi / 10000).toFixed(2) + '万亿';
        }
        return yi.toFixed(2) + '亿';
    }
};
