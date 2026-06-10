/**
 * 统计分析模块
 * 负责量价统计、分时统计、标注管理等功能
 */

const StatsModule = (() => {
    // 状态
    let currentStock = 'SH.601138';
    let currentGranularity = 'K_DAY';
    let currentTimeRange = '1y';
    let statsData = null;
    let priceDistChart = null;
    let volumeDistChart = null;
    let priceTimeChart = null;
    let volumeTimeChart = null;

    // 初始化
    function init() {
        bindEvents();
        setDefaultDates();
    }

    // 绑定事件
    function bindEvents() {
        // 股票选择
        const stockSelect = document.getElementById('statsStockCode');
        if (stockSelect) {
            stockSelect.addEventListener('change', (e) => {
                currentStock = e.target.value;
            });
        }

        // 粒度切换
        document.querySelectorAll('#statsGranularity .gran-tab').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('#statsGranularity .gran-tab').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                currentGranularity = e.target.dataset.gran;
            });
        });

        // 时间范围切换
        document.querySelectorAll('#statsTimeRange .tab-pill').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('#statsTimeRange .tab-pill').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                currentTimeRange = e.target.dataset.range;
                updateDateRange();
            });
        });

        // 计算统计按钮
        const runStatsBtn = document.getElementById('runStatsBtn');
        if (runStatsBtn) {
            runStatsBtn.addEventListener('click', runStats);
        }

        // 添加标注按钮
        const addAnnotationBtn = document.getElementById('addAnnotationBtn');
        if (addAnnotationBtn) {
            addAnnotationBtn.addEventListener('click', showAnnotationModal);
        }
    }

    // 设置默认日期
    function setDefaultDates() {
        const endDate = new Date();
        const startDate = new Date();
        startDate.setFullYear(startDate.getFullYear() - 1);

        const startInput = document.getElementById('statsStartDate');
        const endInput = document.getElementById('statsEndDate');

        if (startInput) startInput.value = formatDate(startDate);
        if (endInput) endInput.value = formatDate(endDate);
    }

    // 更新日期范围
    function updateDateRange() {
        const endDate = new Date();
        const startDate = new Date();

        switch (currentTimeRange) {
            case '30d':
                startDate.setDate(startDate.getDate() - 30);
                break;
            case '90d':
                startDate.setDate(startDate.getDate() - 90);
                break;
            case '1y':
                startDate.setFullYear(startDate.getFullYear() - 1);
                break;
            case '3y':
                startDate.setFullYear(startDate.getFullYear() - 3);
                break;
        }

        const startInput = document.getElementById('statsStartDate');
        const endInput = document.getElementById('statsEndDate');

        if (startInput) startInput.value = formatDate(startDate);
        if (endInput) endInput.value = formatDate(endDate);
    }

    // 格式化日期
    function formatDate(date) {
        return date.toISOString().split('T')[0];
    }

    // 运行统计
    async function runStats() {
        const startDate = document.getElementById('statsStartDate')?.value;
        const endDate = document.getElementById('statsEndDate')?.value;

        if (!startDate || !endDate) {
            showToast('请选择时间范围', 'warning');
            return;
        }

        showLoading(true);

        try {
            // 获取量价统计
            const statsResponse = await fetch(`/api/stats/${currentStock}?start=${startDate}&end=${endDate}&granularity=${currentGranularity}`);
            if (!statsResponse.ok) throw new Error('获取统计数据失败');
            const result = await statsResponse.json();

            if (result.code !== 0) throw new Error(result.error || '获取统计数据失败');
            statsData = result.data || result;

            // 更新UI
            updatePriceStats(statsData.price_stats);
            updateVolumeStats(statsData.volume_stats);
            updateCombinedStats(statsData.combined_stats);

            // 渲染分布图
            renderDistributionCharts(statsData);

            // 获取分时数据用于走势
            await fetchTimeSeriesData(startDate, endDate);

            // 获取标注
            await fetchAnnotations();

            showToast('统计计算完成', 'success');
        } catch (error) {
            console.error('统计计算失败:', error);
            showToast('统计计算失败: ' + error.message, 'error');
        } finally {
            showLoading(false);
        }
    }

    // 更新价格统计UI
    function updatePriceStats(data) {
        if (!data) return;
        setTextContent('statCurrentPrice', data.current_price?.toFixed(2));
        setTextContent('statAvgPrice', data.avg?.toFixed(2));
        setTextContent('statMaxPrice', data.max?.toFixed(2));
        setTextContent('statMinPrice', data.min?.toFixed(2));
        setTextContent('statPriceStd', data.std?.toFixed(2));
        setTextContent('statPriceRange', data.range?.toFixed(2));
    }

    // 更新成交量统计UI
    function updateVolumeStats(data) {
        if (!data) return;
        setTextContent('statTotalVolume', formatVolume(data.total));
        setTextContent('statAvgVolume', formatVolume(data.avg));
        setTextContent('statMaxVolume', formatVolume(data.max));
        setTextContent('statMinVolume', formatVolume(data.min));
        setTextContent('statVolumeRatio', data.volume_ratio?.toFixed(2));
        setTextContent('statVolumeStd', formatVolume(data.std));
    }

    // 更新组合统计UI
    function updateCombinedStats(data) {
        if (!data) return;
        setTextContent('statAvgChange', data.avg_change?.toFixed(2) + '%');
        setTextContent('statMaxChange', data.max_change?.toFixed(2) + '%');
        setTextContent('statMinChange', data.min_change?.toFixed(2) + '%');
        setTextContent('statUpDays', data.up_days);
        setTextContent('statDownDays', data.down_days);
        setTextContent('statWinRate', data.win_rate?.toFixed(1) + '%');
        setTextContent('statCorrelation', data.correlation?.toFixed(3));
    }

    // 设置文本内容
    function setTextContent(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value ?? '-';
    }

    // 格式化成交量
    function formatVolume(vol) {
        if (!vol) return '-';
        if (vol >= 100000000) return (vol / 100000000).toFixed(2) + '亿';
        if (vol >= 10000) return (vol / 10000).toFixed(2) + '万';
        return vol.toLocaleString();
    }

    // 渲染分布图
    function renderDistributionCharts(data) {
        renderPriceDistribution(data.price_distribution);
        renderVolumeDistribution(data.volume_distribution);
    }

    // 渲染价格分布图
    function renderPriceDistribution(distribution) {
        const canvas = document.getElementById('priceDistChart');
        if (!canvas || !distribution) return;

        if (priceDistChart) priceDistChart.destroy();

        const labels = distribution.bins.map((b, i) => i < distribution.bins.length - 1 ? `${b}-${distribution.bins[i+1]}` : '');
        labels.pop();

        priceDistChart = new Chart(canvas, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: '价格分布',
                    data: distribution.counts,
                    backgroundColor: 'rgba(59, 130, 246, 0.6)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { font: { size: 10 }, maxRotation: 45 } },
                    y: { beginAtZero: true }
                }
            }
        });
    }

    // 渲染成交量分布图
    function renderVolumeDistribution(distribution) {
        const canvas = document.getElementById('volumeDistChart');
        if (!canvas || !distribution) return;

        if (volumeDistChart) volumeDistChart.destroy();

        const labels = distribution.bins.map((b, i) => i < distribution.bins.length - 1 ? `${formatVolume(b)}-${formatVolume(distribution.bins[i+1])}` : '');
        labels.pop();

        volumeDistChart = new Chart(canvas, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: '成交量分布',
                    data: distribution.counts,
                    backgroundColor: 'rgba(34, 197, 94, 0.6)',
                    borderColor: 'rgba(34, 197, 94, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { ticks: { font: { size: 10 }, maxRotation: 45 } },
                    y: { beginAtZero: true }
                }
            }
        });
    }

    // 获取分时数据
    async function fetchTimeSeriesData(startDate, endDate) {
        try {
            const response = await fetch(`/api/stats/${currentStock}/intraday?start=${startDate}&end=${endDate}&granularity=${currentGranularity}`);
            if (!response.ok) return;
            const data = await response.json();
            renderTimeSeriesCharts(data);
        } catch (error) {
            console.error('获取分时数据失败:', error);
        }
    }

    // 渲染分时走势图
    function renderTimeSeriesCharts(data) {
        if (!data || !data.dates) return;

        // 价格走势
        const priceCanvas = document.getElementById('statsPriceChart');
        if (priceCanvas) {
            if (priceTimeChart) priceTimeChart.destroy();
            priceTimeChart = new Chart(priceCanvas, {
                type: 'line',
                data: {
                    labels: data.dates,
                    datasets: [{
                        label: '价格',
                        data: data.prices,
                        borderColor: 'rgba(59, 130, 246, 1)',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        fill: true,
                        tension: 0.4,
                        pointRadius: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        x: { ticks: { maxTicksLimit: 10 } }
                    }
                }
            });
        }

        // 成交量走势
        const volumeCanvas = document.getElementById('statsVolumeChart');
        if (volumeCanvas) {
            if (volumeTimeChart) volumeTimeChart.destroy();
            volumeTimeChart = new Chart(volumeCanvas, {
                type: 'bar',
                data: {
                    labels: data.dates,
                    datasets: [{
                        label: '成交量',
                        data: data.volumes,
                        backgroundColor: data.changes?.map(c => c >= 0 ? 'rgba(239, 68, 68, 0.6)' : 'rgba(34, 197, 94, 0.6)') || 'rgba(59, 130, 246, 0.6)',
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        x: { ticks: { maxTicksLimit: 10 } },
                        y: { beginAtZero: true }
                    }
                }
            });
        }
    }

    // 获取标注
    async function fetchAnnotations() {
        try {
            const response = await fetch(`/api/annotations/${currentStock}`);
            if (!response.ok) return;
            const result = await response.json();
            if (result.code === 0) {
                renderAnnotations(result.annotations || result.data || []);
            }
        } catch (error) {
            console.error('获取标注失败:', error);
        }
    }

    // 渲染标注列表
    function renderAnnotations(annotations) {
        const container = document.getElementById('annotationsList');
        if (!container) return;

        if (annotations.length === 0) {
            container.innerHTML = `
                <div class="empty-state" style="padding:20px;">
                    <span class="empty-icon">🏷️</span>
                    <p style="font-size:13px;">暂无标注</p>
                </div>
            `;
            return;
        }

        container.innerHTML = annotations.map(a => `
            <div class="annotation-item" style="padding:8px;border-bottom:1px solid var(--border-color);">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span style="font-weight:500;">${a.label || '未命名标注'}</span>
                    <button class="btn btn-sm btn-secondary" onclick="StatsModule.deleteAnnotation('${a.id}')">删除</button>
                </div>
                <div style="font-size:12px;color:var(--text-muted);margin-top:4px;">
                    ${a.date || ''} ${a.note || ''}
                </div>
            </div>
        `).join('');
    }

    // 显示标注弹窗
    function showAnnotationModal() {
        const label = prompt('请输入标注名称:');
        if (!label) return;

        const note = prompt('备注信息 (可选):');
        saveAnnotation({ label, note, date: new Date().toISOString().split('T')[0] });
    }

    // 保存标注
    async function saveAnnotation(annotation) {
        try {
            const response = await fetch(`/api/annotations/${currentStock}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(annotation)
            });

            if (!response.ok) throw new Error('保存标注失败');
            showToast('标注保存成功', 'success');
            await fetchAnnotations();
        } catch (error) {
            showToast('保存标注失败: ' + error.message, 'error');
        }
    }

    // 删除标注
    async function deleteAnnotation(id) {
        if (!confirm('确认删除此标注?')) return;

        try {
            const response = await fetch(`/api/annotations/${currentStock}/${id}`, { method: 'DELETE' });
            if (!response.ok) throw new Error('删除标注失败');
            showToast('标注已删除', 'success');
            await fetchAnnotations();
        } catch (error) {
            showToast('删除标注失败: ' + error.message, 'error');
        }
    }

    // Toast通知
    function showToast(message, type = 'info') {
        if (typeof Utils !== 'undefined' && Utils.showToast) {
            Utils.showToast(message, type);
        } else {
            console.log(`[${type}] ${message}`);
        }
    }

    // Loading状态
    function showLoading(show) {
        if (typeof Utils !== 'undefined') {
            if (show) {
                Utils.showLoading('统计计算中...');
            } else {
                Utils.hideLoading();
            }
        } else {
            const overlay = document.getElementById('loadingOverlay');
            if (overlay) {
                overlay.style.display = show ? 'flex' : 'none';
            }
        }
    }

    // 公开API
    return {
        init,
        runStats,
        deleteAnnotation,
        getCurrentStock: () => currentStock,
        getGranularity: () => currentGranularity
    };
})();

// 页面加载后初始化
document.addEventListener('DOMContentLoaded', () => {
    StatsModule.init();
});