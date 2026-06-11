/**
 * 跨面板同步管理器 - canvas_sync.js
 * 实现多个 TradingView Lightweight Charts 之间的 crosshair 和 timeScale 联动
 * 通过 _isSyncing 标志位防止循环触发
 */

const CanvasSyncManager = {
    /** @type {Array} 管理的 Chart 实例列表 */
    charts: [],

    /** @type {boolean} 同步中标志位，防止循环触发 */
    _isSyncing: false,

    /**
     * 添加 Chart 到同步管理
     * @param {Object} chart - TradingView Lightweight Chart 实例
     */
    addChart(chart) {
        if (!chart || this.charts.includes(chart)) return;
        this.charts.push(chart);
        this._bindSync(chart);
        console.log(`CanvasSyncManager: chart added, total: ${this.charts.length}`);
    },

    /**
     * 从同步管理移除 Chart
     * @param {Object} chart - TradingView Lightweight Chart 实例
     */
    removeChart(chart) {
        const index = this.charts.indexOf(chart);
        if (index === -1) return;
        this.charts.splice(index, 1);
        console.log(`CanvasSyncManager: chart removed, total: ${this.charts.length}`);
    },

    /**
     * 清除所有 Chart
     */
    clearCharts() {
        this.charts = [];
        this._isSyncing = false;
    },

    /**
     * 获取当前管理的 Chart 数量
     * @returns {number}
     */
    getCount() {
        return this.charts.length;
    },

    /**
     * 绑定同步事件到指定 Chart
     * @param {Object} chart - Chart 实例
     * @private
     */
    _bindSync(chart) {
        // Crosshair 移动同步
        chart.subscribeCrosshairMove((param) => {
            this.syncCrosshair(chart, param);
        });

        // 可见时间范围同步
        chart.timeScale().subscribeVisibleTimeRangeChange((range) => {
            this.syncTimeRange(chart, range);
        });
    },

    /**
     * 同步 crosshair 位置到其他 Chart
     * 当某个 Chart 的 crosshair 移动时，将位置信息同步到所有其他 Chart
     * @param {Object} source - 触发事件的 Chart 实例
     * @param {Object} param - crosshair 参数
     */
    syncCrosshair(source, param) {
        if (this._isSyncing) return;
        if (this.charts.length < 2) return;

        this._isSyncing = true;

        try {
            this.charts.forEach(chart => {
                if (chart === source) return;
                try {
                    // 将 point 转换为逻辑坐标进行同步
                    if (param.time !== undefined) {
                        chart.setCrosshairPosition(
                            undefined, // price - 不设置价格位置以避免价格刻度不一致的问题
                            param.time,
                            undefined  // series
                        );
                    } else {
                        chart.clearCrosshairPosition();
                    }
                } catch (e) {
                    // 静默处理，某些 Chart 可能不支持 setCrosshairPosition
                    console.debug('CanvasSyncManager: crosshair sync error (non-critical):', e.message);
                }
            });
        } finally {
            this._isSyncing = false;
        }
    },

    /**
     * 同步可见时间范围到其他 Chart
     * 当某个 Chart 的 timeScale 可见范围变化时，同步到所有其他 Chart
     * @param {Object} source - 触发事件的 Chart 实例
     * @param {Object} range - 可见时间范围 {from, to}
     */
    syncTimeRange(source, range) {
        if (this._isSyncing) return;
        if (this.charts.length < 2) return;
        if (!range || range.from === undefined || range.to === undefined) return;

        this._isSyncing = true;

        try {
            this.charts.forEach(chart => {
                if (chart === source) return;
                try {
                    chart.timeScale().setVisibleRange(range);
                } catch (e) {
                    // 静默处理
                    console.debug('CanvasSyncManager: time range sync error (non-critical):', e.message);
                }
            });
        } finally {
            this._isSyncing = false;
        }
    },

    /**
     * 让所有 Chart 适应内容
     */
    fitAllContent() {
        this.charts.forEach(chart => {
            try {
                chart.timeScale().fitContent();
            } catch (e) {
                console.debug('CanvasSyncManager: fitContent error:', e.message);
            }
        });
    },

    /**
     * 销毁同步管理器
     */
    destroy() {
        this.charts = [];
        this._isSyncing = false;
    }
};
