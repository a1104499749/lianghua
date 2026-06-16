/**
 * StatusBar — 底部状态栏（市场状态 + 系统通知）
 *
 * 依据 06 文档 §4.5：32px 高
 */

import { cn } from '@shared/utils/cn';
import { CircleDot } from 'lucide-react';
import { useEffect, useState } from 'react';

const NOTIFICATIONS = [
  { time: '14:32', level: 'info', text: 'SH.600000 收盘 12.34 (+1.23%)' },
  { time: '14:30', level: 'warn', text: '回测 task-001 完成, Sharpe=1.85' },
  { time: '14:28', level: 'info', text: '因子库新增 momentum_12m' },
];

export function StatusBar() {
  const [marketOpen, setMarketOpen] = useState(false);
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    // 简化：周一~周五 9:30-15:00 视为开盘（实际由后端推送）
    const minutes = now.getHours() * 60 + now.getMinutes();
    const day = now.getDay();
    setMarketOpen(day >= 1 && day <= 5 && minutes >= 9 * 60 + 30 && minutes < 15 * 60);
    return () => clearInterval(id);
  }, [now]);

  return (
    <footer
      className={cn(
        'flex h-statusbar items-center justify-between border-t border-border',
        'bg-deep-space/80 px-4 text-xs text-text-secondary backdrop-blur',
      )}
    >
      {/* 左：市场状态 */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-1.5">
          <CircleDot
            className={cn('h-3 w-3', marketOpen ? 'text-quantum-growth animate-glow-pulse' : 'text-text-secondary')}
          />
          <span className="font-mono">{marketOpen ? '市场开盘' : '市场收盘'}</span>
        </div>
        <span className="font-mono">{now.toLocaleTimeString('zh-CN', { hour12: false })}</span>
        <span className="font-mono">v0.1.0</span>
      </div>

      {/* 右：滚动通知 */}
      <div className="flex max-w-md items-center gap-3 overflow-hidden">
        {NOTIFICATIONS.map((n, i) => (
          <span
            key={i}
            className={cn(
              'flex shrink-0 items-center gap-1.5 rounded px-2 py-0.5 font-mono text-[10px]',
              n.level === 'warn' && 'bg-yellow-500/10 text-yellow-500',
              n.level === 'info' && 'bg-quantum-blue/10 text-quantum-blue-light',
            )}
          >
            {n.time} {n.text}
          </span>
        ))}
      </div>
    </footer>
  );
}
