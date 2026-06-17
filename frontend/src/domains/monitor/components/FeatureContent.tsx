/**
 * FeatureContent — monitor 领域 FeatureContent
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §9.6
 *
 * 内容：告警与监控面板
 *   - 告警统计概览（总规则/启用/今日触发/累计触发）
 *   - 告警规则列表（规则名/类型/阈值/启用状态）
 *   - 实时告警 Feed（时间/规则名/触发价格）
 *
 * 数据层：useAlertStats + useAlertRules + useAlertLogs
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';
import { cn } from '@shared/utils/cn';
import { Bell, Loader2 } from 'lucide-react';
import { useAlertLogs, useAlertRules, useAlertStats } from '../hooks';
import type { AlertLog, AlertRule, AlertRuleType } from '../types';

/** 规则类型中文标签 */
const RULE_TYPE_LABEL: Record<AlertRuleType, string> = {
  price_above: '价格上穿',
  price_below: '价格下穿',
  pct_change: '涨跌幅',
  volume_spike: '量能放大',
  rsi_overbought: 'RSI 超买',
  rsi_oversold: 'RSI 超卖',
  macd_cross: 'MACD 金叉',
};

/** 格式化阈值 */
function fmtThreshold(rule: AlertRule): string {
  switch (rule.rule_type) {
    case 'price_above':
    case 'price_below':
      return rule.threshold.toFixed(2);
    case 'pct_change':
      return `${(rule.threshold * 100).toFixed(1)}%`;
    case 'volume_spike':
      return `${rule.threshold.toFixed(1)}x`;
    case 'rsi_overbought':
    case 'rsi_oversold':
      return rule.threshold.toFixed(0);
    case 'macd_cross':
      return rule.threshold.toFixed(2);
    default:
      return rule.threshold.toString();
  }
}

/** 格式化时间（ISO → HH:mm:ss） */
function fmtTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString('zh-CN', { hour12: false });
  } catch {
    return iso;
  }
}

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => {
  // 数据层
  const { data: stats, isLoading: statsLoading, error: statsError } = useAlertStats();
  const { data: rulesResp, isLoading: rulesLoading, error: rulesError } = useAlertRules(
    symbol ? { code: symbol } : undefined,
  );
  const { data: logsResp, isLoading: logsLoading, error: logsError } = useAlertLogs(
    symbol ? { code: symbol, limit: 50 } : { limit: 50 },
  );

  const rules = rulesResp?.rules ?? [];
  const logs = logsResp?.logs ?? [];

  // 统计卡片
  const statsItems = stats
    ? [
        { label: '总规则', value: stats.total_rules, color: 'text-text-primary' },
        { label: '启用', value: stats.enabled_rules, color: 'text-up' },
        { label: '今日触发', value: stats.today_triggers, color: 'text-quantum-orange' },
        { label: '累计触发', value: stats.total_triggers, color: 'text-text-secondary' },
      ]
    : [];

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Bell className="h-4 w-4 text-quantum-orange" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">告警与监控</span>
          <span className="font-mono text-[10px] text-text-secondary">
            选中：{symbol ?? '全部'} · 启用 {stats?.enabled_rules ?? 0} / 总 {stats?.total_rules ?? 0}
          </span>
        </div>
      </div>

      {/* 告警统计概览 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">告警统计</span>
          {statsLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {statsError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{statsError instanceof Error ? statsError.message : '未知错误'}
          </div>
        ) : statsItems.length > 0 ? (
          <div className="grid grid-cols-4 gap-1.5 font-mono text-[10px]">
            {statsItems.map((s) => (
              <div key={s.label} className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
                <span className={cn('text-sm font-semibold', s.color)}>{s.value}</span>
                <span className="text-[9px] text-text-secondary">{s.label}</span>
              </div>
            ))}
          </div>
        ) : null}
      </section>

      {/* 告警规则列表 */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">
            告警规则{symbol ? ` · ${symbol}` : ''}
          </span>
          {rulesLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {rulesError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{rulesError instanceof Error ? rulesError.message : '未知错误'}
          </div>
        ) : rules.length > 0 ? (
          <div className="flex flex-col gap-1">
            {rules.map((r) => (
              <div
                key={r.rule_id ?? r.rule_name}
                className="flex items-center justify-between rounded bg-deep-space-2/40 px-2 py-1 font-mono text-[10px]"
              >
                <span className="flex-1 truncate text-text-primary">{r.rule_name}</span>
                <span className="rounded bg-white/10 px-1 text-text-secondary">
                  {RULE_TYPE_LABEL[r.rule_type] ?? r.rule_type}
                </span>
                <span className="ml-1 w-12 text-right text-text-secondary">{fmtThreshold(r)}</span>
                <span
                  className={cn(
                    'ml-1 rounded px-1',
                    r.enabled
                      ? 'bg-up/20 text-up'
                      : 'bg-white/10 text-text-secondary',
                  )}
                >
                  {r.enabled ? '启用' : '暂停'}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无告警规则</div>
        )}
      </section>

      {/* 实时告警 Feed */}
      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1.5 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">实时告警 Feed</span>
          {logsLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {logsError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{logsError instanceof Error ? logsError.message : '未知错误'}
          </div>
        ) : logs.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {logs.map((log: AlertLog) => (
              <li key={log.log_id ?? `${log.rule_id}-${log.trigger_time}`} className="flex items-center gap-2">
                <span className="text-text-secondary">{fmtTime(log.trigger_time)}</span>
                <span className="rounded bg-quantum-orange/20 px-1 text-quantum-orange">
                  {log.rule_name}
                </span>
                <span className="text-text-secondary">{log.code}</span>
                {log.trigger_price !== undefined && (
                  <span className="ml-auto text-text-primary">@{log.trigger_price.toFixed(2)}</span>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无告警日志</div>
        )}
      </section>

      {/* 批量操作 */}
      <div className="flex flex-wrap gap-1.5">
        {['+ 新建规则', '订阅告警', '导出日志', '一键静默'].map((op) => (
          <button
            key={op}
            type="button"
            className="h-auto rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
          >
            {op}
          </button>
        ))}
      </div>
    </div>
  );
};

export default FeatureContent;
