/**
 * SmartContextPanel — monitor 领域 Smart Context（接入真实 API）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §8.6
 *
 * 内容：Alert Dashboard
 *   - 关键指标（总规则/启用/今日触发）
 *   - 今日触发 TOP3（时间/规则名/代码）
 *   - 操作按钮
 *
 * 关键操作：添加到K线叠加 / 新建规则 / 一键静默
 */

import type { SmartContextProps } from '@shared/config/smartContextRegistry';
import { Bell, Loader2 } from 'lucide-react';
import { useAlertLogs, useAlertStats } from '../hooks';

export const SmartContextPanel: React.FC<SmartContextProps> = ({ symbol, onAction }) => {
  const { data: stats, isLoading: statsLoading, error: statsError } = useAlertStats();
  const { data: logsResp, isLoading: logsLoading, error: logsError } = useAlertLogs({ limit: 3 });

  const topLogs = logsResp?.logs?.slice(0, 3) ?? [];

  return (
    <div className="flex h-auto w-full flex-col gap-2 p-2">
      <div className="flex items-center gap-2 rounded-md border border-border bg-deep-space/40 p-2">
        <Bell className="h-4 w-4 text-quantum-orange" />
        <div className="flex flex-col">
          <span className="font-display text-xs font-semibold">告警仪表盘</span>
          <span className="font-mono text-[10px] text-text-secondary">{symbol}</span>
        </div>
      </div>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">关键指标</span>
          {statsLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {statsError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{statsError instanceof Error ? statsError.message : '未知错误'}
          </div>
        ) : stats ? (
          <div className="grid grid-cols-3 gap-1.5 font-mono text-[10px]">
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{stats.total_rules}</span>
              <span className="text-[9px] text-text-secondary">总规则</span>
            </div>
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold text-text-primary">{stats.enabled_rules}</span>
              <span className="text-[9px] text-text-secondary">启用</span>
            </div>
            <div className="flex flex-col items-center rounded bg-deep-space-2/40 px-1 py-1">
              <span className="text-sm font-semibold color-up">{stats.today_triggers}</span>
              <span className="text-[9px] text-text-secondary">今日触发</span>
            </div>
          </div>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <section className="rounded-md border border-border bg-deep-space/40 p-2">
        <div className="mb-1 flex items-center justify-between border-b border-border pb-1">
          <span className="font-display text-[10px] font-semibold text-text-secondary">今日触发 TOP3</span>
          {logsLoading && <Loader2 className="h-3 w-3 animate-spin text-text-secondary" />}
        </div>
        {logsError ? (
          <div className="py-2 text-center text-[10px] text-down">
            加载失败：{logsError instanceof Error ? logsError.message : '未知错误'}
          </div>
        ) : topLogs.length > 0 ? (
          <ul className="flex flex-col gap-0.5 font-mono text-[10px]">
            {topLogs.map((log, idx) => {
              const time = log.trigger_time
                ? new Date(log.trigger_time).toLocaleTimeString('zh-CN', {
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : '--:--';
              return (
                <li key={log.log_id ?? idx} className="flex items-center gap-2">
                  <span className="text-text-secondary">{time}</span>
                  <span className="flex-1 truncate text-text-primary">{log.rule_name}</span>
                  <span className="text-text-secondary">{log.code}</span>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="py-2 text-center text-[10px] text-text-secondary">暂无数据</div>
        )}
      </section>

      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => onAction?.('add-to-kline-overlay', { symbol, alert: true })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          + 叠K线
        </button>
        <button
          type="button"
          onClick={() => onAction?.('create-alert-rule', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          新建规则
        </button>
        <button
          type="button"
          onClick={() => onAction?.('mute-all', { symbol })}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:border-quantum-orange/50 hover:text-quantum-orange"
        >
          一键静默
        </button>
      </div>
    </div>
  );
};

export default SmartContextPanel;
