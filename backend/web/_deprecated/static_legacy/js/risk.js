/**
 * 风控设置管理
 * - 加载/保存风控配置
 * - 预设方案切换
 * - 表单联动
 */

const RiskManager = {
    config: null,

    init() {
        this.bindEvents();
        this.loadConfig();
    },

    bindEvents() {
        // 预设方案按钮
        document.querySelectorAll('.preset-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const preset = e.target.dataset.preset;
                this.applyPreset(preset);
            });
        });

        // 止损类型切换
        const stopLossType = document.getElementById('riskStopLossType');
        if (stopLossType) {
            stopLossType.addEventListener('change', (e) => {
                this.toggleStopLossFields(e.target.value);
            });
        }

        // 保存配置
        const saveBtn = document.getElementById('saveRiskConfig');
        if (saveBtn) {
            saveBtn.addEventListener('click', () => this.saveConfig());
        }

        // 重置配置
        const resetBtn = document.getElementById('resetRiskConfig');
        if (resetBtn) {
            resetBtn.addEventListener('click', () => this.resetConfig());
        }
    },

    async loadConfig() {
        try {
            const response = await fetch('/api/risk/config');
            const data = await response.json();

            if (data.success) {
                this.config = data.data;
                this.populateForm(this.config);
            }
        } catch (error) {
            console.error('加载风控配置失败:', error);
        }
    },

    populateForm(config) {
        // 止损设置
        this.setChecked('riskStopLossEnabled', config.stop_loss_enabled);
        this.setSelectValue('riskStopLossType', config.stop_loss_type);
        this.setInputValue('riskStopLossPct', config.stop_loss_pct * 100);
        this.setInputValue('riskTrailingPct', config.trailing_pct * 100);
        this.setInputValue('riskAtrMultiplier', config.atr_multiplier);
        this.setInputValue('riskTimeStopDays', config.time_stop_days);

        // 止盈设置
        this.setChecked('riskTakeProfitEnabled', config.take_profit_enabled);
        this.setSelectValue('riskTakeProfitType', config.take_profit_type);
        this.setInputValue('riskTakeProfitPct', config.take_profit_pct * 100);

        // 仓位管理
        this.setSelectValue('riskPositionSizerType', config.position_sizer_type);
        this.setInputValue('riskFixedPositionPct', config.fixed_position_pct * 100);

        // 回撤控制
        this.setInputValue('riskMaxDrawdownPct', config.max_drawdown_pct * 100);
        this.setInputValue('riskConsecutiveLossLimit', config.consecutive_loss_limit);
        this.setInputValue('riskCooldownDays', config.cooldown_days);

        // 集中度控制
        this.setInputValue('riskMaxSinglePosition', config.max_single_position * 100);

        // 更新字段显示
        this.toggleStopLossFields(config.stop_loss_type);
    },

    collectFormData() {
        return {
            stop_loss_enabled: this.isChecked('riskStopLossEnabled'),
            stop_loss_type: this.getSelectValue('riskStopLossType'),
            stop_loss_pct: this.getInputValue('riskStopLossPct') / 100,
            trailing_pct: this.getInputValue('riskTrailingPct') / 100,
            atr_multiplier: this.getInputValue('riskAtrMultiplier'),
            time_stop_days: this.getInputValue('riskTimeStopDays'),

            take_profit_enabled: this.isChecked('riskTakeProfitEnabled'),
            take_profit_type: this.getSelectValue('riskTakeProfitType'),
            take_profit_pct: this.getInputValue('riskTakeProfitPct') / 100,

            position_sizer_type: this.getSelectValue('riskPositionSizerType'),
            fixed_position_pct: this.getInputValue('riskFixedPositionPct') / 100,

            max_drawdown_pct: this.getInputValue('riskMaxDrawdownPct') / 100,
            consecutive_loss_limit: this.getInputValue('riskConsecutiveLossLimit'),
            cooldown_days: this.getInputValue('riskCooldownDays'),

            max_single_position: this.getInputValue('riskMaxSinglePosition') / 100,
        };
    },

    async saveConfig() {
        try {
            const formData = this.collectFormData();
            const response = await fetch('/api/risk/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(formData)
            });

            const data = await response.json();
            if (data.success) {
                this.showToast('风控配置已保存', 'success');
            } else {
                this.showToast('保存失败: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('保存风控配置失败:', error);
            this.showToast('保存失败', 'error');
        }
    },

    async resetConfig() {
        if (!confirm('确定要重置为默认配置吗？')) return;

        try {
            const response = await fetch('/api/risk/reset', { method: 'POST' });
            const data = await response.json();

            if (data.success) {
                this.showToast('已重置为默认配置', 'success');
                await this.loadConfig();
            }
        } catch (error) {
            console.error('重置配置失败:', error);
            this.showToast('重置失败', 'error');
        }
    },

    async applyPreset(presetName) {
        try {
            const response = await fetch('/api/risk/apply_preset', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ preset: presetName })
            });

            const data = await response.json();
            if (data.success) {
                // 更新按钮状态
                document.querySelectorAll('.preset-btn').forEach(btn => {
                    btn.classList.toggle('active', btn.dataset.preset === presetName);
                });

                // 重新加载配置
                await this.loadConfig();
                this.showToast(data.message, 'success');
            } else {
                this.showToast('应用预设失败: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('应用预设失败:', error);
            this.showToast('应用预设失败', 'error');
        }
    },

    toggleStopLossFields(type) {
        const fields = {
            'fixed': 'stopLossPctGroup',
            'trailing': 'trailingPctGroup',
            'atr': 'atrMultiplierGroup',
            'time': 'timeStopDaysGroup'
        };

        // 隐藏所有
        Object.values(fields).forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.display = 'none';
        });

        // 显示当前类型
        const showId = fields[type];
        if (showId) {
            const el = document.getElementById(showId);
            if (el) el.style.display = 'block';
        }
    },

    // 工具方法
    setInputValue(id, value) {
        const el = document.getElementById(id);
        if (el) el.value = value;
    },

    getInputValue(id) {
        const el = document.getElementById(id);
        return el ? parseFloat(el.value) || 0 : 0;
    },

    setSelectValue(id, value) {
        const el = document.getElementById(id);
        if (el) el.value = value;
    },

    getSelectValue(id) {
        const el = document.getElementById(id);
        return el ? el.value : '';
    },

    setChecked(id, checked) {
        const el = document.getElementById(id);
        if (el) el.checked = checked;
    },

    isChecked(id) {
        const el = document.getElementById(id);
        return el ? el.checked : false;
    },

    showToast(message, type = 'info') {
        // 简单的提示实现
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        toast.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 12px 24px;
            background: ${type === 'success' ? 'var(--success-color)' : type === 'error' ? 'var(--danger-color)' : 'var(--primary-color)'};
            color: white;
            border-radius: 6px;
            z-index: 10000;
            animation: fadeIn 0.3s;
        `;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.animation = 'fadeOut 0.3s';
            setTimeout(() => toast.remove(), 300);
        }, 2000);
    }
};

// 页面加载后初始化
document.addEventListener('DOMContentLoaded', () => {
    RiskManager.init();
});
