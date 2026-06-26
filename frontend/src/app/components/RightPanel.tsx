/**
 * RightPanel — V5 右侧栏（280px 宽，第 5 列）
 *
 * 垂直三段式布局：
 *   ┌──────────────────┐
 *   │ 1. 设置面板      │  ← 主题外观 + 数据管理（复用KLineDataActions）
 *   │    (可折叠)       │
 *   ├──────────────────┤
 *   │ 2. 快速笔记      │  ← localStorage 笔记
 *   ├──────────────────┤
 *   │ 3. K线血缘       │  ← V5风格血缘展示 + DataLineageDialog弹窗
 *   └──────────────────┘
 *
 * V5 变更：
 *   - 固定宽度 280px（V5 grid 布局）
 *   - 垂直三段式结构
 *   - 数据管理功能复用 domains/market-data/components/KLineDataActions
 *     （已实现：API调用/缓存清理/通知/批量操作/血缘弹窗）
 */

import { DagVisualization } from '@domains/market-data/components/DagVisualization';
import { KLineDataActions } from '@domains/market-data/components/KLineDataActions';
import {
  useGetImpactApiV1DataHealthLineageAssetIdImpactGet,
  useGetLineageApiV1DataHealthLineageAssetIdGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useLocalStorage } from '@shared/hooks/useLocalStorage';
import { useTheme, readCssVar } from '@shared/components/quantum/ThemeProvider';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import { useKLineDataStore } from '@domains/market-data/store/useKLineDataStore';
import { cn } from '@shared/utils/cn';
import {
  Palette,
  LineChart as ChartIcon,
  Plus,
  X,
  ChevronDown,
  ChevronUp,
  Database,
  GitBranch,
} from 'lucide-react';
import type React from 'react';
import { useState, useCallback, useMemo } from 'react';

export interface RightPanelProps {
  className?: string;
}

export const RightPanel: React.FC<RightPanelProps> = ({ className }) => {
  return (
    <aside
      className={cn(
        'flex h-full w-right-panel flex-col overflow-y-auto border-l border-border bg-surface p-2 gap-2',
        className,
      )}
    >
      {/* ===== Section 1: 设置面板（主题 + 数据管理 + 血缘） ===== */}
      <SettingsSection />

      {/* ===== Section 2: 快速笔记 ===== */}
      <NotesSection />

      {/* ===== Section 3: K线血缘 ===== */}
      <LineageSection />

      {/* ===== Section 4: DAG 引擎状态 ===== */}
      <DagVisualization />
    </aside>
  );
};

/* ============================================================
   Section 1: 设置面板（紧凑主题 + 数据管理）
   
   V5 优化：
   - 主题外观：水平按钮布局（垂直空间减少50%）
   - 数据管理：更大的展示区域
   ============================================================ */
const SettingsSection: React.FC = () => {
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);

  const [expanded, setExpanded] = useState<Record<string, boolean>>({
    appearance: true,
    dataManagement: true,
  });

  const toggle = (key: string) => setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));

  return (
    <section className="flex flex-col gap-0 rounded border border-border bg-surface-1 overflow-hidden">
      {/* 设置标题 */}
      <div className="flex items-center gap-1.5 px-2.5 py-1.5 border-b border-border">
        <SettingsIcon />
        <span className="text-[11px] font-semibold text-text-primary">设置</span>
      </div>

      {/* 1.1 主题外观 — 单行紧凑按钮组（原2行→1行，垂直空间缩减50%+） */}
      <CollapsibleSection
        title="主题外观"
        icon={<Palette className="h-3 w-3" />}
        expanded={expanded.appearance}
        onToggle={() => toggle('appearance')}
      >
        <div className="px-2.5 pb-2 pt-1">
          {/* 单行：所有控件水平排列，超出自适应换行 */}
          <div className="flex items-center gap-1.5 flex-wrap">
            <DarkModeToggle />
            <select defaultValue="中" className="h-5 rounded-sm border border-border bg-surface-2 px-1 text-[8px] text-text-primary outline-none focus:border-accent font-mono">
              <option value="小">小</option><option value="中">中</option><option value="大">大</option>
            </select>
            <ColorToggleGroup labels={['红涨', '绿涨']} defaultIndex={0} />
            <select defaultValue="经典" className="h-5 rounded-sm border border-border bg-surface-2 px-1 text-[8px] text-text-primary outline-none focus:border-accent font-mono">
              <option value="经典">经典</option><option value="空心">空心</option>
            </select>
            <select defaultValue="2位" className="h-5 rounded-sm border border-border bg-surface-2 px-1 text-[8px] text-text-primary outline-none focus:border-accent font-mono">
              <option value="2位">2位</option><option value="3位">3位</option><option value="4位">4位</option>
            </select>
          </div>
        </div>
      </CollapsibleSection>

      {/* 1.2 数据管理 — 更大的展示空间（确保按钮不被截断） */}
      <CollapsibleSection
        title="数据管理"
        icon={<Database className="h-3 w-3" />}
        expanded={expanded.dataManagement}
        onToggle={() => toggle('dataManagement')}
      >
        <div className="px-2.5 pb-2.5 pt-1 min-h-[160px]">
          <KLineDataActions
            symbol={currentSymbol}
            period={currentPeriod}
            className="gap-2"
          />
        </div>
      </CollapsibleSection>
    </section>
  );
};

/** 设置图标 */
const SettingsIcon: React.FC = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-accent">
    <circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/>
  </svg>
);

/** 折叠区域组件 */
interface CollapsibleProps {
  title: string;
  icon: React.ReactNode;
  expanded: boolean;
  onToggle: () => void;
  children: React.ReactNode;
}

const CollapsibleSection: React.FC<CollapsibleProps> = ({ title, icon, expanded, onToggle, children }) => (
  <div className="border-b border-border last:border-b-0">
    <button
      type="button"
      onClick={onToggle}
      className="flex w-full items-center gap-1.5 px-2.5 py-1.5 text-left hover:bg-surface-2/50 transition-colors"
    >
      <span className="shrink-0 text-text-secondary">{icon}</span>
      <span className="flex-1 text-[10px] font-semibold text-text-secondary">{title}</span>
      <ChevronDown className={cn('h-3 w-3 shrink-0 text-text-tertiary transition-transform duration-200', expanded && 'rotate-180')} />
    </button>
    {expanded && <div>{children}</div>}
  </div>
);

/** 深色模式开关（紧凑尺寸） */
const DarkModeToggle: React.FC = () => {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme !== 'light';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      className={cn(
        'relative inline-flex h-5 w-8 items-center rounded-full border border-border transition-colors shrink-0',
        isDark ? 'bg-accent/20 border-accent/30' : 'bg-surface-3',
      )}
      role="switch"
      aria-checked={isDark}
    >
      <span
        className={cn(
          'inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-sm transition-transform duration-200',
          isDark ? 'translate-x-3.5' : 'translate-x-0.5',
        )}
      />
    </button>
  );
};

/** 颜色切换组 */
interface ColorToggleGroupProps {
  labels: string[];
  defaultIndex?: number;
}
const ColorToggleGroup: React.FC<ColorToggleGroupProps> = ({ labels, defaultIndex = 0 }) => {
  const [active, setActive] = useState(defaultIndex);
  return (
    <div className="flex rounded-sm border border-border overflow-hidden">
      {labels.map((label, i) => (
        <button
          key={i}
          type="button"
          onClick={() => setActive(i)}
          className={cn(
            'px-2 py-0.5 text-[9px] font-medium transition-colors',
            active === i
              ? 'bg-accent/15 text-accent'
              : 'bg-surface-2 text-text-tertiary hover:text-text-secondary',
          )}
        >
          {label}
        </button>
      ))}
    </div>
  );
};

/* ============================================================
   Section 2: 快速笔记
   ============================================================ */
const NotesSection: React.FC = () => {
  const [notes, setNotes] = useLocalStorage<string[]>('lianghua:notes', [
    '京东方A突破7元压力位，量能配合良好',
    '白酒板块午后异动，关注茅台带动效应',
    '北向资金连续3日净流入，市场情绪回暖',
    '半导体设备国产替代加速，关注龙头',
  ]);
  const [newNote, setNewNote] = useState('');
  const [inputFocused, setInputFocused] = useState(false);

  const handleAdd = useCallback(() => {
    const trimmed = newNote.trim();
    if (!trimmed) return;
    setNotes((prev) => [trimmed, ...prev].slice(0, 50));
    setNewNote('');
  }, [newNote, setNotes]);

  const handleDelete = useCallback((index: number) => {
    setNotes((prev) => prev.filter((_, i) => i !== index));
  }, [setNotes]);

  return (
    <section className="flex flex-col gap-1.5 rounded border border-border bg-surface-1 overflow-hidden">
      {/* 标题 */}
      <div className="flex items-center gap-1.5 px-2.5 py-2 border-b border-border">
        <span className="text-[11px] font-semibold text-text-primary">快速笔记</span>
      </div>

      {/* 输入框 */}
      <div className="px-2.5 pb-1">
        <div className={cn(
          'flex gap-1 rounded-sm border transition-colors',
          inputFocused ? 'border-accent ring-1 ring-accent/20' : 'border-border',
        )}>
          <input
            type="text"
            value={newNote}
            onChange={(e) => setNewNote(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleAdd()}
            onFocus={() => setInputFocused(true)}
            onBlur={() => setInputFocused(false)}
            placeholder="添加笔记..."
            className="flex-1 bg-transparent px-2 py-1 text-[10px] text-text-primary placeholder:text-text-tertiary outline-none"
          />
          <button
            type="button"
            onClick={handleAdd}
            disabled={!newNote.trim()}
            className="shrink-0 rounded-sm bg-accent px-2 text-[10px] font-medium text-white transition-opacity hover:bg-accent-light disabled:opacity-30 disabled:hover:bg-accent"
          >
            <Plus className="h-3 w-3" />
          </button>
        </div>
      </div>

      {/* 笔记列表 */}
      <ul className="min-h-0 max-h-[180px] flex-1 overflow-y-auto divide-y divide-border/30 px-1 pb-1.5">
        {notes.map((note, i) => (
          <li key={`${note}-${i}`} className="group flex items-start gap-1 py-1.5 px-1">
            <span className="shrink-0 pt-0.5 text-[10px] text-text-tertiary">·</span>
            <span className="flex-1 text-[10px] leading-relaxed text-text-secondary break-all">{note}</span>
            <span className="shrink-0 font-mono text-[9px] text-text-tertiary opacity-0 group-hover:opacity-100 transition-opacity">
              {String(i).padStart(2, '0')}:28
            </span>
            <button
              type="button"
              onClick={() => handleDelete(i)}
              className="shrink-0 opacity-0 group-hover:opacity-100 text-text-tertiary hover:text-destructive transition-all ml-1"
              aria-label="删除笔记"
            >
              <X className="h-3 w-3" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
};

/* ============================================================
   Section 3: K线血缘（V5 风格布局，接入真实血缘API）
   展示：当前K线资产 → 上游数据源 → 下游影响因子/信号
   API: GET /api/v1/data-health/lineage/{asset_id}
        GET /api/v1/data-health/lineage/{asset_id}/impact
   ============================================================ */

interface LineageProcessingStep {
  name: string;
  engine?: string;
  duration_ms: number;
  detail?: string;
}

interface LineageRecord {
  lineage_id: string;
  version: number;
  source_type: string;
  upstream_assets: Array<{ asset_id: string; version: number }>;
  processing_steps: LineageProcessingStep[];
  compute_engine?: string;
  computed_at: string;
  compute_duration_ms: number;
  quality_score: number;
  quality_issues: string[];
}

const LineageSection: React.FC = () => {
  const currentSymbol = useGlobalStore((s) => s.currentSymbol);
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
  const [expanded, setExpanded] = useState(true);

  const assetId = `kline:${currentSymbol || ''}:${currentPeriod}`;
  const lineageQ = useGetLineageApiV1DataHealthLineageAssetIdGet(assetId, {
    query: { enabled: expanded && !!currentSymbol, retry: false, refetchOnWindowFocus: false },
  });
  const impactQ = useGetImpactApiV1DataHealthLineageAssetIdImpactGet(assetId, {
    query: { enabled: expanded && !!currentSymbol, retry: false, refetchOnWindowFocus: false },
  });

  const isLoading = lineageQ.isLoading || impactQ.isLoading;
  const lineageData = lineageQ.data as { records?: LineageRecord[] } | undefined;
  const impactData = impactQ.data as { impacted_assets?: string[]; count?: number } | undefined;
  const hasData = !!(lineageData?.records?.length);
  const latestRecord = lineageData?.records?.[0];
  const impactedAssets = impactData?.impacted_assets || [];

  const sourceType = latestRecord?.source_type;
  const qualityScore = latestRecord?.quality_score ?? 0;
  const durationMs = latestRecord?.compute_duration_ms ?? 0;
  const engine = latestRecord?.compute_engine || 'futu_opend';
  const qualityIssues = latestRecord?.quality_issues || [];

  const downstreamItems = useMemo<DownstreamItemProps[]>(() => {
    // v3.9（P1-3）：颜色从 CSS 变量解析，主题切换时自动跟随
    const colorMap: Record<string, string> = {
      FACTOR: readCssVar('--accent', '#3B82F6'),
      SIGNAL: readCssVar('--color-warning', '#F59E0B'),
      RISK: readCssVar('--color-error', '#EF4444'),
      BACKTEST: readCssVar('--accent-light', '#8B5CF6'),
      KLINE: readCssVar('--color-success', '#10B981'),
    };
    return impactedAssets.map((asset: string) => {
      const parts = asset.split(':');
      const type = parts[0]?.toUpperCase() || 'ASSET';
      const name = parts.slice(1).join(':').replace(/_/g, ' ');
      return {
        type,
        name: name || asset,
        deps: type === 'FACTOR' ? `K线 OHLCV → ${name}` : `依赖上游`,
        output: type === 'FACTOR' ? `${name} 序列` : '计算结果',
        color: colorMap[type] || readCssVar('--text-secondary', '#6B7280'),
      };
    });
  }, [impactedAssets]);

  return (
    <section className="flex flex-col rounded border border-border bg-surface-1 overflow-hidden">
      {/* 标题 + 代码标签 + 折叠 */}
      <div className="flex items-center gap-2 px-2.5 py-2 border-b border-border bg-surface-2/50">
        <GitBranch className="h-3.5 w-3.5 text-accent shrink-0" />
        <span className="text-[11px] font-semibold text-text-primary">K线血缘</span>
        <span className="ml-auto rounded bg-surface-3 border border-border px-2 py-0.5 font-mono text-[9px] text-text-secondary tabular-nums leading-none">
          {currentSymbol ? `${currentSymbol.replace('.', '_')}_${currentPeriod}` : '---'}
        </span>
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="shrink-0 p-0.5 rounded text-text-tertiary hover:text-text-secondary hover:bg-surface-3 transition-colors"
        >
          {expanded ? <ChevronUp className="h-3 w-3" /> : <X className="h-3 w-3" />}
        </button>
      </div>

      {expanded && (
        <div className="p-2 space-y-2.5 min-h-0 flex-1 overflow-y-auto">
          {/* 当前血缘节点卡片 */}
          <div className="flex items-center gap-2 rounded-sm bg-surface-2/80 border border-border/60 px-2.5 py-2">
            <div className="h-6 w-6 rounded bg-accent/15 border border-accent/25 flex items-center justify-center shrink-0">
              <ChartIcon className="h-3.5 w-3.5 text-accent" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="font-mono text-[10px] font-medium text-text-primary truncate">
                {assetId}
              </div>
              {hasData && (
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className="text-[9px] text-text-tertiary">
                    {engine} · {durationMs.toFixed(0)}ms · Q:{qualityScore.toFixed(0)}
                  </span>
                </div>
              )}
            </div>
          </div>

          {/* 上游血缘 - 加载/空/有数据三态 */}
          <div className="space-y-1.5">
            <div className="flex items-center gap-1 px-0.5">
              <ChevronUp className="h-3 w-3 text-accent shrink-0" />
              <span className="text-[10px] font-semibold text-accent uppercase tracking-wider">上游血缘</span>
            </div>

            {isLoading && (
              <div className="grid grid-cols-2 gap-1.5">
                <div className="rounded-sm border border-border bg-surface-2/50 p-2 space-y-1.5 animate-pulse">
                  <div className="h-2 w-16 bg-muted rounded" />
                  <div className="h-1.5 w-20 bg-muted rounded" />
                  <div className="h-1.5 w-full bg-muted rounded-full" />
                </div>
                <div className="rounded-sm border border-border bg-surface-2/50 p-2 space-y-1.5 animate-pulse">
                  <div className="h-2 w-20 bg-muted rounded" />
                  <div className="h-1.5 w-16 bg-muted rounded" />
                  <div className="h-1.5 w-3/4 bg-muted rounded-full" />
                </div>
              </div>
            )}

            {!isLoading && !hasData && (
              <div className="rounded-sm border border-dashed border-border/40 bg-surface-2/30 p-3 text-center">
                <div className="text-[9px] text-text-tertiary">
                  暂无血缘记录
                </div>
                <div className="text-[8px] text-text-muted mt-0.5">
                  点击「重拉K线」后生成
                </div>
              </div>
            )}

            {!isLoading && hasData && (
              <div className="grid grid-cols-2 gap-1.5">
                <DataSourceCard
                  name={sourceType === 'raw_data' ? 'Futu API' : engine}
                  status={sourceType === 'raw_data' ? 'connected' : 'cached'}
                  color={sourceType === 'raw_data' ? readCssVar('--color-success', '#00CC66') : readCssVar('--accent-light', '#8B5CF6')}
                  detail={sourceType === 'raw_data' ? `${durationMs.toFixed(0)}ms` : engine}
                  barWidth={`${qualityScore}%`}
                />
                <DataSourceCard
                  name="SQLite Cache"
                  status="cached"
                  color={readCssVar('--color-warning', '#D4A017')}
                  detail={`Q:${qualityScore.toFixed(0)}`}
                  barWidth={`${qualityScore}%`}
                />
                {qualityIssues.length > 0 && (
                  <div className="rounded-sm border border-error/30 bg-error/5 p-2 col-span-2">
                    <div className="text-[9px] text-error font-medium">质量问题</div>
                    {qualityIssues.slice(0, 2).map((issue: string, i: number) => (
                      <div key={i} className="text-[8px] text-error/80 mt-0.5 truncate" title={issue}>
                        {issue}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 下游影响 */}
          <div className="space-y-1.5">
            <div className="flex items-center gap-1 px-0.5">
              <ChevronDown className="h-3 w-3 text-text-tertiary shrink-0" />
              <span className="text-[10px] font-semibold text-text-secondary uppercase tracking-wider">下游影响</span>
              {impactedAssets.length > 0 && (
                <span className="text-[8px] text-text-muted ml-1">({impactedAssets.length})</span>
              )}
            </div>
            <div className="space-y-1">
              {downstreamItems.length === 0 && !isLoading ? (
                <div className="rounded-sm border border-dashed border-border/40 bg-surface-2/30 p-2 text-center">
                  <div className="text-[9px] text-text-tertiary">暂无下游依赖</div>
                  <div className="text-[8px] text-text-muted mt-0.5">点击「重算因子」后生成</div>
                </div>
              ) : (
                downstreamItems.slice(0, 5).map((item, i) => (
                  <DownstreamItem key={i} {...item} />
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
};

/** 下游影响项 */
interface DownstreamItemProps {
  type: string;
  name: string;
  deps: string;
  output: string;
  color: string;
}
const DownstreamItem: React.FC<DownstreamItemProps> = ({ type, name, deps, output, color }) => (
  <div className="rounded-sm border border-border bg-surface-2/60 px-2 py-1.5 space-y-1 hover:border-border-2 transition-colors">
    {/* 类型标签 + 名称 */}
    <div className="flex items-center gap-1.5">
      <span
        className="shrink-0 rounded px-1 py-px text-[8px] font-bold uppercase leading-none border"
        style={{
          color,
          backgroundColor: `${color}18`,
          borderColor: `${color}35`,
        }}
      >
        {type}
      </span>
      <span className="text-[10px] font-medium text-text-primary truncate">{name}</span>
    </div>
    {/* 依赖链路 */}
    <div className="flex items-center gap-1 text-[9px] text-text-tertiary font-mono">
      <span>依赖</span>
      <span className="text-text-secondary">{deps}</span>
      <span className="text-text-tertiary mx-0.5">→</span>
      <span>输出</span>
      <span className="text-text-secondary">{output}</span>
    </div>
  </div>
);

/** 数据源卡片（上游血缘） */
interface DataSourceCardProps {
  name: string;
  status: 'connected' | 'cached' | 'error';
  color: string;
  detail: string;
  barWidth?: string;
}
const DataSourceCard: React.FC<DataSourceCardProps> = ({ name, status, color, detail, barWidth }) => (
  <div className="rounded-sm border border-border bg-surface-2/80 p-2 space-y-1.5">
    <div className="flex items-center gap-1.5">
      <span
        className="h-2 w-2 rounded-full shrink-0"
        style={{ backgroundColor: color }}
      />
      <span className="text-[10px] font-medium text-text-primary truncate">{name}</span>
    </div>
    <div className="font-mono text-[9px] text-text-tertiary tabular-nums">{detail}</div>
    {/* 状态条 */}
    <div className="h-1.5 rounded-full bg-muted overflow-hidden">
      <div
        className="h-full rounded-full transition-all duration-500"
        style={{
          backgroundColor: color,
          width: barWidth || (status === 'connected' ? '100%' : status === 'cached' ? '75%' : '30%'),
        }}
      />
    </div>
  </div>
);

export default RightPanel;
