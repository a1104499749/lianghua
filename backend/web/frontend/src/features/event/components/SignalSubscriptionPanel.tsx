/**
 * SignalSubscriptionPanel - 信号订阅配置面板（消费端 UI 模块 ⑥）
 *
 * 位置：右侧栏的"信号订阅"Tab
 * 数据源：signal_subscription 表
 * 数据流：useSubscriptionStore → 渲染 + 表单 → subscribe / unsubscribe
 *
 * 设计要点：
 * - 按事件类型分组（6 大类）
 * - 每个事件：参数控件 + 方向 + 叠加开关 + 预警开关
 * - "保存配置"按钮：批量写入 signal_subscription 表 + 触发预计算
 * - "预设组合"快速应用：6 种 A 股经典组合一键导入（v1.1）
 */

import { useEffect, useMemo, useState } from 'react';
import {
  Box,
  Typography,
  Switch,
  FormControl,
  Select,
  MenuItem,
  TextField,
  Button,
  Divider,
  Stack,
  Chip,
  Tooltip,
  Alert,
  CircularProgress,
  IconButton,
  Collapse,
} from '@mui/material';
import RestoreIcon from '@mui/icons-material/Restore';
import SaveIcon from '@mui/icons-material/Save';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ChevronRightIcon from '@mui/icons-material/ChevronRight';
import RefreshIcon from '@mui/icons-material/Refresh';
import FlashOnIcon from '@mui/icons-material/FlashOn';
import { COLORS } from '@/config/constants';
import { useSubscriptionStore } from '@/stores/useSubscriptionStore';
import { useStockStore } from '@/stores/useStockStore';
import {
  useListSubscriptionsApiEventsSubscriptionsGet,
  useSubscribeApiEventsSubscribePost,
  useTriggerPrecomputeApiEventsPrecomputePost,
  useListPresetsApiEventsPresetsGet,
  useApplyPresetApiEventsApplyPresetPost,
} from '@/api/generated';
import {
  unwrap,
  type ListSubscriptionsResponse,
  type ListPresetsResponse,
  type SubscribeResponse,
  type ApplyPresetResponse,
} from '@/lib/transforms/event';
import type { EventFeatureId } from '@/types/event';
import type { SubscriptionDirection, SubscriptionFormState } from '@/types/subscription';
import type { SignalSubscription } from '@/types/subscription';

interface SignalGroup {
  category: string;
  features: EventFeatureId[];
}

const GROUPS: SignalGroup[] = [
  {
    category: '均线类',
    features: ['ma_cross', 'ma_align'],
  },
  {
    category: '动量/趋势',
    features: ['macd_cross', 'kdj_cross', 'rsi_extreme'],
  },
  {
    category: '成交量',
    features: ['volume_spike', 'consecutive'],
  },
  {
    category: '形态',
    features: ['gap', 'limit_move', 'boll_break'],
  },
];

const FEATURE_META: Record<
  EventFeatureId,
  {
    name: string;
    paramHints: Array<{ key: string; label: string; type: 'number' | 'select'; options?: (number | string)[]; min?: number; max?: number }>;
  }
> = {
  ma_cross: {
    name: '均线交叉',
    paramHints: [
      { key: 'fast', label: '快线', type: 'number', min: 2, max: 60 },
      { key: 'slow', label: '慢线', type: 'number', min: 5, max: 250 },
    ],
  },
  ma_align: {
    name: '均线排列',
    paramHints: [
      { key: 'periods', label: '周期', type: 'select', options: ['5,10,20,60', '5,10,20', '10,20,60'] },
    ],
  },
  volume_spike: {
    name: 'N倍放量',
    paramHints: [
      { key: 'multiplier', label: '倍数', type: 'select', options: [1.5, 2.0, 3.0, 5.0] },
    ],
  },
  macd_cross: {
    name: 'MACD交叉',
    paramHints: [
      { key: 'fast', label: '快', type: 'number', min: 5, max: 30 },
      { key: 'slow', label: '慢', type: 'number', min: 10, max: 60 },
      { key: 'signal', label: '信号', type: 'number', min: 3, max: 20 },
    ],
  },
  kdj_cross: {
    name: 'KDJ交叉',
    paramHints: [
      { key: 'n', label: 'N', type: 'number', min: 3, max: 30 },
      { key: 'm1', label: 'M1', type: 'number', min: 1, max: 10 },
      { key: 'm2', label: 'M2', type: 'number', min: 1, max: 10 },
    ],
  },
  rsi_extreme: {
    name: 'RSI阈值',
    paramHints: [
      { key: 'overbought', label: '超买', type: 'number', min: 50, max: 90 },
      { key: 'oversold', label: '超卖', type: 'number', min: 10, max: 50 },
    ],
  },
  consecutive: {
    name: '连续阳/阴',
    paramHints: [
      { key: 'n', label: '天数', type: 'select', options: [3, 5, 7] },
    ],
  },
  gap: {
    name: '跳空',
    paramHints: [],
  },
  limit_move: {
    name: '涨跌停',
    paramHints: [],
  },
  boll_break: {
    name: '布林突破',
    paramHints: [],
  },
  ma_penetrate_3: { name: '一阳穿三线', paramHints: [] },
  breakout_high: { name: '突破N日新高', paramHints: [] },
};

interface PresetDef {
  id: string;
  name: string;
  category: string;
  description: string;
  items: Array<{
    feature_id: string;
    sub_type: string;
    params: Record<string, unknown>;
    direction: string;
  }>;
}

const CATEGORY_COLORS: Record<string, string> = {
  趋势: '#3b82f6',
  量能: '#10b981',
  反转: '#f59e0b',
  动量: '#8b5cf6',
  波动率: '#ef4444',
};

export default function SignalSubscriptionPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const currentStockInfo = useStockStore((s) => s.currentStockInfo);
  const currentKlineType = useStockStore((s) => s.currentKlineType);
  const currentCode = currentStockInfo?.code || currentStock || '';

  const forms = useSubscriptionStore((s) => s.forms);
  const upsertForm = useSubscriptionStore((s) => s.upsertForm);
  const buildRequest = useSubscriptionStore((s) => s.buildRequest);
  const setContext = useSubscriptionStore((s) => s.setContext);
  const setSubscriptions = useSubscriptionStore((s) => s.setSubscriptions);
  const saving = useSubscriptionStore((s) => s.saving);
  const setSaving = useSubscriptionStore((s) => s.setSaving);
  const setError = useSubscriptionStore((s) => s.setError);
  const error = useSubscriptionStore((s) => s.error);

  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [saveHint, setSaveHint] = useState<string>('');
  const [presetOpen, setPresetOpen] = useState(false);
  const [applyingPresetId, setApplyingPresetId] = useState<string | null>(null);

  // orval hook 拉订阅列表
  const subsQuery = useListSubscriptionsApiEventsSubscriptionsGet({
    query: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      select: (resp) => {
        const data = unwrap<ListSubscriptionsResponse>(resp);
        return data?.subscriptions ?? [];
      },
    },
  });

  // 拉预设列表
  const presetsQuery = useListPresetsApiEventsPresetsGet({
    query: {
      staleTime: 5 * 60_000,
      select: (resp) => unwrap<ListPresetsResponse>(resp)?.presets ?? [],
    },
  });

  const subscribeMutation = useSubscribeApiEventsSubscribePost();
  const precomputeMutation = useTriggerPrecomputeApiEventsPrecomputePost();
  const applyPresetMutation = useApplyPresetApiEventsApplyPresetPost();

  // 同步 context
  useEffect(() => {
    setContext(currentCode, currentKlineType as never);
  }, [currentCode, currentKlineType, setContext]);

  // 同步订阅列表到 store
  useEffect(() => {
    if (subsQuery.isSuccess && subsQuery.data) {
      setSubscriptions(subsQuery.data as SignalSubscription[]);
    } else if (subsQuery.isError) {
      setError((subsQuery.error as Error)?.message ?? 'load subscriptions failed');
    }
  }, [subsQuery.isSuccess, subsQuery.isError, subsQuery.data, subsQuery.error, setSubscriptions, setError]);

  // 错误状态：保持兼容
  useEffect(() => {
    if (subsQuery.isError) {
      setError((subsQuery.error as Error)?.message ?? 'load subscriptions failed');
    }
  }, [subsQuery.isError, subsQuery.error, setError]);

  const enabledCount = useMemo(
    () => Object.values(forms).filter((f) => f?.enabled).length,
    [forms],
  );

  const handleSave = async () => {
    if (!currentCode) {
      setSaveHint('请先选择股票');
      return;
    }
    setSaving(true);
    setError(null);
    setSaveHint('');
    try {
      // 1. 写入所有启用的订阅
      const tasks: Promise<unknown>[] = [];
      for (const [feature_id, f] of Object.entries(forms)) {
        if (!f || !f.enabled) continue;
        const req = buildRequest(feature_id as EventFeatureId);
        if (req) {
          tasks.push(
            subscribeMutation.mutateAsync({
              data: {
                code: req.code,
                kline_type: req.kline_type as string,
                feature_id: req.feature_id,
                sub_type: req.sub_type,
                params: req.params,
                direction: req.direction || 'both',
                alert_enabled: req.alert_enabled !== false,
              },
            }),
          );
        }
      }
      await Promise.all(tasks);
      // 2. 触发预计算
      try {
        await precomputeMutation.mutateAsync({
          data: {
            code: currentCode,
            kline_type: currentKlineType as string,
            factor_ids: [],
            compute_events: true,
          },
        });
      } catch (e) {
        console.warn('precompute trigger failed', e);
      }
      // 3. 重新拉取订阅
      subsQuery.refetch();
      setSaveHint(`✓ 已保存 ${tasks.length} 个订阅，预计算已启动`);
      setTimeout(() => setSaveHint(''), 4000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleResetDefaults = () => {
    // 通过 setSubscriptions 清空（设置空订阅）
    setSubscriptions([]);
    setSaveHint('已重置为默认配置（点击"保存"生效）');
    setTimeout(() => setSaveHint(''), 3000);
  };

  const handleApplyPreset = async (preset: PresetDef) => {
    if (!currentCode) {
      setSaveHint('请先选择股票');
      return;
    }
    setApplyingPresetId(preset.id);
    setSaveHint(`正在应用「${preset.name}」...`);
    try {
      const resp = await applyPresetMutation.mutateAsync({
        data: {
          code: currentCode,
          kline_type: currentKlineType as string,
          preset_id: preset.id,
        },
      });
      const data = unwrap<ApplyPresetResponse>(resp);
      // 重新拉取订阅
      subsQuery.refetch();
      setSaveHint(`✓ ${data?.message ?? '应用成功'}`);
      setTimeout(() => setSaveHint(''), 5000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setApplyingPresetId(null);
    }
  };

  const toggleGroup = (cat: string) => {
    setExpanded((s) => ({ ...s, [cat]: !s[cat] }));
  };

  const handleRefresh = () => {
    subsQuery.refetch();
  };

  const presets = presetsQuery.data ?? [];

  if (!currentCode) {
    return (
      <Box sx={{ p: 2 }}>
        <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
          请先在左侧选择股票
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* 标题栏 */}
      <Box
        sx={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          px: 1.5,
          py: 1,
          borderBottom: `1px solid ${COLORS.borderColor}`,
        }}
      >
        <Box>
          <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
            信号订阅
          </Typography>
          <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
            {currentCode} · {currentKlineType} · {enabledCount} 个已启用
          </Typography>
        </Box>
        <Stack direction="row" spacing={0.5}>
          <Tooltip title="刷新">
            <IconButton
              size="small"
              onClick={handleRefresh}
              sx={{ color: COLORS.textSecondary }}
            >
              <RefreshIcon sx={{ fontSize: 14 }} />
            </IconButton>
          </Tooltip>
        </Stack>
      </Box>

      {/* 滚动区 */}
      <Box sx={{ flex: 1, overflow: 'auto', p: 1.5 }}>
        {error && (
          <Alert severity="error" sx={{ mb: 1, fontSize: 11 }}>
            {error}
          </Alert>
        )}
        {saveHint && (
          <Alert
            severity={saveHint.startsWith('✓') ? 'success' : saveHint.startsWith('正在') ? 'info' : 'info'}
            sx={{ mb: 1, fontSize: 11 }}
          >
            {saveHint}
          </Alert>
        )}

        {/* 预设因子组合区（v1.1） */}
        {presets.length > 0 && (
          <Box
            sx={{
              mb: 1.5,
              p: 1,
              border: `1px dashed ${COLORS.accentPrimary}50`,
              borderRadius: 1,
              bgcolor: `${COLORS.accentPrimary}08`,
            }}
          >
            <Box
              onClick={() => setPresetOpen((v) => !v)}
              sx={{
                display: 'flex',
                alignItems: 'center',
                cursor: 'pointer',
                '&:hover': { opacity: 0.8 },
              }}
            >
              {presetOpen ? (
                <ExpandMoreIcon sx={{ fontSize: 14, color: COLORS.accentPrimary }} />
              ) : (
                <ChevronRightIcon sx={{ fontSize: 14, color: COLORS.accentPrimary }} />
              )}
              <FlashOnIcon sx={{ fontSize: 12, color: COLORS.accentPrimary, ml: 0.5 }} />
              <Typography
                sx={{
                  fontSize: 11,
                  fontWeight: 600,
                  color: COLORS.accentPrimary,
                  ml: 0.5,
                  flex: 1,
                }}
              >
                A 股经典预设组合
              </Typography>
              <Typography sx={{ fontSize: 9, color: COLORS.textMuted }}>
                {presets.length} 个
              </Typography>
            </Box>
            <Typography sx={{ fontSize: 9, color: COLORS.textMuted, mt: 0.5, ml: 2.5 }}>
              一键应用历史胜率验证的经典组合
            </Typography>
            <Collapse in={presetOpen}>
              <Box sx={{ pt: 1, display: 'flex', flexDirection: 'column', gap: 0.5 }}>
                {presets.map((preset) => {
                  const isApplying = applyingPresetId === preset.id;
                  return (
                    <Box
                      key={preset.id}
                      sx={{
                        p: 0.75,
                        border: `1px solid ${COLORS.borderColor}`,
                        borderRadius: 0.75,
                        bgcolor: 'transparent',
                        display: 'flex',
                        alignItems: 'center',
                        gap: 1,
                      }}
                    >
                      <Box sx={{ flex: 1, minWidth: 0 }}>
                        <Stack direction="row" spacing={0.5} alignItems="center">
                          <Chip
                            label={preset.category}
                            size="small"
                            sx={{
                              height: 14,
                              fontSize: 9,
                              bgcolor: `${CATEGORY_COLORS[preset.category] || COLORS.textMuted}20`,
                              color: CATEGORY_COLORS[preset.category] || COLORS.textMuted,
                            }}
                          />
                          <Typography
                            sx={{
                              fontSize: 11,
                              fontWeight: 500,
                              color: COLORS.textPrimary,
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            {preset.name}
                          </Typography>
                        </Stack>
                        <Typography
                          sx={{
                            fontSize: 9,
                            color: COLORS.textMuted,
                            mt: 0.25,
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            display: '-webkit-box',
                            WebkitLineClamp: 1,
                            WebkitBoxOrient: 'vertical',
                          }}
                        >
                          {preset.description}（{preset.items.length} 项）
                        </Typography>
                      </Box>
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={isApplying}
                        onClick={() => handleApplyPreset(preset)}
                        sx={{
                          fontSize: 10,
                          textTransform: 'none',
                          minWidth: 56,
                          py: 0.25,
                          borderColor: COLORS.accentPrimary,
                          color: COLORS.accentPrimary,
                        }}
                      >
                        {isApplying ? <CircularProgress size={10} /> : '应用'}
                      </Button>
                    </Box>
                  );
                })}
              </Box>
            </Collapse>
          </Box>
        )}

        {GROUPS.map((g) => {
          const groupEnabled = g.features.some(
            (f) => forms[f]?.enabled,
          );
          return (
            <Box key={g.category} sx={{ mb: 1 }}>
              <Box
                onClick={() => toggleGroup(g.category)}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  cursor: 'pointer',
                  py: 0.5,
                  px: 0.5,
                  borderRadius: 0.5,
                  '&:hover': { bgcolor: `${COLORS.bgHover}` },
                }}
              >
                {expanded[g.category] ? (
                  <ExpandMoreIcon sx={{ fontSize: 16, color: COLORS.textSecondary }} />
                ) : (
                  <ChevronRightIcon sx={{ fontSize: 16, color: COLORS.textSecondary }} />
                )}
                <Typography
                  sx={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: COLORS.textSecondary,
                    ml: 0.5,
                    flex: 1,
                  }}
                >
                  {g.category}
                </Typography>
                {groupEnabled && (
                  <Chip
                    label="已启用"
                    size="small"
                    sx={{
                      height: 16,
                      fontSize: 9,
                      bgcolor: `${COLORS.colorUp}20`,
                      color: COLORS.colorUp,
                    }}
                  />
                )}
              </Box>
              <Collapse in={expanded[g.category]}>
                <Box sx={{ pl: 1, pr: 0.5, pt: 0.5 }}>
                  {g.features.map((fid) => (
                    <FeatureRow
                      key={fid}
                      feature_id={fid}
                      onChange={(p) => upsertForm(fid, p)}
                    />
                  ))}
                </Box>
              </Collapse>
              <Divider sx={{ mt: 1, borderColor: COLORS.borderColor }} />
            </Box>
          );
        })}
      </Box>

      {/* 底部按钮区 */}
      <Box
        sx={{
          display: 'flex',
          gap: 1,
          p: 1.5,
          borderTop: `1px solid ${COLORS.borderColor}`,
        }}
      >
        <Button
          size="small"
          variant="outlined"
          startIcon={<RestoreIcon sx={{ fontSize: 14 }} />}
          onClick={handleResetDefaults}
          sx={{
            fontSize: 11,
            textTransform: 'none',
            borderColor: COLORS.borderColor,
            color: COLORS.textSecondary,
            flex: 1,
          }}
        >
          恢复默认
        </Button>
        <Button
          size="small"
          variant="contained"
          startIcon={
            saving ? <CircularProgress size={12} /> : <SaveIcon sx={{ fontSize: 14 }} />
          }
          disabled={saving}
          onClick={handleSave}
          sx={{
            fontSize: 11,
            textTransform: 'none',
            bgcolor: COLORS.accentPrimary,
            flex: 2,
          }}
        >
          {saving ? '保存中...' : '保存配置'}
        </Button>
      </Box>
    </Box>
  );
}

function FeatureRow({
  feature_id,
  onChange,
}: {
  feature_id: EventFeatureId;
  onChange: (p: Partial<SubscriptionFormState>) => void;
}) {
  const form = useSubscriptionStore((s) => s.forms[feature_id]);
  const meta = FEATURE_META[feature_id];

  if (!form) return null;

  return (
    <Box
      sx={{
        p: 1,
        mb: 0.75,
        border: `1px solid ${form.enabled ? COLORS.accentPrimary : COLORS.borderColor}`,
        borderRadius: 0.75,
        bgcolor: form.enabled ? `${COLORS.accentPrimary}10` : 'transparent',
        transition: 'all 0.15s',
      }}
    >
      <Stack direction="row" alignItems="center" spacing={1}>
        <Switch
          size="small"
          checked={form.enabled}
          onChange={(_, v) => onChange({ enabled: v })}
          sx={{
            '& .MuiSwitch-switchBase.Mui-checked': { color: COLORS.accentPrimary },
            '& .MuiSwitch-switchBase.Mui-checked + .MuiSwitch-track': {
              backgroundColor: COLORS.accentPrimary,
            },
          }}
        />
        <Typography
          sx={{
            fontSize: 12,
            fontWeight: 500,
            color: form.enabled ? COLORS.textPrimary : COLORS.textSecondary,
            flex: 1,
          }}
        >
          {meta.name}
        </Typography>
      </Stack>

      {form.enabled && (
        <Box sx={{ pl: 4.5, pt: 0.5 }}>
          {/* 参数 */}
          {meta.paramHints.length > 0 && (
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75, mb: 1 }}>
              {meta.paramHints.map((h) => (
                <FormControl key={h.key} size="small" sx={{ minWidth: 80 }}>
                  {h.type === 'select' ? (
                    <Select
                      value={String(form.params[h.key] ?? h.options?.[0] ?? '')}
                      onChange={(e) =>
                        onChange({
                          params: {
                            ...form.params,
                            [h.key]:
                              typeof h.options?.[0] === 'number'
                                ? Number(e.target.value)
                                : e.target.value,
                          },
                        })
                      }
                      sx={{
                        fontSize: 11,
                        '& .MuiSelect-select': { py: 0.5 },
                      }}
                    >
                      {h.options?.map((o) => (
                        <MenuItem key={String(o)} value={String(o)} sx={{ fontSize: 11 }}>
                          {String(o)}
                        </MenuItem>
                      ))}
                    </Select>
                  ) : (
                    <TextField
                      type="number"
                      size="small"
                      label={h.label}
                      value={form.params[h.key] ?? ''}
                      onChange={(e) =>
                        onChange({
                          params: { ...form.params, [h.key]: Number(e.target.value) },
                        })
                      }
                      inputProps={{ min: h.min, max: h.max, style: { fontSize: 11, padding: 4 } }}
                      InputLabelProps={{ sx: { fontSize: 10 } }}
                      sx={{ width: 80 }}
                    />
                  )}
                </FormControl>
              ))}
            </Box>
          )}

          {/* 方向 */}
          <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 0.5 }}>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted, width: 32 }}>
              方向
            </Typography>
            <FormControl size="small" sx={{ minWidth: 80 }}>
              <Select
                value={form.direction}
                onChange={(e) => onChange({ direction: e.target.value as SubscriptionDirection })}
                sx={{ fontSize: 11, '& .MuiSelect-select': { py: 0.5 } }}
              >
                <MenuItem value="both" sx={{ fontSize: 11 }}>
                  全部
                </MenuItem>
                <MenuItem value="long" sx={{ fontSize: 11 }}>
                  仅看多
                </MenuItem>
                <MenuItem value="short" sx={{ fontSize: 11 }}>
                  仅看空
                </MenuItem>
              </Select>
            </FormControl>
          </Stack>

          {/* 开关组 */}
          <Stack direction="row" alignItems="center" spacing={1}>
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted }}>
              叠加K线
            </Typography>
            <Switch
              size="small"
              checked={form.overlay_to_chart}
              onChange={(_, v) => onChange({ overlay_to_chart: v })}
            />
            <Typography sx={{ fontSize: 10, color: COLORS.textMuted, ml: 1 }}>
              预警
            </Typography>
            <Switch
              size="small"
              checked={form.alert_enabled}
              onChange={(_, v) => onChange({ alert_enabled: v })}
            />
          </Stack>
        </Box>
      )}
    </Box>
  );
}
