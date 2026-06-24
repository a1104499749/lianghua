/**
 * RightPanel — 右侧栏（两段式）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §6
 *
 * 两段式布局（自适应高度）：
 *   - Section 1: Global Settings + Quick Notes（全局设置 + 快速笔记）
 *   - Section 2: Smart Context（智能上下文，根据 currentDomain 动态切换）
 *
 * 自适应尺寸：w:auto, min:240px, max:360px
 */

import { getSmartContextComponent, type SmartContextProps } from '@shared/config/smartContextRegistry';
import { useLocalStorage } from '@shared/hooks/useLocalStorage';
import { Skeleton } from '@shared/components/ui/Skeleton';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { cn } from '@shared/utils/cn';
import { ChevronLeft, Languages, Moon, Sun, Wifi } from 'lucide-react';
import type React from 'react';
import { Suspense } from 'react';
import { useNavigate } from 'react-router-dom';

export interface RightPanelProps {
  className?: string;
}

export const RightPanel: React.FC<RightPanelProps> = ({ className }) => {
  const visible = useGlobalStore((s) => s.rightPanelVisible);
  const currentDomain = useGlobalStore((s) => s.currentDomain);
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);

  if (!visible) {
    return (
      <aside className="sticky top-16 self-start flex w-12 flex-col items-center justify-center border-l border-border bg-deep-space-2/60">
        <button
          type="button"
          onClick={() => useGlobalStore.getState().setRightPanelVisible(true)}
          className="rounded p-2 text-text-secondary hover:bg-white/5 hover:text-text-primary"
          aria-label="展开右侧栏"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
      </aside>
    );
  }

  return (
    <aside
      className={cn(
        'sticky top-16 self-start flex max-h-[calc(100vh-104px)] w-auto min-w-[240px] max-w-[360px] flex-col gap-2 overflow-y-auto border-l border-border bg-deep-space-2/60 p-2',
        className,
      )}
    >
      {/* Section 1: Global Settings + Notes */}
      <SettingsSection />

      {/* Section 2: Smart Context */}
      <SmartContextContainer domain={currentDomain} symbol={currentSymbol} />
    </aside>
  );
};

/**
 * 全局设置 + 快速笔记区
 */
const SettingsSection: React.FC = () => {
  const [theme, setTheme] = useLocalStorage<'dark' | 'light'>('lianghua:theme', 'dark');
  const [notes, setNotes] = useLocalStorage<string[]>('lianghua:notes', []);
  const [newNote, setNewNote] = useLocalStorage<string>('lianghua:new-note', '');

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('dark', next === 'dark');
      document.documentElement.classList.toggle('light', next === 'light');
    }
  };

  const handleAddNote = () => {
    const trimmed = newNote.trim();
    if (!trimmed) return;
    setNotes((prev) => [trimmed, ...prev].slice(0, 10));
    setNewNote('');
  };

  return (
    <section className="flex h-auto shrink-0 flex-col gap-2 rounded-md border border-border bg-deep-space/40 p-2">
      <span className="font-display text-[10px] font-semibold text-text-secondary">全局设置</span>

      {/* 主题/语言/API 配置 */}
      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={toggleTheme}
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space-2/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        >
          {theme === 'dark' ? <Moon className="h-3 w-3" /> : <Sun className="h-3 w-3" />}
          {theme === 'dark' ? '深色' : '浅色'}
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space-2/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        >
          <Languages className="h-3 w-3" />
          中文
        </button>
        <button
          type="button"
          className="flex h-auto items-center gap-1 rounded border border-border bg-deep-space-2/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
        >
          <Wifi className="h-3 w-3" />
          OpenD
        </button>
      </div>

      {/* 快速笔记 */}
      <div className="flex flex-col gap-1">
        <span className="font-display text-[10px] font-semibold text-text-secondary">快速笔记</span>
        <div className="flex gap-1">
          <input
            type="text"
            value={newNote}
            onChange={(e) => setNewNote(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleAddNote();
            }}
            placeholder="添加笔记..."
            className="h-auto flex-1 rounded border border-border bg-deep-space-2/40 px-2 py-1 text-[10px] text-text-primary placeholder:text-text-secondary focus:border-quantum-blue/50 focus:outline-none"
          />
          <button
            type="button"
            onClick={handleAddNote}
            className="h-auto rounded border border-border bg-deep-space-2/40 px-2 py-1 text-[10px] text-text-secondary transition-colors hover:text-text-primary"
          >
            +
          </button>
        </div>
        <ul className="flex max-h-[120px] flex-col gap-0.5 overflow-y-auto scrollbar-thin">
          {notes.map((note, i) => (
            <li key={i} className="flex items-start gap-1 text-[10px] text-text-primary">
              <span className="shrink-0 text-text-secondary">📌</span>
              <span className="flex-1">{note}</span>
              <button
                type="button"
                onClick={() => setNotes((prev) => prev.filter((_, idx) => idx !== i))}
                className="shrink-0 text-text-secondary hover:text-destructive"
                aria-label="删除笔记"
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
};

/**
 * Smart Context 容器（根据 currentDomain 动态切换）
 */
interface SmartContextContainerProps {
  domain: SmartContextProps['domain'];
  symbol: string;
}

const SmartContextContainer: React.FC<SmartContextContainerProps> = ({ domain, symbol }) => {
  const descriptor = getSmartContextComponent(domain);
  const Component = descriptor.component;
  const navigate = useNavigate();

  const handleAction = (action: string, payload?: unknown) => {
    switch (action) {
      case 'add-to-kline-overlay':
        window.dispatchEvent(new CustomEvent('kline:add-overlay-line', { detail: payload }));
        break;
      case 'navigate-to-domain': {
        // URL 作为 currentDomain 单一数据源：navigate 触发 AppLayout 同步
        const targetDomain = payload as SmartContextProps['domain'];
        navigate(`/${targetDomain}`);
        break;
      }
      case 'open-stock-detail': {
        const { setCurrentSymbol } = useGlobalStore.getState();
        setCurrentSymbol(payload as string);
        break;
      }
    }
  };

  return (
    <section className="flex h-auto min-h-0 flex-1 flex-col overflow-hidden rounded-md border border-border bg-deep-space/40">
      <div className="flex shrink-0 items-center justify-between border-b border-border px-2 py-1.5">
        <span className="font-display text-xs font-semibold">智能上下文</span>
        <span className="rounded bg-quantum-blue/15 px-1.5 py-0.5 font-mono text-[9px] text-quantum-blue-light">
          {domain}
        </span>
      </div>
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div className="flex shrink-0 items-center justify-between border-b border-border/40 px-2 py-1">
          <span className="text-[10px] text-text-secondary">{descriptor.label}</span>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto scrollbar-thin">
          <Suspense
            fallback={
              <div className="flex flex-col gap-2 p-2">
                <Skeleton className="h-4 w-24 rounded" />
                <Skeleton className="h-8 rounded" />
                <Skeleton className="h-16 rounded" />
                <Skeleton className="h-12 rounded" />
                <Skeleton className="h-20 rounded" />
              </div>
            }
          >
            <Component domain={domain} symbol={symbol} onAction={handleAction} />
          </Suspense>
        </div>
      </div>
    </section>
  );
};

export default RightPanel;
