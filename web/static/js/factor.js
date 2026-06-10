/**
 * 因子分析面板 JavaScript
 *
 * 功能:
 * - 因子列表展示与选择
 * - 因子参数配置
 * - IC 时序图 (Chart.js)
 * - 分层收益对比图
 * - 因子衰减分析图
 * - 多因子选股结果展示
 */

const FactorPanel = {
    // 当前选中的股票代码
    currentCode: 'SH.601138',
    // 可用因子列表
    availableFactors: [],
    // Chart.js 实例
    icChart: null,
    layerChart: null,
    decayChart: null,
    // 已选因子
    selectedFactors: [],

    /**
     * 初始化因子面板
     */
    init() {
        this.bindEvents();
        this.loadFactorList();
        console.log('[FactorPanel] Initialized');
    },

    /**
     * 绑定事件
     */
    bindEvents() {
        // 计算因子按钮
        const calcBtn = document.getElementById('factorCalcBtn');
        if (calcBtn) {
            calcBtn.addEventListener('click', () => this.calculateFactor());
        }

        // IC 分析按钮
        const icBtn = document.getElementById('factorIcBtn');
        if (icBtn) {
            icBtn.addEventListener('click', () => this.runIcAnalysis());
        }

        // 分层回测按钮
        const layerBtn = document.getElementById('factorLayerBtn');
        if (layerBtn) {
            layerBtn.addEventListener('click', () => this.runLayerBacktest());
        }

        // 因子衰减按钮
        const decayBtn = document.getElementById('factorDecayBtn');
        if (decayBtn) {
            decayBtn.addEventListener('click', () => this.runFactorDecay());
        }

        // 多因子选股按钮
        const pickBtn = document.getElementById('factorPickBtn');
        if (pickBtn) {
            pickBtn.addEventListener('click', () => this.runStockPicking());
        }

        // 添加因子到选股器按钮
        const addFactorBtn = document.getElementById('addFactorToPickerBtn');
        if (addFactorBtn) {
            addFactorBtn.addEventListener('click', () => this.addFactorToPicker());
        }

        // 清空选股器按钮
        const clearBtn = document.getElementById('clearPickerBtn');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => this.clearPicker());
        }
    },

    /**
     * 加载可用因子列表
     */
    async loadFactorList() {
        try {
            const resp = await fetch('/api/factors/list');
            const data = await resp.json();

            if (data.success) {
                this.availableFactors = data.data;
                this.renderFactorList();
                this.renderPickerFactorSelect();
            } else {
                this.showToast('加载因子列表失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] loadFactorList error:', err);
            this.showToast('加载因子列表失败', 'error');
        }
    },

    /**
     * 渲染因子列表
     */
    renderFactorList() {
        const container = document.getElementById('factorListContainer');
        if (!container) return;

        // 按分类分组
        const groups = {};
        this.availableFactors.forEach(f => {
            const cat = f.category || 'other';
            if (!groups[cat]) groups[cat] = [];
            groups[cat].push(f);
        });

        const categoryNames = {
            'technical': '技术因子',
            'fundamental': '基本面因子',
            'other': '其他因子'
        };

        let html = '';
        for (const [cat, factors] of Object.entries(groups)) {
            html += `<div class="factor-group">
                <div class="factor-group-title">${categoryNames[cat] || cat}</div>`;
            factors.forEach(f => {
                html += `
                <div class="factor-item" data-name="${f.name}" title="${f.description || ''}">
                    <span class="factor-name">${f.name}</span>
                    <span class="factor-desc">${f.description || ''}</span>
                </div>`;
            });
            html += '</div>';
        }

        container.innerHTML = html;

        // 绑定点击事件
        container.querySelectorAll('.factor-item').forEach(item => {
            item.addEventListener('click', () => {
                container.querySelectorAll('.factor-item').forEach(i => i.classList.remove('active'));
                item.classList.add('active');
                const name = item.getAttribute('data-name');
                document.getElementById('factorSelect').value = name;
            });
        });
    },

    /**
     * 渲染选股器因子下拉
     */
    renderPickerFactorSelect() {
        const select = document.getElementById('pickerFactorSelect');
        if (!select) return;

        let html = '<option value="">选择因子...</option>';
        this.availableFactors.forEach(f => {
            html += `<option value="${f.name}">${f.name} (${categoryLabels[f.category] || f.category})</option>`;
        });
        select.innerHTML = html;

        const categoryLabels = {
            'technical': '技术',
            'fundamental': '基本面',
            'other': '其他'
        };
    },

    /**
     * 获取当前选中的股票代码
     */
    getCurrentCode() {
        const codeEl = document.getElementById('chartStockCode');
        return codeEl ? codeEl.textContent.trim() : this.currentCode;
    },

    /**
     * 计算因子值
     */
    async calculateFactor() {
        const code = this.getCurrentCode();
        const factorSelect = document.getElementById('factorSelect');
        const factorName = factorSelect ? factorSelect.value : '';

        if (!factorName) {
            this.showToast('请先选择一个因子', 'warning');
            return;
        }

        this.showLoading('正在计算因子...');
        try {
            const resp = await fetch('/api/factors/calculate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    code: code,
                    factor: factorName
                })
            });
            const data = await resp.json();

            if (data.success) {
                this.renderFactorValues(data.data);
                this.showToast(`因子 ${factorName} 计算完成`, 'success');
            } else {
                this.showToast('计算失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] calculateFactor error:', err);
            this.showToast('计算失败', 'error');
        } finally {
            this.hideLoading();
        }
    },

    /**
     * 渲染因子值图表
     */
    renderFactorValues(data) {
        const canvas = document.getElementById('factorValueChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');

        if (this.factorValueChart) {
            this.factorValueChart.destroy();
        }

        const labels = data.values.map(v => v.time_key);
        const values = data.values.map(v => v.value);

        this.factorValueChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: data.factor,
                    data: values,
                    borderColor: '#3b82f6',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    borderWidth: 1.5,
                    pointRadius: 0,
                    fill: true,
                    tension: 0.1,
                }]
            },
            options: this._chartOptions(data.factor)
        });

        // 更新统计信息
        const statsEl = document.getElementById('factorStats');
        if (statsEl && data.stats) {
            statsEl.innerHTML = `
                <div class="stat-row"><span>数据点:</span><span>${data.stats.count}</span></div>
                <div class="stat-row"><span>均值:</span><span>${(data.stats.mean || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>标准差:</span><span>${(data.stats.std || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>最小值:</span><span>${(data.stats.min || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>最大值:</span><span>${(data.stats.max || 0).toFixed(4)}</span></div>
            `;
        }
    },

    /**
     * 运行 IC 分析
     */
    async runIcAnalysis() {
        const code = this.getCurrentCode();
        const factorSelect = document.getElementById('factorSelect');
        const factorName = factorSelect ? factorSelect.value : '';
        const forwardDays = parseInt(document.getElementById('factorForwardDays')?.value) || 5;

        if (!factorName) {
            this.showToast('请先选择一个因子', 'warning');
            return;
        }

        this.showLoading('正在运行 IC 分析...');
        try {
            const resp = await fetch('/api/factors/ic_analysis', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    code: code,
                    factor: factorName,
                    forward_days: forwardDays
                })
            });
            const data = await resp.json();

            if (data.success) {
                this.renderIcChart(data.data);
                this.showToast('IC 分析完成', 'success');
            } else {
                this.showToast('IC 分析失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] runIcAnalysis error:', err);
            this.showToast('IC 分析失败', 'error');
        } finally {
            this.hideLoading();
        }
    },

    /**
     * 渲染 IC 时序图
     */
    renderIcChart(data) {
        const canvas = document.getElementById('icChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');

        if (this.icChart) {
            this.icChart.destroy();
        }

        const labels = data.ic_series.map(v => v.time_key);
        const icValues = data.ic_series.map(v => v.ic);

        this.icChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: `IC (${data.factor}, ${data.forward_days}日)`,
                    data: icValues,
                    backgroundColor: icValues.map(v => v >= 0 ? 'rgba(59, 130, 246, 0.6)' : 'rgba(239, 68, 68, 0.6)'),
                    borderColor: icValues.map(v => v >= 0 ? '#3b82f6' : '#ef4444'),
                    borderWidth: 1,
                }]
            },
            options: {
                ...this._chartOptions('IC 值'),
                plugins: {
                    ...this._chartOptions('IC 值').plugins,
                    annotation: {
                        annotations: {
                            zeroLine: {
                                type: 'line',
                                yMin: 0,
                                yMax: 0,
                                borderColor: '#8b949e',
                                borderWidth: 1,
                                borderDash: [5, 5],
                            }
                        }
                    }
                }
            }
        });

        // 更新IC统计
        const statsEl = document.getElementById('icStats');
        if (statsEl) {
            const icIrClass = data.ic_ir > 0.5 ? 'good' : (data.ic_ir > 0.3 ? 'fair' : 'poor');
            statsEl.innerHTML = `
                <div class="stat-row"><span>IC均值:</span><span>${(data.ic_mean || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>IC标准差:</span><span>${(data.ic_std || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>IC_IR:</span><span class="ic-ir ${icIrClass}">${(data.ic_ir || 0).toFixed(4)}</span></div>
                <div class="stat-row"><span>IC正比例:</span><span>${((data.ic_positive_pct || 0) * 100).toFixed(1)}%</span></div>
            `;
        }
    },

    /**
     * 运行分层回测
     */
    async runLayerBacktest() {
        const code = this.getCurrentCode();
        const factorSelect = document.getElementById('factorSelect');
        const factorName = factorSelect ? factorSelect.value : '';
        const nGroups = parseInt(document.getElementById('factorNGroups')?.value) || 5;
        const forwardDays = parseInt(document.getElementById('factorForwardDays')?.value) || 5;

        if (!factorName) {
            this.showToast('请先选择一个因子', 'warning');
            return;
        }

        this.showLoading('正在运行分层回测...');
        try {
            const resp = await fetch('/api/factors/layer_backtest', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    code: code,
                    factor: factorName,
                    n_groups: nGroups,
                    forward_days: forwardDays
                })
            });
            const data = await resp.json();

            if (data.success) {
                this.renderLayerChart(data.data);
                this.showToast('分层回测完成', 'success');
            } else {
                this.showToast('分层回测失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] runLayerBacktest error:', err);
            this.showToast('分层回测失败', 'error');
        } finally {
            this.hideLoading();
        }
    },

    /**
     * 渲染分层收益对比图
     */
    renderLayerChart(data) {
        const canvas = document.getElementById('layerChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');

        if (this.layerChart) {
            this.layerChart.destroy();
        }

        const layers = data.layers || [];
        const labels = layers.map(l => `第${l.group}组`);
        const returns = layers.map(l => (l.annual_return || 0));

        // 颜色渐变: 绿色(好) -> 红色(差)
        const colors = returns.map((_, i) => {
            const ratio = i / Math.max(returns.length - 1, 1);
            const r = Math.round(59 + (239 - 59) * ratio);
            const g = Math.round(130 + (68 - 130) * ratio);
            const b = Math.round(246 + (68 - 246) * ratio);
            return `rgba(${r}, ${g}, ${b}, 0.7)`;
        });

        this.layerChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: '年化收益率 (%)',
                    data: returns,
                    backgroundColor: colors,
                    borderColor: colors.map(c => c.replace('0.7', '1')),
                    borderWidth: 1,
                }]
            },
            options: {
                ...this._chartOptions('分层年化收益率 (%)'),
                scales: {
                    ...this._chartOptions('').scales,
                    y: {
                        ...this._chartOptions('').scales.y,
                        ticks: {
                            callback: function(value) { return value.toFixed(1) + '%'; }
                        }
                    }
                }
            }
        });

        // 更新分层统计表格
        const tableEl = document.getElementById('layerTable');
        if (tableEl) {
            let html = `<table class="factor-table">
                <thead>
                    <tr><th>分组</th><th>数据量</th><th>平均收益</th><th>年化收益</th><th>标准差</th></tr>
                </thead><tbody>`;
            layers.forEach(l => {
                html += `<tr>
                    <td>第${l.group}组</td>
                    <td>${l.count}</td>
                    <td>${((l.mean_return || 0) * 100).toFixed(2)}%</td>
                    <td>${(l.annual_return || 0).toFixed(2)}%</td>
                    <td>${((l.std_return || 0) * 100).toFixed(2)}%</td>
                </tr>`;
            });
            html += '</tbody></table>';
            tableEl.innerHTML = html;
        }
    },

    /**
     * 运行因子衰减分析
     */
    async runFactorDecay() {
        const code = this.getCurrentCode();
        const factorSelect = document.getElementById('factorSelect');
        const factorName = factorSelect ? factorSelect.value : '';
        const maxDays = parseInt(document.getElementById('factorMaxDays')?.value) || 20;

        if (!factorName) {
            this.showToast('请先选择一个因子', 'warning');
            return;
        }

        this.showLoading('正在运行因子衰减分析...');
        try {
            const resp = await fetch('/api/factors/factor_decay', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    code: code,
                    factor: factorName,
                    max_days: maxDays
                })
            });
            const data = await resp.json();

            if (data.success) {
                this.renderDecayChart(data.data);
                this.showToast('因子衰减分析完成', 'success');
            } else {
                this.showToast('因子衰减分析失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] runFactorDecay error:', err);
            this.showToast('因子衰减分析失败', 'error');
        } finally {
            this.hideLoading();
        }
    },

    /**
     * 渲染因子衰减图
     */
    renderDecayChart(data) {
        const canvas = document.getElementById('decayChart');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');

        if (this.decayChart) {
            this.decayChart.destroy();
        }

        const decayData = data.decay_data || [];
        const labels = decayData.map(d => `${d.forward_days}日`);
        const icMeans = decayData.map(d => d.ic_mean || 0);
        const icIrs = decayData.map(d => d.ic_ir || 0);

        this.decayChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'IC均值',
                        data: icMeans,
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        borderWidth: 2,
                        pointRadius: 3,
                        fill: false,
                        yAxisID: 'y',
                    },
                    {
                        label: 'IC_IR',
                        data: icIrs,
                        borderColor: '#a78bfa',
                        backgroundColor: 'rgba(167, 139, 250, 0.1)',
                        borderWidth: 2,
                        pointRadius: 3,
                        fill: false,
                        yAxisID: 'y1',
                    }
                ]
            },
            options: {
                ...this._chartOptions('因子衰减分析'),
                scales: {
                    x: {
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: { color: '#8b949e' },
                    },
                    y: {
                        type: 'linear',
                        position: 'left',
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: { color: '#8b949e' },
                        title: { display: true, text: 'IC均值', color: '#3b82f6' },
                    },
                    y1: {
                        type: 'linear',
                        position: 'right',
                        grid: { drawOnChartArea: false },
                        ticks: { color: '#8b949e' },
                        title: { display: true, text: 'IC_IR', color: '#a78bfa' },
                    }
                }
            }
        });
    },

    /**
     * 添加因子到选股器
     */
    addFactorToPicker() {
        const select = document.getElementById('pickerFactorSelect');
        const weightInput = document.getElementById('pickerFactorWeight');

        if (!select || !select.value) {
            this.showToast('请选择一个因子', 'warning');
            return;
        }

        const name = select.value;
        const weight = parseFloat(weightInput?.value) || 1.0;

        // 检查重复
        if (this.selectedFactors.find(f => f.name === name)) {
            this.showToast('该因子已添加', 'warning');
            return;
        }

        this.selectedFactors.push({ name, weight });
        this.renderSelectedFactors();
    },

    /**
     * 从选股器移除因子
     */
    removeFactorFromPicker(index) {
        this.selectedFactors.splice(index, 1);
        this.renderSelectedFactors();
    },

    /**
     * 清空选股器
     */
    clearPicker() {
        this.selectedFactors = [];
        this.renderSelectedFactors();
    },

    /**
     * 渲染已选因子列表
     */
    renderSelectedFactors() {
        const container = document.getElementById('selectedFactorsList');
        if (!container) return;

        if (this.selectedFactors.length === 0) {
            container.innerHTML = '<div class="empty-hint">请添加因子到选股器</div>';
            return;
        }

        let html = '';
        this.selectedFactors.forEach((f, i) => {
            html += `<div class="selected-factor-item">
                <span class="sf-name">${f.name}</span>
                <span class="sf-weight">权重: ${f.weight}</span>
                <button class="btn-remove" onclick="FactorPanel.removeFactorFromPicker(${i})">×</button>
            </div>`;
        });
        container.innerHTML = html;
    },

    /**
     * 运行多因子选股
     */
    async runStockPicking() {
        if (this.selectedFactors.length === 0) {
            this.showToast('请先添加因子到选股器', 'warning');
            return;
        }

        const nStocks = parseInt(document.getElementById('pickerNStocks')?.value) || 10;
        const weightMode = document.getElementById('pickerWeightMode')?.value || 'equal';

        this.showLoading('正在运行多因子选股...');
        try {
            const resp = await fetch('/api/factors/pick_stocks', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    factors: this.selectedFactors,
                    n_stocks: nStocks,
                    weight_mode: weightMode
                })
            });
            const data = await resp.json();

            if (data.success) {
                this.renderPicksResult(data.data);
                this.showToast(`选股完成，共选出 ${data.data.picks.length} 只`, 'success');
            } else {
                this.showToast('选股失败: ' + data.error, 'error');
            }
        } catch (err) {
            console.error('[FactorPanel] runStockPicking error:', err);
            this.showToast('选股失败', 'error');
        } finally {
            this.hideLoading();
        }
    },

    /**
     * 渲染选股结果
     */
    renderPicksResult(data) {
        const container = document.getElementById('picksResult');
        if (!container) return;

        const picks = data.picks || [];
        if (picks.length === 0) {
            container.innerHTML = '<div class="empty-hint">没有选出股票</div>';
            return;
        }

        let html = `<div class="picks-header">
            <span>共 ${data.total_stocks} 只股票中选出 ${picks.length} 只</span>
            <span>权重模式: ${data.weight_mode === 'equal' ? '等权' : 'IC加权'}</span>
        </div>`;

        html += `<table class="factor-table picks-table">
            <thead>
                <tr><th>#</th><th>股票代码</th><th>综合得分</th><th>最新价</th></tr>
            </thead><tbody>`;
        picks.forEach((p, i) => {
            html += `<tr>
                <td>${i + 1}</td>
                <td class="stock-code-cell">${p.code}</td>
                <td class="score-cell">${(p.score || 0).toFixed(4)}</td>
                <td>${(p.latest_close || 0).toFixed(2)}</td>
            </tr>`;
        });
        html += '</tbody></table>';

        // 因子暴露度
        if (data.factor_exposures && Object.keys(data.factor_exposures).length > 0) {
            html += '<div class="exposure-section"><h4>Top1 股票因子暴露度</h4>';
            for (const [fname, val] of Object.entries(data.factor_exposures)) {
                html += `<div class="exposure-item">
                    <span>${fname}</span>
                    <span>${val.toFixed(4)}</span>
                </div>`;
            }
            html += '</div>';
        }

        container.innerHTML = html;
    },

    // ===== 工具方法 =====

    /**
     * 通用 Chart.js 配置
     */
    _chartOptions(title) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#e6edf3', font: { size: 12 } }
                },
                title: {
                    display: !!title,
                    text: title,
                    color: '#e6edf3',
                    font: { size: 14 }
                }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: {
                        color: '#8b949e',
                        maxTicksLimit: 20,
                        maxRotation: 45,
                    }
                },
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: { color: '#8b949e' }
                }
            }
        };
    },

    showLoading(text) {
        const overlay = document.getElementById('loadingOverlay');
        const loadingText = document.getElementById('loadingText');
        if (overlay) overlay.style.display = 'flex';
        if (loadingText) loadingText.textContent = text || '加载中...';
    },

    hideLoading() {
        const overlay = document.getElementById('loadingOverlay');
        if (overlay) overlay.style.display = 'none';
    },

    showToast(message, type) {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast toast-${type || 'info'}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.classList.add('fade-out');
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }
};

// Tab 切换时初始化因子面板
document.addEventListener('DOMContentLoaded', () => {
    // 监听 Tab 切换
    document.querySelectorAll('.center-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            if (tab.getAttribute('data-tab') === 'factor') {
                if (!FactorPanel._initialized) {
                    FactorPanel.init();
                    FactorPanel._initialized = true;
                }
            }
        });
    });
});
