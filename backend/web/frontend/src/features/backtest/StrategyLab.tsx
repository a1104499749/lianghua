/**
 * StrategyLab - Phase 4 增强「策略实验室」
 *
 * 设计目标（对齐 docs/ui/03_UI详细设计与实施路线图.md §五）：
 *  - 顶部：分类筛选 + 新建/导入入口
 *  - 左侧：按分类分组的策略卡片网格（available / beta / coming_soon 区分）
 *  - 右侧：选中策略的详情（参数表单 / 回测控制 / 结果图表）
 *  - 复用 strategyService.fetchStrategyCards() 获取后端策略清单
 *  - 复用 useRunBacktest / useBacktestResults 触发并展示回测
 */

import { useEffect, useMemo, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import TextField from '@mui/material/TextField';
import MenuItem from '@mui/material/MenuItem';
import Slider from '@mui/material/Slider';
import Divider from '@mui/material/Divider';
import Skeleton from '@mui/material/Skeleton';
import CircularProgress from '@mui/material/CircularProgress';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import strategyService from '@/services/strategyService';
import { useRunBacktest, useBacktestResults } from './hooks/useBacktest';
import EquityCurve from './components/EquityCurve';
import TradeHistory from './components/TradeHistory';
import type { BacktestParams, BacktestResult } from '@/types/backtest';
import type { StrategyCard, StrategyCategory, StrategyParamSpec, StrategyStatus } from '@/types/strategy-plugin';
import { STRATEGY_CATEGORY_META } from '@/types/strategy-plugin';

/** 分类筛选：null 表示全部 */
type CategoryFilter = StrategyCategory | 'all';

/** 状态筛选 */
const STATUS_FILTERS: { value: StatusFilter; label: string }[] = [
  { value: 'all', label: '全部状态' },
  { value: 'available', label: '可用' },
  { value: 'beta', label: 'Beta' },
  { value: 'coming_soon', label: '即将推出' },
];
type StatusFilter = StrategyStatus | 'all';

/** 状态对应的标签 / 颜色 */
const STATUS_META: Record<StrategyStatus, { label: string; color: string; bg: string }> = {
  available:    { label: '可用',     color: '#3fb950', bg: '#3fb95022' },
  beta:         { label: 'Beta',     color: '#f59e0b', bg: '#f59e0b22' },
  coming_soon:  { label: '即将推出', color: '#8b949e', bg: '#8b949e22' },
  deprecated:   { label: '已弃用',   color: '#f85149', bg: '#f8514922' },
};

/** 默认初始参数 */
const DEFAULT_PARAMS: BacktestParams = {
  strategy: 'ma_cross',
  fast_period: 5,
  slow_period: 20,
  initial_capital: 1_000_000,
};

export default function StrategyLab() {
  const currentStock = useStockStore((s) => s.currentStock);

  // 数据
  const [cards, setCards] = useState<StrategyCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // 筛选
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilter>('all');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');

  // 回测
  const [params, setParams] = useState<Record<string, number | string | boolean>>({});
  const [backtestResult, setBacktestResult] = useState<BacktestResult | null>(null);
  const runBacktest = useRunBacktest();
  const { data: history } = useBacktestResults();

  // 拉取策略清单
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    strategyService.fetchStrategyCards()
      .then((data) => {
        if (cancelled) return;
        setCards(data);
        // 默认选中第一个 available
        const first = data.find((c) => c.status === 'available') ?? data[0];
        if (first) {
          setSelectedId(first.id);
          setParams(buildDefaultParams(first.params));
        }
      })
      .catch(() => { /* ignore: fetchStrategyCards 内部已降级 */ })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  // 切换选中策略时初始化参数
  useEffect(() => {
    if (!selectedId) return;
    const card = cards.find((c) => c.id === selectedId);
    if (card) setParams(buildDefaultParams(card.params));
    setBacktestResult(null);
  }, [selectedId, cards]);

  // 过滤后的策略
  const filteredCards = useMemo(
    () => cards.filter((c) => {
      const catOk = categoryFilter === 'all' || c.category === categoryFilter;
      const stOk  = statusFilter === 'all' || c.status === statusFilter;
      return catOk && stOk;
    }),
    [cards, categoryFilter, statusFilter],
  );

  // 按分类分组渲染
  const grouped = useMemo(() => {
    const groups: Record<string, StrategyCard[]> = {};
    for (const c of filteredCards) {
      (groups[c.category] ||= []).push(c);
    }
    return groups;
  }, [filteredCards]);

  // 当前选中卡片
  const selected = useMemo(
    () => cards.find((c) => c.id === selectedId) ?? null,
    [cards, selectedId],
  );

  /** 触发回测 */
  const handleRun = () => {
    if (!currentStock || !selected) return;
    runBacktest.mutate(
      {
        code: currentStock,
        params: {
          ...params,
          strategy: selected.id,
        } as unknown as BacktestParams,
      },
      {
        onSuccess: (data: BacktestResult) => setBacktestResult(data),
      },
    );
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, height: '100%' }}>
      {/* ── 顶部工具栏 ─────────────────────────────────── */}
      <Box sx={{
        display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap',
        p: 1, bgcolor: COLORS.bgSecondary, borderRadius: 1,
      }}>
        <Typography variant="subtitle2" sx={{ fontSize: 13, fontWeight: 600, mr: 1 }}>
          🧪 策略实验室
        </Typography>

        {/* 分类筛选 */}
        <Chip
          label="全部"
          size="small"
          variant={categoryFilter === 'all' ? 'filled' : 'outlined'}
          color={categoryFilter === 'all' ? 'primary' : 'default'}
          onClick={() => setCategoryFilter('all')}
          sx={{ fontSize: 10 }}
        />
        {Object.entries(STRATEGY_CATEGORY_META)
          .sort((a, b) => a[1].order - b[1].order)
          .map(([cat, meta]) => (
            <Chip
              key={cat}
              label={meta.label}
              size="small"
              variant={categoryFilter === cat ? 'filled' : 'outlined'}
              onClick={() => setCategoryFilter(cat as StrategyCategory)}
              sx={{
                fontSize: 10,
                bgcolor: categoryFilter === cat ? `${meta.color}22` : 'transparent',
                color: categoryFilter === cat ? meta.color : COLORS.textSecondary,
                borderColor: categoryFilter === cat ? meta.color : COLORS.borderColor,
              }}
            />
          ))}

        <Box sx={{ flex: 1 }} />

        {/* 状态筛选 */}
        <TextField
          select
          size="small"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
          sx={{ minWidth: 110, '& .MuiInputBase-input': { fontSize: 11, py: 0.5 } }}
        >
          {STATUS_FILTERS.map((s) => (
            <MenuItem key={s.value} value={s.value} sx={{ fontSize: 11 }}>
              {s.label}
            </MenuItem>
          ))}
        </TextField>

        <Button size="small" variant="outlined" disabled sx={{ fontSize: 10 }}>
          📥 导入
        </Button>
        <Button size="small" variant="contained" disabled sx={{ fontSize: 10 }}>
          + 新建
        </Button>
      </Box>

      {/* ── 主体：左卡片网格 / 右详情 ───────────────────── */}
      <Box sx={{ display: 'flex', flex: 1, minHeight: 0, gap: 1.5 }}>
        {/* LEFT: 卡片网格 */}
        <Box sx={{
          width: '55%', overflowY: 'auto', pr: 1,
          display: 'flex', flexDirection: 'column', gap: 1.5,
        }}>
          {loading ? (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
              {[1, 2, 3, 4].map((i) => <Skeleton key={i} variant="rectangular" height={140} sx={{ borderRadius: 1 }} />)}
            </Box>
          ) : filteredCards.length === 0 ? (
            <Box sx={{ p: 4, textAlign: 'center', color: COLORS.textMuted, fontSize: 12 }}>
              没有匹配的策略
            </Box>
          ) : (
            Object.entries(grouped)
              .sort(([a], [b]) =>
                (STRATEGY_CATEGORY_META[a as StrategyCategory]?.order ?? 99) -
                (STRATEGY_CATEGORY_META[b as StrategyCategory]?.order ?? 99)
              )
              .map(([cat, list]) => {
                const meta = STRATEGY_CATEGORY_META[cat as StrategyCategory];
                return (
                  <Box key={cat}>
                    <Typography
                      variant="caption"
                      sx={{
                        display: 'block',
                        color: meta?.color ?? COLORS.textSecondary,
                        fontSize: 11, fontWeight: 600, mb: 0.5,
                      }}
                    >
                      {meta?.label ?? cat} ({list.length})
                    </Typography>
                    <Box sx={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))',
                      gap: 1,
                    }}>
                      {list.map((card) => (
                        <StrategyCardItem
                          key={card.id}
                          card={card}
                          selected={card.id === selectedId}
                          onSelect={() => setSelectedId(card.id)}
                        />
                      ))}
                    </Box>
                  </Box>
                );
              })
          )}
        </Box>

        {/* RIGHT: 选中策略详情 / 回测结果 */}
        <Box sx={{
          flex: 1, bgcolor: COLORS.bgSecondary, borderRadius: 1, p: 1.5,
          display: 'flex', flexDirection: 'column', gap: 1.5,
          overflow: 'auto', minWidth: 0,
        }}>
          {!selected ? (
            <Box sx={{ display: 'flex', flex: 1, alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 1 }}>
              <Box sx={{ fontSize: 48 }}>🧪</Box>
              <Typography sx={{ color: COLORS.textMuted, fontSize: 12 }}>
                从左侧选择一个策略开始回测
              </Typography>
            </Box>
          ) : (
            <>
              {/* 头部 */}
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 1 }}>
                <Box>
                  <Typography sx={{ fontSize: 14, fontWeight: 600 }}>
                    {selected.name}
                  </Typography>
                  <Typography sx={{ color: COLORS.textMuted, fontSize: 10, mt: 0.25 }}>
                    {STRATEGY_CATEGORY_META[selected.category]?.label} · {selected.description}
                  </Typography>
                </Box>
                <Chip
                  label={STATUS_META[selected.status].label}
                  size="small"
                  sx={{
                    fontSize: 10, height: 18,
                    bgcolor: STATUS_META[selected.status].bg,
                    color: STATUS_META[selected.status].color,
                  }}
                />
              </Box>

              <Divider />

              {/* 参数表单 */}
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
                  策略参数
                </Typography>
                {selected.params.map((p) => (
                  <ParamField
                    key={p.key}
                    spec={p}
                    value={params[p.key] ?? p.default}
                    onChange={(v) => setParams({ ...params, [p.key]: v })}
                  />
                ))}
              </Box>

              <Divider />

              {/* 回测控制 */}
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
                  回测区间
                </Typography>
                <Box sx={{ display: 'flex', gap: 1 }}>
                  <TextField
                    type="date"
                    size="small"
                    label="开始"
                    InputLabelProps={{ shrink: true }}
                    value={String(params.start_date ?? '')}
                    onChange={(e) => setParams({ ...params, start_date: e.target.value })}
                    sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11 } }}
                  />
                  <TextField
                    type="date"
                    size="small"
                    label="结束"
                    InputLabelProps={{ shrink: true }}
                    value={String(params.end_date ?? '')}
                    onChange={(e) => setParams({ ...params, end_date: e.target.value })}
                    sx={{ flex: 1, '& .MuiInputBase-input': { fontSize: 11 } }}
                  />
                </Box>
                <TextField
                  type="number"
                  size="small"
                  label="初始资金"
                  value={Number(params.initial_capital ?? DEFAULT_PARAMS.initial_capital)}
                  onChange={(e) => setParams({ ...params, initial_capital: Number(e.target.value) })}
                  InputProps={{ inputProps: { min: 10000, step: 10000 } }}
                  sx={{ '& .MuiInputBase-input': { fontSize: 11 } }}
                />
                <Button
                  variant="contained"
                  size="small"
                  onClick={handleRun}
                  disabled={runBacktest.isPending || !currentStock}
                  startIcon={runBacktest.isPending ? <CircularProgress size={14} /> : null}
                >
                  {runBacktest.isPending ? '回测中...' : `▶ 运行回测 ${currentStock ? `(${currentStock})` : ''}`}
                </Button>
                {!currentStock && (
                  <Typography variant="caption" sx={{ color: COLORS.colorDown, fontSize: 10 }}>
                    请先在 K 线工作台选择股票
                  </Typography>
                )}
                {runBacktest.isError && (
                  <Typography variant="caption" sx={{ color: COLORS.colorDown, fontSize: 10 }}>
                    回测失败: {(runBacktest.error as Error)?.message || '未知错误'}
                  </Typography>
                )}
              </Box>

              <Divider />

              {/* 回测结果 */}
              {backtestResult ? (
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                  <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
                    回测结果
                  </Typography>
                  <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 0.75 }}>
                    <ResultMetric label="总收益率" value={fmtPct(backtestResult.total_return)} positive={(backtestResult.total_return ?? 0) >= 0} />
                    <ResultMetric label="胜率"     value={fmtPct(backtestResult.win_rate, 1)} />
                    <ResultMetric label="最大回撤" value={fmtPct(backtestResult.max_drawdown)} positive={false} />
                    <ResultMetric label="夏普"     value={backtestResult.sharpe_ratio?.toFixed(2) ?? '-'} />
                    <ResultMetric label="交易数"   value={String(backtestResult.total_trades ?? 0)} />
                    <ResultMetric label="盈亏比"   value={backtestResult.profit_factor?.toFixed(2) ?? '-'} />
                  </Box>
                  <EquityCurve data={backtestResult.equity_curve} />
                  <TradeHistory trades={backtestResult.trades} />
                </Box>
              ) : (
                <Box sx={{ color: COLORS.textMuted, fontSize: 11, textAlign: 'center', py: 2 }}>
                  点击「运行回测」查看结果
                </Box>
              )}

              {/* 历史记录（无结果时显示） */}
              {!backtestResult && history && history.length > 0 && (
                <Box>
                  <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, fontWeight: 600 }}>
                    最近回测记录
                  </Typography>
                  <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5, mt: 0.5 }}>
                    {history.slice(0, 5).map((h, i) => (
                      <Box key={i} sx={{
                        display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                        p: 0.5, borderRadius: 1, bgcolor: COLORS.bgCard, fontSize: 11,
                      }}>
                        <span>{h.code} · {h.strategy}</span>
                        <span style={{ color: h.total_return >= 0 ? COLORS.colorUp : COLORS.colorDown }}>
                          {fmtPct(h.total_return)}
                        </span>
                      </Box>
                    ))}
                  </Box>
                </Box>
              )}
            </>
          )}
        </Box>
      </Box>
    </Box>
  );
}

// ───────────────────────── 子组件 ─────────────────────────

/**
 * 策略卡片：展示名称 / 分类 / 状态 / 描述 / 收益
 */
function StrategyCardItem({
  card, selected, onSelect,
}: {
  card: StrategyCard;
  selected: boolean;
  onSelect: () => void;
}) {
  const catMeta = STRATEGY_CATEGORY_META[card.category];
  const stMeta = STATUS_META[card.status];
  const isDisabled = card.status === 'coming_soon' || card.status === 'deprecated';
  return (
    <Box
      onClick={isDisabled ? undefined : onSelect}
      sx={{
        p: 1, borderRadius: 1,
        bgcolor: selected ? `${catMeta.color}14` : COLORS.bgCard,
        border: `1px solid ${selected ? catMeta.color : COLORS.borderColor}`,
        opacity: isDisabled ? 0.55 : 1,
        cursor: isDisabled ? 'not-allowed' : 'pointer',
        transition: 'all 0.15s',
        '&:hover': isDisabled ? {} : { borderColor: catMeta.color },
        display: 'flex', flexDirection: 'column', gap: 0.5, minHeight: 140,
      }}
    >
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 0.5 }}>
        <Typography sx={{ fontSize: 12, fontWeight: 600, color: COLORS.textPrimary }}>
          {card.name}
        </Typography>
        <Chip
          label={stMeta.label}
          size="small"
          sx={{ height: 16, fontSize: 8, bgcolor: stMeta.bg, color: stMeta.color, flexShrink: 0 }}
        />
      </Box>
      <Typography sx={{ fontSize: 10, color: catMeta.color, fontWeight: 500 }}>
        {catMeta.label}
      </Typography>
      <Typography
        sx={{
          fontSize: 10, color: COLORS.textMuted, lineHeight: 1.4,
          display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden',
        }}
      >
        {card.description}
      </Typography>
      <Box sx={{ flex: 1 }} />
      {card.lastTotalReturn != null && (
        <Typography sx={{
          fontSize: 11, fontWeight: 600,
          color: card.lastTotalReturn >= 0 ? COLORS.colorUp : COLORS.colorDown,
        }}>
          {card.lastTotalReturn >= 0 ? '▲' : '▼'} {fmtPct(card.lastTotalReturn)}
        </Typography>
      )}
    </Box>
  );
}

/**
 * 动态参数控件（按 spec.control 派发）
 */
function ParamField({
  spec, value, onChange,
}: {
  spec: StrategyParamSpec;
  value: number | string | boolean;
  onChange: (v: number | string | boolean) => void;
}) {
  // select
  if (spec.control === 'select' && spec.options) {
    return (
      <TextField
        select size="small" label={spec.label}
        value={String(value)}
        onChange={(e) => onChange(e.target.value)}
        sx={{ '& .MuiInputBase-input': { fontSize: 11 } }}
      >
        {spec.options.map((o) => (
          <MenuItem key={String(o.value)} value={String(o.value)} sx={{ fontSize: 11 }}>
            {o.label}
          </MenuItem>
        ))}
      </TextField>
    );
  }
  // switch
  if (spec.control === 'switch') {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, flex: 1 }}>{spec.label}</Typography>
        <Button
          size="small"
          variant={value ? 'contained' : 'outlined'}
          onClick={() => onChange(!value)}
          sx={{ fontSize: 10, minWidth: 50 }}
        >
          {value ? '开' : '关'}
        </Button>
      </Box>
    );
  }
  // slider
  if (spec.control === 'slider') {
    return (
      <Box>
        <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
          {spec.label}: <strong style={{ color: COLORS.textPrimary }}>{String(value)}</strong>
        </Typography>
        <Slider
          size="small"
          value={Number(value)}
          min={spec.min ?? 0}
          max={spec.max ?? 100}
          step={spec.step ?? 1}
          onChange={(_, v) => onChange(v as number)}
          sx={{ mt: 0.5 }}
        />
      </Box>
    );
  }
  // number
  return (
    <TextField
      type="number"
      size="small"
      label={spec.label}
      value={Number(value)}
      onChange={(e) => onChange(Number(e.target.value))}
      InputProps={{ inputProps: { min: spec.min, max: spec.max, step: spec.step } }}
      sx={{ '& .MuiInputBase-input': { fontSize: 11 } }}
    />
  );
}

/** 指标小卡片 */
function ResultMetric({ label, value, positive }: { label: string; value: string; positive?: boolean }) {
  return (
    <Box sx={{ p: 0.75, borderRadius: 1, bgcolor: COLORS.bgCard }}>
      <Typography sx={{ color: COLORS.textMuted, fontSize: 9, display: 'block' }}>{label}</Typography>
      <Typography sx={{
        fontWeight: 600, fontSize: 12,
        color: positive === true ? COLORS.colorUp : positive === false ? COLORS.colorDown : COLORS.textPrimary,
      }}>
        {value}
      </Typography>
    </Box>
  );
}

// ───────────────────────── 工具函数 ─────────────────────────

/** 从参数规格构造默认值 */
function buildDefaultParams(specs: StrategyParamSpec[]): Record<string, number | string | boolean> {
  const out: Record<string, number | string | boolean> = {};
  for (const s of specs) {
    out[s.key] = s.default;
  }
  return out;
}

/** 百分比格式化 */
function fmtPct(v?: number, digits = 2): string {
  if (v == null || isNaN(v)) return '-';
  return `${v >= 0 ? '+' : ''}${(v * 100).toFixed(digits)}%`;
}
