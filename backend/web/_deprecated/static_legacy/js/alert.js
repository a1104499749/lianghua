/**
 * 预警组件 - alert.js
 * 负责管理预警规则和显示预警历史
 */

const AlertManager = {
    rules: [],
    alertHistory: [],
    isInitialized: false,

    /**
     * Initialize alert component
     */
    init() {
        if (this.isInitialized) return;

        this.bindEvents();
        this.loadRules();
        this.isInitialized = true;
    },

    /**
     * Bind events
     */
    bindEvents() {
        // Create alert button
        document.getElementById('createAlertBtn')?.addEventListener('click', () => {
            this.showCreateModal();
        });

        // Close modal
        document.getElementById('closeAlertModal')?.addEventListener('click', () => {
            this.hideCreateModal();
        });

        // Cancel button
        document.getElementById('cancelAlertBtn')?.addEventListener('click', () => {
            this.hideCreateModal();
        });

        // Save button
        document.getElementById('saveAlertBtn')?.addEventListener('click', () => {
            this.saveRule();
        });

        // Clear history button
        document.getElementById('clearHistoryBtn')?.addEventListener('click', () => {
            this.clearHistory();
        });

        // Close modal on overlay click
        document.getElementById('alertModal')?.addEventListener('click', (e) => {
            if (e.target.id === 'alertModal') {
                this.hideCreateModal();
            }
        });
    },

    /**
     * Show create alert modal
     */
    showCreateModal() {
        const modal = document.getElementById('alertModal');
        if (modal) {
            modal.style.display = 'flex';
            // Set default stock code
            document.getElementById('alertStockCode').value = AppState.currentStock;
        }
    },

    /**
     * Hide create alert modal
     */
    hideCreateModal() {
        const modal = document.getElementById('alertModal');
        if (modal) {
            modal.style.display = 'none';
            this.resetForm();
        }
    },

    /**
     * Reset form
     */
    resetForm() {
        document.getElementById('alertStockCode').value = '';
        document.getElementById('alertRuleName').value = '';
        document.getElementById('alertPeriod').value = 'day';
        document.getElementById('condIndicator').value = 'MA';
        document.getElementById('condOperator').value = '>';
        document.getElementById('condValue').value = '';
        document.querySelector('input[name="logic"][value="AND"]').checked = true;
    },

    /**
     * Load alert rules from API
     */
    async loadRules() {
        try {
            const data = await Utils.apiRequest('/api/alert/rules');

            if (data.error) {
                console.error('Failed to load alert rules:', data.error);
                return;
            }

            this.rules = data.rules || [];
            this.renderRules();

        } catch (error) {
            console.error('Failed to load alert rules:', error);
        }
    },

    /**
     * Save alert rule
     */
    async saveRule() {
        // Get form values
        const stockCode = document.getElementById('alertStockCode').value.trim();
        const ruleName = document.getElementById('alertRuleName').value.trim();
        const period = document.getElementById('alertPeriod').value;
        const indicator = document.getElementById('condIndicator').value;
        const operator = document.getElementById('condOperator').value;
        const value = document.getElementById('condValue').value.trim();
        const logic = document.querySelector('input[name="logic"]:checked').value;

        // Validate
        if (!stockCode) {
            Utils.showToast('请输入股票代码', 'error');
            return;
        }

        if (!ruleName) {
            Utils.showToast('请输入规则名称', 'error');
            return;
        }

        if (!value && operator !== 'cross_above' && operator !== 'cross_below') {
            Utils.showToast('请输入比较值', 'error');
            return;
        }

        // Build rule object
        const rule = {
            code: stockCode,
            name: ruleName,
            period: period,
            conditions: [{
                indicator: indicator,
                operator: operator,
                value: value
            }],
            logic: logic,
            enabled: true
        };

        try {
            Utils.showLoading('正在保存规则...');

            const data = await Utils.apiRequest('/api/alert/rule', {
                method: 'POST',
                body: JSON.stringify(rule)
            });

            if (data.error) {
                throw new Error(data.error);
            }

            // Add to local list
            this.rules.push({
                ...rule,
                id: data.rule_id || Date.now().toString(),
                created_at: new Date().toISOString()
            });

            this.renderRules();
            this.hideCreateModal();

            Utils.showToast('预警规则已创建', 'success');

        } catch (error) {
            console.error('Failed to save alert rule:', error);
            Utils.showToast(`保存失败: ${error.message}`, 'error');
        } finally {
            Utils.hideLoading();
        }
    },

    /**
     * Delete alert rule
     */
    async deleteRule(ruleId) {
        if (!confirm('确定要删除此预警规则吗？')) {
            return;
        }

        try {
            const data = await Utils.apiRequest(`/api/alert/rule/${ruleId}`, {
                method: 'DELETE'
            });

            if (data.error) {
                throw new Error(data.error);
            }

            // Remove from local list
            this.rules = this.rules.filter(rule => rule.id !== ruleId);
            this.renderRules();

            Utils.showToast('规则已删除', 'success');

        } catch (error) {
            console.error('Failed to delete alert rule:', error);
            Utils.showToast(`删除失败: ${error.message}`, 'error');
        }
    },

    /**
     * Toggle alert rule enabled/disabled
     */
    async toggleRule(ruleId) {
        const rule = this.rules.find(r => r.id === ruleId);
        if (!rule) return;

        try {
            const data = await Utils.apiRequest(`/api/alert/rule/${ruleId}/toggle`, {
                method: 'PUT'
            });

            if (data.error) {
                throw new Error(data.error);
            }

            // Update local state
            rule.enabled = !rule.enabled;
            this.renderRules();

            Utils.showToast(rule.enabled ? '规则已启用' : '规则已禁用', 'success');

        } catch (error) {
            console.error('Failed to toggle alert rule:', error);
            Utils.showToast(`操作失败: ${error.message}`, 'error');
        }
    },

    /**
     * Render alert rules table
     */
    renderRules() {
        const tbody = document.getElementById('alertRulesBody');
        const countSpan = document.getElementById('rulesCount');

        if (!tbody) return;

        tbody.innerHTML = '';

        if (this.rules.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align: center; color: var(--text-muted); padding: 40px;">
                        暂无预警规则，点击"创建预警"按钮添加
                    </td>
                </tr>
            `;
            if (countSpan) countSpan.textContent = '0条规则';
            return;
        }

        this.rules.forEach(rule => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <span class="stock-code">${rule.code}</span>
                </td>
                <td>${rule.name}</td>
                <td>${this.formatCondition(rule.conditions)}</td>
                <td>
                    <label class="toggle-switch">
                        <input type="checkbox" ${rule.enabled ? 'checked' : ''} 
                               onchange="AlertManager.toggleRule('${rule.id}')">
                        <span class="toggle-slider"></span>
                    </label>
                </td>
                <td>${this.formatDate(rule.created_at)}</td>
                <td>
                    <button class="btn btn-danger btn-sm" onclick="AlertManager.deleteRule('${rule.id}')">
                        删除
                    </button>
                </td>
            `;
            tbody.appendChild(row);
        });

        if (countSpan) countSpan.textContent = `${this.rules.length}条规则`;
    },

    /**
     * Format condition for display
     */
    formatCondition(conditions) {
        if (!conditions || conditions.length === 0) return '-';

        return conditions.map(cond => {
            const indicator = cond.indicator || '';
            const operator = this.getOperatorSymbol(cond.operator);
            const value = cond.value || '';
            return `${indicator} ${operator} ${value}`;
        }).join(' AND ');
    },

    /**
     * Get operator symbol
     */
    getOperatorSymbol(operator) {
        const symbols = {
            '>': '大于',
            '<': '小于',
            '>=': '大于等于',
            '<=': '小于等于',
            '==': '等于',
            'cross_above': '上穿',
            'cross_below': '下穿'
        };
        return symbols[operator] || operator;
    },

    /**
     * Format date
     */
    formatDate(dateStr) {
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
     * Add alert to history
     */
    addAlertToHistory(alertData) {
        const alert = {
            id: Date.now().toString(),
            code: alertData.code || '-',
            rule_name: alertData.rule_name || '未知规则',
            trigger_time: alertData.trigger_time || new Date().toISOString(),
            trigger_data: alertData.trigger_data || {}
        };

        this.alertHistory.unshift(alert);

        // Keep only last 50 alerts
        if (this.alertHistory.length > 50) {
            this.alertHistory = this.alertHistory.slice(0, 50);
        }

        this.renderHistory();
    },

    /**
     * Render alert history
     */
    renderHistory() {
        const container = document.getElementById('alertHistoryList');
        if (!container) return;

        if (this.alertHistory.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">🔕</span>
                    <p>暂无预警记录</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.alertHistory.map(alert => `
            <div class="alert-item">
                <div class="alert-item-info">
                    <div class="alert-item-title">${alert.rule_name}</div>
                    <div class="alert-item-code">${alert.code}</div>
                </div>
                <div class="alert-item-time">${this.formatDate(alert.trigger_time)}</div>
            </div>
        `).join('');
    },

    /**
     * Clear alert history
     */
    clearHistory() {
        if (!confirm('确定要清空预警历史吗？')) {
            return;
        }

        this.alertHistory = [];
        this.renderHistory();
        Utils.showToast('历史已清空', 'success');
    },

    /**
     * Destroy component
     */
    destroy() {
        this.rules = [];
        this.alertHistory = [];
        this.isInitialized = false;
    }
};