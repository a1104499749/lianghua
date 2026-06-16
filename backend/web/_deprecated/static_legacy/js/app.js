/**
 * 应用主入口 - app.js
 * 负责初始化应用、管理页面切换、WebSocket连接等
 */

// Global app state
const AppState = {
    currentPage: 'kline',
    currentStock: 'SH.601138',
    currentPeriod: 'day',
    wsConnected: false,
    ws: null,
    wsReconnectTimer: null,
    wsReconnectAttempts: 0,
    maxReconnectAttempts: 10,
    searchStockCache: {},  // 搜索结果缓存 {code: name}
    indicators: {
        overlay: ['MA'],
        independent: ['MACD']
    },
    indicatorParams: {
        MA: [5, 10, 20, 60],
        EMA: [12, 26],
        MACD: [12, 26, 9],
        RSI: [14],
        KDJ: [9, 3, 3],
        BOLL: [20, 2],
        SAR: [0.02, 0.02, 0.2],
        VWAP: [],
        ATR: [14],
        OBV: [],
        WR: [14],
        CCI: [14],
        DMI: [14, 14],
        BIAS: [6, 12, 24],
        TRIX: [12, 20],
        DMA: [10, 50, 10],
        ROC: [12, 6]
    }
};

// Utility functions
const Utils = {
    /**
     * Format date to YYYY-MM-DD
     */
    formatDate(date) {
        const d = new Date(date);
        const year = d.getFullYear();
        const month = String(d.getMonth() + 1).padStart(2, '0');
        const day = String(d.getDate()).padStart(2, '0');
        return `${year}-${month}-${day}`;
    },

    /**
     * Format number with commas
     */
    formatNumber(num) {
        if (num === null || num === undefined) return '-';
        return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    },

    /**
     * Format percentage
     */
    formatPercent(num) {
        if (num === null || num === undefined) return '-';
        return (num * 100).toFixed(2) + '%';
    },

    /**
     * Format currency
     */
    formatCurrency(num) {
        if (num === null || num === undefined) return '-';
        return '¥' + num.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
    },

    /**
     * Show loading overlay
     */
    showLoading(text = '加载中...') {
        const overlay = document.getElementById('loadingOverlay');
        const loadingText = overlay.querySelector('.loading-text');
        loadingText.textContent = text;
        overlay.style.display = 'flex';
    },

    /**
     * Hide loading overlay
     */
    hideLoading() {
        document.getElementById('loadingOverlay').style.display = 'none';
    },

    /**
     * Show toast notification
     */
 showToast(message, type = 'info', duration = 3000) {
        const container = document.getElementById('toastContainer');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.animation = 'slideOut 300ms ease-in forwards';
            setTimeout(() => toast.remove(), 300);
        }, duration);
    },

    /**
     * API request helper
     */
    async apiRequest(url, options = {}) {
        try {
            const response = await fetch(url, {
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                ...options
            });

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('API request failed:', error);
            throw error;
        }
    },

    /**
     * Debounce function
     */
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
};

// WebSocket Manager
const WebSocketManager = {
    /**
     * Initialize WebSocket connection
     */
    init() {
        this.connect();
        this.startHeartbeat();
    },

    /**
     * Connect to WebSocket server
     */
    connect() {
        if (AppState.ws && AppState.ws.readyState === WebSocket.OPEN) {
            return;
        }

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws`;

        try {
            AppState.ws = new WebSocket(wsUrl);

            AppState.ws.onopen = () => {
                console.log('WebSocket connected');
                AppState.wsConnected = true;
                AppState.wsReconnectAttempts = 0;
                this.updateStatus(true);
                Utils.showToast('WebSocket 已连接', 'success');
            };

            AppState.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.handleMessage(data);
                } catch (e) {
                    console.error('Failed to parse WebSocket message:', e);
                }
            };

            AppState.ws.onclose = () => {
                console.log('WebSocket disconnected');
                AppState.wsConnected = false;
                this.updateStatus(false);
                this.scheduleReconnect();
            };

            AppState.ws.onerror = (error) => {
                console.error('WebSocket error:', error);
                AppState.wsConnected = false;
                this.updateStatus(false);
            };
        } catch (error) {
            console.error('Failed to create WebSocket:', error);
            this.scheduleReconnect();
        }
    },

    /**
     * Schedule WebSocket reconnection
     */
    scheduleReconnect() {
        if (AppState.wsReconnectAttempts >= AppState.maxReconnectAttempts) {
            console.log('Max reconnect attempts reached');
            Utils.showToast('WebSocket 连接失败，请刷新页面重试', 'error');
            return;
        }

        const delay = Math.min(1000 * Math.pow(2, AppState.wsReconnectAttempts), 30000);
        AppState.wsReconnectAttempts++;

        console.log(`Reconnecting in ${delay}ms (attempt ${AppState.wsReconnectAttempts})`);

        if (AppState.wsReconnectTimer) {
            clearTimeout(AppState.wsReconnectTimer);
        }

        AppState.wsReconnectTimer = setTimeout(() => {
            this.connect();
        }, delay);
    },

    /**
     * Start heartbeat to keep connection alive
     */
    startHeartbeat() {
        setInterval(() => {
            if (AppState.ws && AppState.ws.readyState === WebSocket.OPEN) {
                AppState.ws.send(JSON.stringify({ type: 'ping' }));
            }
        }, 30000);
    },

    /**
     * Handle incoming WebSocket messages
     */
    handleMessage(data) {
        switch (data.type) {
            case 'pong':
                // Heartbeat response
                break;

            case 'alert':
                // Alert notification
                this.handleAlert(data);
                break;

            case 'anomaly':
                // Anomaly detection
                this.handleAnomaly(data);
                break;

            case 'progress':
                // Task progress
                this.handleProgress(data);
                break;

            case 'backtest_result':
                // Backtest result
                this.handleBacktestResult(data);
                break;

            default:
                console.log('Unknown message type:', data.type);
        }
    },

    /**
     * Handle alert notification
     */
    handleAlert(data) {
        Utils.showToast(`预警触发: ${data.rule_name || '未知规则'} - ${data.code}`, 'warning');

        // Update alert history
        if (typeof AlertManager !== 'undefined') {
            AlertManager.addAlertToHistory(data);
        }

        // Update dashboard
        if (typeof DashboardManager !== 'undefined') {
            DashboardManager.addRecentAlert(data);
        }
    },

    /**
     * Handle anomaly detection
     */
    handleAnomaly(data) {
        const anomaly = data.data || {};
        const type = anomaly.type || '未知';
        Utils.showToast(`异常检测: ${type} - ${data.code}`, 'warning');
    },

    /**
     * Handle task progress
     */
    handleProgress(data) {
        if (data.task_id === 'backtest') {
            // Update backtest progress
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            const progressDetail = document.getElementById('progressDetail');
            const backtestProgress = document.getElementById('backtestProgress');

            if (backtestProgress) {
                backtestProgress.style.display = 'block';
            }

            if (progressFill && progressText) {
                progressFill.style.width = `${data.progress}%`;
                progressText.textContent = `${data.progress}%`;
            }

            if (progressDetail && data.detail) {
                progressDetail.textContent = data.detail;
            }

            if (data.status === 'done') {
                Utils.showToast('回测完成', 'success');
                if (backtestProgress) {
                    setTimeout(() => {
                        backtestProgress.style.display = 'none';
                    }, 2000);
                }
            } else if (data.status === 'error') {
                Utils.showToast(`回测错误: ${data.detail}`, 'error');
                if (backtestProgress) {
                    setTimeout(() => {
                        backtestProgress.style.display = 'none';
                    }, 3000);
                }
            }
        } else if (data.task_id === 'data_fetch') {
            // Handle data fetch progress
            let fetchProgress = document.getElementById('fetchProgress');
            if (!fetchProgress) {
                // Create fetch progress UI if it doesn't exist
                fetchProgress = document.createElement('div');
                fetchProgress.id = 'fetchProgress';
                fetchProgress.className = 'fetch-progress';
                fetchProgress.innerHTML = `
                    <div class="fetch-progress-content">
                        <div class="fetch-progress-header">
                            <span class="fetch-progress-icon">📊</span>
                            <span class="fetch-progress-title">数据获取中</span>
                            <span class="fetch-progress-count" id="fetchProgressCount">0/0</span>
                        </div>
                        <div class="progress-bar">
                            <div class="progress-fill" id="fetchProgressFill"></div>
                        </div>
                        <div class="fetch-progress-detail" id="fetchProgressDetail">准备中...</div>
                    </div>
                `;
                document.body.appendChild(fetchProgress);
            }

            fetchProgress.style.display = 'block';
            const fetchFill = document.getElementById('fetchProgressFill');
            const fetchCount = document.getElementById('fetchProgressCount');
            const fetchDetail = document.getElementById('fetchProgressDetail');

            if (fetchFill) {
                fetchFill.style.width = `${data.progress}%`;
            }
            if (fetchCount && data.current && data.total) {
                fetchCount.textContent = `${data.current}/${data.total}`;
            }
            if (fetchDetail && data.detail) {
                fetchDetail.textContent = data.detail;
            }

            if (data.status === 'done') {
                Utils.showToast('数据获取完成', 'success');
                if (fetchProgress) {
                    setTimeout(() => {
                        fetchProgress.style.display = 'none';
                    }, 2000);
                }
            } else if (data.status === 'error') {
                Utils.showToast(`数据获取错误: ${data.detail}`, 'error');
                if (fetchProgress) {
                    setTimeout(() => {
                        fetchProgress.style.display = 'none';
                    }, 3000);
                }
            }
        } else if (data.task_id === 'backtest_all') {
            // Handle backtest all progress
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            const progressDetail = document.getElementById('progressDetail');
            const backtestProgress = document.getElementById('backtestProgress');

            if (backtestProgress) {
                backtestProgress.style.display = 'block';
            }

            if (progressFill && progressText) {
                progressFill.style.width = `${data.progress}%`;
                progressText.textContent = `${data.progress}%`;
            }

            if (progressDetail && data.detail) {
                progressDetail.textContent = data.detail;
            }

            if (data.status === 'done') {
                Utils.showToast('一键回测完成', 'success');
                if (backtestProgress) {
                    setTimeout(() => {
                        backtestProgress.style.display = 'none';
                    }, 2000);
                }
            } else if (data.status === 'error') {
                Utils.showToast(`一键回测错误: ${data.detail}`, 'error');
                if (backtestProgress) {
                    setTimeout(() => {
                        backtestProgress.style.display = 'none';
                    }, 3000);
                }
            }
        }
    },

    /**
     * Handle backtest result
     */
    handleBacktestResult(data) {
        if (typeof BacktestManager !== 'undefined') {
            BacktestManager.updateResults(data.data);
        }
    },

    /**
     * Update connection status UI
     */
    updateStatus(connected) {
        const statusDot = document.getElementById('wsStatusDot');
        const statusText = document.getElementById('wsStatusText');
        const navStatusDot = document.querySelector('#wsStatus .status-dot');
        const navStatusText = document.querySelector('#wsStatus .status-text');

        if (connected) {
            statusDot?.classList.add('connected');
            statusDot?.classList.remove('disconnected');
            statusText && (statusText.textContent = '已连接');
            navStatusDot?.classList.add('connected');
            navStatusDot?.classList.remove('disconnected');
            navStatusText && (navStatusText.textContent = 'WebSocket 已连接');
        } else {
            statusDot?.classList.remove('connected');
            statusDot?.classList.add('disconnected');
            statusText && (statusText.textContent = '未连接');
            navStatusDot?.classList.remove('connected');
            navStatusDot?.classList.add('disconnected');
            navStatusText && (navStatusText.textContent = 'WebSocket 未连接');
        }
    },

    /**
     * Send message via WebSocket
     */
    send(data) {
        if (AppState.ws && AppState.ws.readyState === WebSocket.OPEN) {
            AppState.ws.send(JSON.stringify(data));
        }
    }
};

// Navigation Manager
const NavigationManager = {
    /**
     * Initialize navigation
     */
    init() {
        this.bindEvents();
        this.showPage('kline');
    },

    /**
     * Bind navigation events
     */
    bindEvents() {
        // Module selector items (left panel)
        document.querySelectorAll('.module-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                const module = item.dataset.module;
                this.showPage(module);
            });
        });

        // Center tab items (legacy support)
        document.querySelectorAll('.center-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                e.preventDefault();
                const tabPage = tab.dataset.tab;
                this.showPage(tabPage);
            });
        });

        // Right panel tabs
        document.querySelectorAll('.right-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                e.preventDefault();
                const tabId = tab.dataset.tab;
                this.showRightTab(tabId);
            });
        });

        // Panel toggle buttons
        document.getElementById('toggleLeftPanel')?.addEventListener('click', () => {
            const leftPanel = document.getElementById('leftPanel');
            leftPanel.classList.toggle('collapsed');
            const btn = document.getElementById('toggleLeftPanel');
            btn.textContent = leftPanel.classList.contains('collapsed') ? '▶' : '◀';
        });

        document.getElementById('toggleRightPanel')?.addEventListener('click', () => {
            const rightPanel = document.getElementById('rightPanel');
            rightPanel.classList.toggle('collapsed');
            const btn = document.getElementById('toggleRightPanel');
            btn.textContent = rightPanel.classList.contains('collapsed') ? '◀' : '▶';
        });
    },

    /**
     * Show right panel tab
     */
    showRightTab(tabId) {
        // Update active tab
        document.querySelectorAll('.right-tab').forEach(tab => {
            tab.classList.toggle('active', tab.dataset.tab === tabId);
        });

        // Show/hide content
        document.querySelectorAll('.right-content').forEach(content => {
            content.classList.toggle('active', content.id === `tab-${tabId}`);
        });
    },

    /**
     * Show specific page/module
     */
    showPage(page) {
        // Update active module item (left panel)
        document.querySelectorAll('.module-item').forEach(item => {
            item.classList.toggle('active', item.dataset.module === page);
        });

        // Update center tabs (legacy support)
        document.querySelectorAll('.center-tab').forEach(tab => {
            tab.classList.toggle('active', tab.dataset.tab === page);
        });

        // Show/hide center content
        document.querySelectorAll('.center-content').forEach(content => {
            content.classList.toggle('active', content.id === `tab-${page}`);
        });

        // Update state
        AppState.currentPage = page;

        // Trigger page-specific initialization
        switch (page) {
            case 'kline':
                if (typeof KLineManager !== 'undefined') {
                    KLineManager.init();
                }
                break;

            case 'backtest':
                if (typeof BacktestManager !== 'undefined') {
                    BacktestManager.init();
                }
                break;

            case 'alert':
                if (typeof AlertManager !== 'undefined') {
                    AlertManager.init();
                }
                break;

            case 'dashboard':
                if (typeof DashboardManager !== 'undefined') {
                    DashboardManager.init();
                }
                break;

            case 'stats':
                // StatsManager 已在 stats.js 中自动初始化
                break;

            case 'finance':
                if (typeof FinanceManager !== 'undefined') {
                    FinanceManager.init();
                    FinanceManager.loadOverview();
                }
                break;
        }
    }
};

// Stock Selector Manager
const StockSelector = {
    /**
     * Initialize stock selector
     */
    init() {
        this.bindEvents();
        this.loadStock(AppState.currentStock);
    },

    /**
     * Bind events
     */
    bindEvents() {
        // Stock search - 搜索框输入事件（带防抖）
        let searchTimer = null;
        this._searchSeqId = 0;  // 请求序列号，防止旧请求覆盖新结果
        const searchInput = document.getElementById('stockCodeInput');
        const searchDropdown = document.getElementById('searchDropdown');

        searchInput?.addEventListener('input', (e) => {
            const keyword = e.target.value.trim();
            clearTimeout(searchTimer);

            if (keyword.length === 0) {
                searchDropdown.classList.remove('show');
                this._searchSeqId++;  // 取消正在进行的搜索
                return;
            }

            // 防抖：300ms 后触发搜索
            searchTimer = setTimeout(() => {
                this.searchStocks(keyword, ++this._searchSeqId);
            }, 300);
        });

        // 搜索框获得焦点时，如果有内容则显示下拉
        searchInput?.addEventListener('focus', () => {
            const keyword = searchInput.value.trim();
            if (keyword.length >= 2) {
                this.searchStocks(keyword, ++this._searchSeqId);
            }
        });

        // 键盘导航：Up/Down 选择，Enter 确认
        searchInput?.addEventListener('keydown', (e) => {
            if (!searchDropdown.classList.contains('show')) return;

            const items = searchDropdown.querySelectorAll('.search-item');
            if (items.length === 0) return;

            const activeItem = searchDropdown.querySelector('.search-item.active');
            let activeIndex = -1;
            items.forEach((item, idx) => {
                if (item === activeItem) activeIndex = idx;
            });

            if (e.key === 'ArrowDown') {
                e.preventDefault();
                // 移除当前 active，选中下一项
                if (activeItem) activeItem.classList.remove('active');
                const nextIndex = activeIndex < items.length - 1 ? activeIndex + 1 : 0;
                items[nextIndex].classList.add('active');
                items[nextIndex].scrollIntoView({ block: 'nearest' });
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                // 移除当前 active，选中上一项
                if (activeItem) activeItem.classList.remove('active');
                const prevIndex = activeIndex > 0 ? activeIndex - 1 : items.length - 1;
                items[prevIndex].classList.add('active');
                items[prevIndex].scrollIntoView({ block: 'nearest' });
            } else if (e.key === 'Enter') {
                e.preventDefault();
                const code = searchInput.value.trim();
                if (code) {
                    if (activeItem) {
                        // 使用键盘选中的项
                        const selectedCode = activeItem.dataset.code;
                        this.loadStock(selectedCode);
                        searchInput.value = selectedCode;
                    } else {
                        this.loadStock(code);
                    }
                    searchDropdown.classList.remove('show');
                }
            } else if (e.key === 'Escape') {
                searchDropdown.classList.remove('show');
            }
        });

        // 搜索按钮点击
        document.getElementById('stockSearchBtn')?.addEventListener('click', () => {
            const code = searchInput.value.trim();
            if (code) {
                this.loadStock(code);
                searchDropdown.classList.remove('show');
            }
        });

        // 点击其他地方关闭下拉
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.search-wrapper')) {
                searchDropdown.classList.remove('show');
            }
        });

        // Stock list items
        document.querySelectorAll('.stock-item').forEach(item => {
            item.addEventListener('click', () => {
                const code = item.dataset.code;
                this.loadStock(code);
                // Update active state
                document.querySelectorAll('.stock-item').forEach(i => i.classList.remove('active'));
                item.classList.add('active');
            });
        });

        // Period buttons
        document.querySelectorAll('.period-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.period-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                AppState.currentPeriod = btn.dataset.period;
                this.loadStock(AppState.currentStock);
            });
        });

        // Refresh button
        document.getElementById('refreshBtn')?.addEventListener('click', () => {
            this.loadStock(AppState.currentStock);
        });

        // Refresh stock list button
        document.getElementById('refreshStockList')?.addEventListener('click', () => {
            this.loadStock(AppState.currentStock);
        });

        // Indicator checkboxes
        document.querySelectorAll('.indicator-checkbox input').forEach(checkbox => {
            checkbox.addEventListener('change', () => {
                this.updateIndicators();
            });
        });

        // Indicator parameter inputs
        ['maPeriods', 'emaPeriods', 'macdParams', 'rsiPeriod', 'kdjParams', 'bollParams', 
         'sarParams', 'atrPeriod', 'wrPeriod', 'cciPeriod', 'dmiParams', 'biasPeriods',
         'trixParams', 'dmaParams', 'rocParams'].forEach(id => {
            document.getElementById(id)?.addEventListener('change', (e) => {
                this.updateIndicatorParams(id, e.target.value);
            });
        });
    },

    /**
     * 搜索股票
     * 调用后端 /api/search_stocks API
     * @param {string} keyword - 搜索关键词
     * @param {number} seqId - 请求序列号，防止旧请求覆盖新结果
     */
    async searchStocks(keyword, seqId) {
        const dropdown = document.getElementById('searchDropdown');
        if (!dropdown) return;

        // 显示加载状态
        dropdown.innerHTML = '<div class="search-loading">搜索中...</div>';
        dropdown.classList.add('show');

        try {
            const res = await Utils.apiRequest(`/api/search_stocks?q=${encodeURIComponent(keyword)}`);

            // 检查请求是否已过期（用户又输入了新内容）
            if (seqId !== undefined && seqId !== this._searchSeqId) return;

            if (res.code === 0 && res.data && res.data.length > 0) {
                // 缓存搜索结果的名称（key=code, value=name）
                if (!AppState.searchStockCache) AppState.searchStockCache = {};
                res.data.forEach(item => {
                    if (item.name && item.name !== item.code) {
                        AppState.searchStockCache[item.code] = item.name;
                    }
                });

                dropdown.innerHTML = res.data.map((item, index) => {
                    const market = item.market || '';
                    const displayName = (item.name && item.name !== item.code) ? item.name : item.code;
                    const price = item.last_price > 0 ? item.last_price.toFixed(2) : '';
                    const sourceTag = item.source === 'futu' ? '实时' : '';
                    const activeClass = index === 0 ? ' active' : '';
                    return `<div class="search-item${activeClass}" data-code="${item.code}" data-name="${item.name || ''}" data-price="${item.last_price || 0}">
                        <span class="stock-name">${displayName}</span>
                        <span class="stock-code">${item.code}</span>
                        <span class="stock-market market-${market}">${market}</span>
                        ${price ? `<span class="stock-price">${price}</span>` : ''}
                        ${sourceTag ? `<span class="stock-source">${sourceTag}</span>` : ''}
                    </div>`;
                }).join('');

                // 绑定点击事件
                dropdown.querySelectorAll('.search-item').forEach(item => {
                    item.addEventListener('click', () => {
                        const code = item.dataset.code;
                        const name = item.dataset.name;
                        const price = parseFloat(item.dataset.price) || 0;
                        document.getElementById('stockCodeInput').value = code;
                        dropdown.classList.remove('show');
                        // 添加到侧边栏列表（如果名称有效则缓存）
                        this.addStockToList(code, name || code, price);
                        this.loadStock(code);
                    });

                    // 鼠标悬停切换 active 状态
                    item.addEventListener('mouseenter', () => {
                        dropdown.querySelectorAll('.search-item').forEach(i => i.classList.remove('active'));
                        item.classList.add('active');
                    });
                });
            } else {
                dropdown.innerHTML = '<div class="search-loading">未找到匹配的股票</div>';
            }
        } catch (e) {
            // 请求过期时静默忽略
            if (seqId !== undefined && seqId !== this._searchSeqId) return;
            console.error('Search error:', e);
            dropdown.innerHTML = '<div class="search-loading">搜索失败，请重试</div>';
        }
    },

    /**
     * Load stock data
     */
    async loadStock(code) {
        AppState.currentStock = code;

        // Update UI
        document.getElementById('stockCodeInput').value = code;

        // Update chart header
        const stockName = this.getStockName(code);
        document.getElementById('chartStockName').textContent = stockName;
        document.getElementById('chartStockCode').textContent = code;

        // Update backtest stock code
        document.getElementById('btStockCode').value = code;

        // Update alert stock code
        document.getElementById('alertStockCode').value = code;

        // Add to sidebar list if not present
        this.addStockToList(code, stockName, 0);

        // Update stock list active state
        document.querySelectorAll('.stock-item').forEach(item => {
            item.classList.toggle('active', item.dataset.code === code);
        });

        // Show loading
        Utils.showLoading('正在加载K线数据...');

        try {
            // Ensure KLineManager is initialized
            if (typeof KLineManager !== 'undefined' && !KLineManager.chart) {
                KLineManager.init();
            }

            // Load K-line data
            const klineData = await KLineManager.loadKlineData(code, AppState.currentPeriod);

            // Load indicators
            await IndicatorManager.loadIndicators(code, AppState.currentPeriod);

            if (klineData && klineData.length > 0) {
                Utils.showToast(`已加载 ${stockName} (${code}) - ${klineData.length}条数据`, 'success');
            } else {
                Utils.showToast(`${stockName} (${code}) 暂无缓存数据，请先获取数据`, 'warning');
            }
        } catch (error) {
            console.error('Load stock error:', error);
            Utils.showToast(`${stockName} 加载失败: ${error.message}，请尝试先获取数据`, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    /**
     * Get stock name from code
     */
    getStockName(code) {
        const stockNames = {
            'SH.601138': '工业富联',
            'SZ.002594': '比亚迪',
            'SZ.300059': '东方财富',
            'SH.600905': '三峡能源'
        };
        // 优先从搜索缓存获取
        if (AppState.searchStockCache && AppState.searchStockCache[code]) {
            return AppState.searchStockCache[code];
        }
        return stockNames[code] || code;
    },

    /**
     * Add stock to sidebar list (if not already present)
     * If already present, update the name if a better one is available
     */
    addStockToList(code, name, price) {
        const stockList = document.getElementById('stockList');
        if (!stockList) return;

        // Cache the name
        if (!AppState.searchStockCache) AppState.searchStockCache = {};
        if (name && name !== code) {
            AppState.searchStockCache[code] = name;
        }

        // Check if already in list
        const existing = stockList.querySelector(`[data-code="${code}"]`);
        if (existing) {
            // Update name if we have a better one
            if (name && name !== code) {
                const nameEl = existing.querySelector('.stock-name');
                if (nameEl && (nameEl.textContent === code || nameEl.textContent === '未知')) {
                    nameEl.textContent = name;
                }
            }
            // Update price if available
            if (price > 0) {
                const priceEl = existing.querySelector('.stock-price');
                if (priceEl) {
                    priceEl.textContent = price.toFixed(2);
                }
            }
            return;
        }

        // Create new stock item
        const item = document.createElement('div');
        item.className = 'stock-item';
        item.dataset.code = code;
        item.innerHTML = `
            <span class="stock-name">${name || code}</span>
            <span class="stock-code">${code}</span>
            <span class="stock-price" id="price-${code}">${price > 0 ? price.toFixed(2) : '-'}</span>
            <button class="stock-delete-btn" title="删除股票">✕</button>
        `;

        // Bind click event for stock item
        item.addEventListener('click', () => {
            this.loadStock(code);
            document.querySelectorAll('.stock-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
        });
        
        // Bind click event for delete button
        const deleteBtn = item.querySelector('.stock-delete-btn');
        if (deleteBtn) {
            deleteBtn.addEventListener('click', (e) => {
                e.stopPropagation(); // Prevent stock item click
                StockManager.deleteStock(code);
            });
        }

        // Add to list (at the top)
        stockList.insertBefore(item, stockList.firstChild);
    },

    /**
     * Update indicators state
     */
    updateIndicators() {
        const overlay = [];
        const independent = [];

        document.querySelectorAll('.indicator-checkbox input[name="overlay"]:checked').forEach(cb => {
            overlay.push(cb.value);
        });

        document.querySelectorAll('.indicator-checkbox input[name="independent"]:checked').forEach(cb => {
            independent.push(cb.value);
        });

        AppState.indicators.overlay = overlay;
        AppState.indicators.independent = independent;

        // Reload indicators
        IndicatorManager.loadIndicators(AppState.currentStock, AppState.currentPeriod);
    },

    /**
     * Update indicator parameters
     */
    updateIndicatorParams(id, value) {
        switch (id) {
            case 'maPeriods':
                AppState.indicatorParams.MA = value.split(',').map(Number);
                break;
            case 'emaPeriods':
                AppState.indicatorParams.EMA = value.split(',').map(Number);
                break;
            case 'macdParams':
                AppState.indicatorParams.MACD = value.split(',').map(Number);
                break;
            case 'rsiPeriod':
                AppState.indicatorParams.RSI = [Number(value)];
                break;
            case 'kdjParams':
                AppState.indicatorParams.KDJ = value.split(',').map(Number);
                break;
            case 'bollParams':
                AppState.indicatorParams.BOLL = value.split(',').map(Number);
                break;
            case 'sarParams':
                AppState.indicatorParams.SAR = value.split(',').map(Number);
                break;
            case 'atrPeriod':
                AppState.indicatorParams.ATR = [Number(value)];
                break;
            case 'wrPeriod':
                AppState.indicatorParams.WR = [Number(value)];
                break;
            case 'cciPeriod':
                AppState.indicatorParams.CCI = [Number(value)];
                break;
            case 'dmiParams':
                AppState.indicatorParams.DMI = value.split(',').map(Number);
                break;
            case 'biasPeriods':
                AppState.indicatorParams.BIAS = value.split(',').map(Number);
                break;
            case 'trixParams':
                AppState.indicatorParams.TRIX = value.split(',').map(Number);
                break;
            case 'dmaParams':
                AppState.indicatorParams.DMA = value.split(',').map(Number);
                break;
            case 'rocParams':
                AppState.indicatorParams.ROC = value.split(',').map(Number);
                break;
        }

        // Reload indicators
        IndicatorManager.loadIndicators(AppState.currentStock, AppState.currentPeriod);
    }
};

// Stock Manager - handles stock deletion
const StockManager = {
    /**
     * Delete a stock with confirmation dialog
     * @param {string} code - Stock code to delete (e.g., "SH.601138")
     */
    async deleteStock(code) {
        // Get stock name for display
        const stockName = StockSelector.getStockName(code);
        
        // Update modal content
        document.getElementById('deleteStockName').textContent = stockName;
        document.getElementById('deleteStockCode').textContent = code;
        
        // Show loading while fetching stats
        const statsList = document.getElementById('deleteStatsList');
        statsList.innerHTML = '<li>正在加载数据统计...</li>';
        
        // Show modal
        const modal = document.getElementById('deleteStockModal');
        modal.style.display = 'flex';
        
        // Fetch data stats
        try {
            const statsRes = await Utils.apiRequest(`/api/data_stats/${encodeURIComponent(code)}`);
            if (statsRes.code === 0 && statsRes.data) {
                const stats = statsRes.data;
                statsList.innerHTML = '';
                
                // Display data stats
                if (stats.kline_count > 0) {
                    statsList.innerHTML += `<li>K线数据: ${stats.kline_count} 条</li>`;
                }
                if (stats.fetch_log_count > 0) {
                    statsList.innerHTML += `<li>获取记录: ${stats.fetch_log_count} 条</li>`;
                }
                if (stats.backtest_count > 0) {
                    statsList.innerHTML += `<li>回测结果: ${stats.backtest_count} 条</li>`;
                }
                if (stats.trade_count > 0) {
                    statsList.innerHTML += `<li>交易记录: ${stats.trade_count} 条</li>`;
                }
                
                if (statsList.innerHTML === '') {
                    statsList.innerHTML = '<li>暂无缓存数据</li>';
                }
            }
        } catch (err) {
            console.error('Failed to fetch data stats:', err);
            statsList.innerHTML = '<li>无法获取数据统计</li>';
        }
        
        // Setup event handlers
        const confirmBtn = document.getElementById('confirmDeleteStock');
        const cancelBtn = document.getElementById('cancelDeleteStock');
        const closeBtn = document.getElementById('closeDeleteModal');
        
        // Remove old event listeners by cloning
        const newConfirmBtn = confirmBtn.cloneNode(true);
        const newCancelBtn = cancelBtn.cloneNode(true);
        const newCloseBtn = closeBtn.cloneNode(true);
        confirmBtn.parentNode.replaceChild(newConfirmBtn, confirmBtn);
        cancelBtn.parentNode.replaceChild(newCancelBtn, cancelBtn);
        closeBtn.parentNode.replaceChild(newCloseBtn, closeBtn);
        
        // Cancel button
        newCancelBtn.addEventListener('click', () => {
            modal.style.display = 'none';
        });
        
        // Close button
        newCloseBtn.addEventListener('click', () => {
            modal.style.display = 'none';
        });
        
        // Confirm button
        newConfirmBtn.addEventListener('click', async () => {
            // Disable button to prevent double-click
            newConfirmBtn.disabled = true;
            newConfirmBtn.textContent = '删除中...';
            
            try {
                const res = await Utils.apiRequest(`/api/stocks/${encodeURIComponent(code)}`, {
                    method: 'DELETE'
                });
                
                if (res.code === 0) {
                    Utils.showToast(`股票 ${stockName} (${code}) 已成功删除`, 'success');
                    
                    // Remove from stock list
                    const stockItem = document.querySelector(`.stock-item[data-code="${code}"]`);
                    if (stockItem) {
                        stockItem.remove();
                    }
                    
                    // If deleted stock was the current stock, switch to another one
                    if (AppState.currentStock === code) {
                        const firstStock = document.querySelector('.stock-item');
                        if (firstStock) {
                            const nextCode = firstStock.dataset.code;
                            StockSelector.loadStock(nextCode);
                            firstStock.classList.add('active');
                        } else {
                            // No stocks left
                            AppState.currentStock = '';
                            document.getElementById('stockCodeInput').value = '';
                            document.getElementById('chartStockName').textContent = '未选择股票';
                            document.getElementById('chartStockCode').textContent = '';
                        }
                    }
                } else {
                    Utils.showToast(`删除失败: ${res.error || '未知错误'}`, 'error');
                }
            } catch (err) {
                console.error('Delete stock error:', err);
                Utils.showToast(`删除失败: ${err.message}`, 'error');
            } finally {
                modal.style.display = 'none';
                newConfirmBtn.disabled = false;
                newConfirmBtn.textContent = '确认删除';
            }
        });
        
        // Click outside to close
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    }
};

// One-click operations
const OneClickOps = {
    init() {
        // 一键获取数据
        document.getElementById('fetchDataBtn')?.addEventListener('click', () => this.fetchAllData());
        // 一键回测
        document.getElementById('runAllBacktestBtn')?.addEventListener('click', () => this.backtestAll());
        // 统计分析（跳转到统计页面）
        document.getElementById('runAnalyzeBtn')?.addEventListener('click', () => {
            NavigationManager.showPage('stats');
            if (typeof statsManager !== 'undefined') {
                statsManager.currentCode = AppState.currentStock;
                const sel = document.getElementById('statsStockCode');
                if (sel) sel.value = AppState.currentStock;
            }
        });
        // 添加叠加股票
        document.getElementById('addOverlayBtn')?.addEventListener('click', () => this.addOverlayStock());
        // 叠加模式切换
        document.getElementById('overlayMode')?.addEventListener('change', (e) => {
            if (typeof KLineManager !== 'undefined') {
                KLineManager.updateOverlayMode(e.target.value);
            }
        });
    },

    async fetchAllData() {
        Utils.showLoading('正在获取所有股票数据（按优先级：日线→周期→分钟）...');
        try {
            const res = await Utils.apiRequest('/api/fetch_all', {
                method: 'POST',
                body: JSON.stringify({
                    // 按优先级排序：日线→周线→月线→季线→年线→分钟（从大到小）
                    kline_types: [
                        'K_DAY',       // 日线（最高优先级）
                        'K_WEEK',      // 周线
                        'K_MON',       // 月线
                        'K_QUARTER',   // 季线
                        'K_YEAR',      // 年线
                        'K_60M',       // 60分钟
                        'K_30M',       // 30分钟
                        'K_15M',       // 15分钟
                        'K_10M',       // 10分钟
                        'K_5M',        // 5分钟
                        'K_3M',        // 3分钟
                        'K_1M',        // 1分钟
                    ],
                    start: new Date(Date.now() - 365 * 86400000).toISOString().split('T')[0],
                    end: new Date().toISOString().split('T')[0]
                })
            });
            if (res.code === 0) {
                Utils.showToast(`数据获取已启动，共 ${res.total} 只股票，按优先级获取12种K线`, 'success');
                // 进度会通过WebSocket实时推送，不需要轮询
            } else {
                Utils.showToast(res.error || '获取失败', 'error');
            }
        } catch (err) {
            Utils.showToast('获取数据失败: ' + err.message, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    async pollFetchStatus() {
        const poll = async () => {
            try {
                const res = await Utils.apiRequest('/api/fetch_status');
                if (res.code === 0) {
                    const s = res.data;
                    if (s.running) {
                        Utils.showToast(`获取中: ${s.current} (${s.progress}/${s.total})`, 'info');
                        setTimeout(poll, 3000);
                    } else {
                        Utils.showToast(`数据获取完成！${s.errors.length > 0 ? '有 ' + s.errors.length + ' 个错误' : ''}`, 
                                      s.errors.length > 0 ? 'warning' : 'success');
                    }
                }
            } catch (err) {
                console.error('Poll fetch status error:', err);
            }
        };
        setTimeout(poll, 2000);
    },

    async backtestAll() {
        Utils.showLoading('正在运行一键回测...');
        try {
            const res = await Utils.apiRequest('/api/backtest_all', {
                method: 'POST',
                body: JSON.stringify({
                    strategy: 'ma_cross',
                    kline_type: 'K_DAY',
                    params: { short_window: 5, long_window: 20 }
                })
            });
            if (res.code === 0) {
                Utils.showToast(`一键回测已启动，共 ${res.total} 只股票`, 'success');
                // 进度会通过WebSocket实时推送，不需要轮询
            } else {
                Utils.showToast(res.error || '回测失败', 'error');
            }
        } catch (err) {
            Utils.showToast('一键回测失败: ' + err.message, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    async pollBacktestStatus() {
        const poll = async () => {
            try {
                const res = await Utils.apiRequest('/api/backtest_status');
                if (res.code === 0) {
                    const s = res.data;
                    if (s.running) {
                        Utils.showToast(`回测中: ${s.current} (${s.progress}/${s.total})`, 'info');
                        setTimeout(poll, 3000);
                    } else {
                        Utils.showToast(`一键回测完成！${s.errors.length > 0 ? '有 ' + s.errors.length + ' 个错误' : ''}`,
                                      s.errors.length > 0 ? 'warning' : 'success');
                    }
                }
            } catch (err) {
                console.error('Poll backtest status error:', err);
            }
        };
        setTimeout(poll, 2000);
    },

    addOverlayStock() {
        const code = prompt('请输入要叠加的股票代码 (如 SZ.002594):');
        if (!code || code === AppState.currentStock) return;

        // 显示叠加控制栏
        const controls = document.getElementById('overlayControls');
        if (controls) controls.style.display = 'flex';

        // 添加 chip
        const chips = document.getElementById('overlayChips');
        if (chips) {
            const chip = document.createElement('span');
            chip.className = 'overlay-chip';
            chip.dataset.code = code;
            chip.innerHTML = `${code} <span class="remove-btn" onclick="this.parentElement.remove();OneClickOps.updateOverlay();">✕</span>`;
            chips.appendChild(chip);
        }

        // 加载叠加数据
        if (typeof KLineManager !== 'undefined') {
            KLineManager.addOverlaySeries(code);
        }
    },

    updateOverlay() {
        const chips = document.querySelectorAll('#overlayChips .overlay-chip');
        const codes = Array.from(chips).map(c => c.dataset.code);
        if (codes.length === 0) {
            const controls = document.getElementById('overlayControls');
            if (controls) controls.style.display = 'none';
        }
        if (typeof KLineManager !== 'undefined') {
            KLineManager.syncOverlaySeries(codes);
        }
    }
};

// Initialize application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    console.log('Initializing Quant Backtest Platform...');

    // Initialize managers
    NavigationManager.init();
    StockSelector.init();
    WebSocketManager.init();
    OneClickOps.init();

    // Initialize indicator registry (T03)
    if (typeof IndicatorRegistry !== 'undefined') {
        IndicatorRegistry.init();
    }

    // Update current time
    setInterval(() => {
        const now = new Date();
        const el = document.getElementById('currentTime');
        if (el) el.textContent = now.toLocaleString('zh-CN');
    }, 1000);

    console.log('Application initialized');
});