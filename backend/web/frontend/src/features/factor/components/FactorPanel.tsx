/**
 * FactorPanel - Factor analysis panel.
 * P1-8: Added multi-factor combination UI with checkboxes, weight sliders,
 * pick-stocks button, and results table.
 */

import { useState, useEffect, useCallback } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import CircularProgress from '@mui/material/CircularProgress';
import Checkbox from '@mui/material/Checkbox';
import Slider from '@mui/material/Slider';
import Chip from '@mui/material/Chip';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Skeleton from '@mui/material/Skeleton';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import {
  useICAnalysis,
  useLayerBacktest,
  useFactorDecay,
  useStockPicker,
  useFactors,
} from '../hooks/useFactor';
import FactorList from './FactorList';
import ICAnalysis from './ICAnalysis';
import LayeredBacktest from './LayeredBacktest';
import FactorDecay from './FactorDecay';
import type { ICAnalysisResult, LayerBacktestResult, FactorDecayResult, FactorInfo, StockPickerConfig, StockPickerResponse } from '@/types/factor';

/** Mock multi-factor pick result (P1-8).
 * TODO: 替换为真实 API 后端就绪后移除 mock */
interface MockMultiPickResult {
  config: StockPickerConfig;
  picks: { code: string; name: string; score: number; rank: number }[];
  run_date: string;
}

function generateMockMultiPick(factorIds: string[], allFactors: FactorInfo[]): MockMultiPickResult {
  const factors = allFactors.filter((f) => factorIds.includes(f.id));
  return {
    config: {
      factors: factors.map((f, i) => ({ factor_id: f.id, weight: Number((1 / factors.length).toFixed(2)) })),
      n_stocks: 10,
      weight_mode: 'equal',
    },
    picks: [
      { code: 'SH.600519', name: '贵州茅台', score: 0.872, rank: 1 },
      { code: 'SZ.000858', name: '五粮液', score: 0.834, rank: 2 },
      { code: 'SZ.300750', name: '宁德时代', score: 0.810, rank: 3 },
      { code: 'SH.601318', name: '中国平安', score: 0.798, rank: 4 },
      { code: 'SH.600036', name: '招商银行', score: 0.785, rank: 5 },
      { code: 'SZ.002594', name: '比亚迪', score: 0.762, rank: 6 },
      { code: 'SH.600030', name: '中信证券', score: 0.745, rank: 7 },
      { code: 'SZ.000333', name: '美的集团', score: 0.720, rank: 8 },
      { code: 'SZ.002415', name: '海康威视', score: 0.698, rank: 9 },
      { code: 'SH.600276', name: '恒瑞医药', score: 0.675, rank: 10 },
    ],
    run_date: new Date().toISOString().slice(0, 10),
  };
}

export default function FactorPanel() {
  const [selectedFactor, setSelectedFactor] = useState<string>();
  const addToast = useAppStore((s) => s.addToast);

  const icMutation = useICAnalysis();
  const layerMutation = useLayerBacktest();
  const decayMutation = useFactorDecay();
  const pickerMutation = useStockPicker();
  const { data: allFactors, isLoading: factorsLoading } = useFactors();

  const [icResult, setIcResult] = useState<ICAnalysisResult | null>(null);
  const [layerResult, setLayerResult] = useState<LayerBacktestResult | null>(null);
  const [decayResult, setDecayResult] = useState<FactorDecayResult | null>(null);

  // P1-8: Multi-factor state
  const [multiSelected, setMultiSelected] = useState<Set<string>>(new Set());
  const [multiWeights, setMultiWeights] = useState<Record<string, number>>({});
  const [multiResult, setMultiResult] = useState<MockMultiPickResult | null>(null);
  const [multiLoading, setMultiLoading] = useState(false);

  const handleIC = () => {
    if (!selectedFactor) return;
    // 或val mutation: mutateAsync({ data: Body }), data 返回 Response200 需要解包
    icMutation.mutate(
      { data: { factor_id: selectedFactor } },
      {
        onSuccess: (resp) => {
          const data = (resp as unknown as { data?: ICAnalysisResult })?.data ?? null;
          setIcResult(data);
        },
      },
    );
  };

  const handleLayer = () => {
    if (!selectedFactor) return;
    layerMutation.mutate(
      { data: { factor_id: selectedFactor, n_groups: 5 } },
      {
        onSuccess: (resp) => {
          const data = (resp as unknown as { data?: LayerBacktestResult })?.data ?? null;
          setLayerResult(data);
        },
      },
    );
  };

  const handleDecay = () => {
    if (!selectedFactor) return;
    decayMutation.mutate(
      { data: { factor_id: selectedFactor, max_days: 20 } },
      {
        onSuccess: (resp) => {
          const data = (resp as unknown as { data?: FactorDecayResult })?.data ?? null;
          setDecayResult(data);
        },
      },
    );
  };

  const handlePick = () => {
    if (!selectedFactor) return;
    // 或val mutation: 完整 body 包装在 data 字段
    pickerMutation.mutate({
      data: {
        factors: [{ factor_id: selectedFactor, weight: 1.0 }],
        n_stocks: 10,
        weight_mode: 'equal',
      },
    });
  };

  // P1-8: Multi-factor checkbox toggle
  const handleToggleMultiFactor = (factorId: string) => {
    setMultiSelected((prev) => {
      const next = new Set(prev);
      if (next.has(factorId)) {
        next.delete(factorId);
      } else {
        next.add(factorId);
      }
      return next;
    });
  };

  // P1-8: Weight slider change
  const handleWeightChange = (factorId: string, value: number) => {
    setMultiWeights((prev) => ({ ...prev, [factorId]: value }));
  };

  // P1-8: Run multi-factor pick
  const handleMultiPick = useCallback(async () => {
    if (multiSelected.size === 0) {
      addToast('请至少选择一个因子', 'warning');
      return;
    }
    setMultiLoading(true);
    try {
      // Real: await apiClient.post('/api/factors/pick', config);
      await new Promise((r) => setTimeout(r, 800));
      const result = generateMockMultiPick(Array.from(multiSelected), allFactors ?? []);
      setMultiResult(result);
      addToast(`选股完成，共 ${result.picks.length} 只`, 'success');
    } catch {
      addToast('多因子选股失败', 'error');
    } finally {
      setMultiLoading(false);
    }
  }, [multiSelected, allFactors, addToast]);

  const isRunning = icMutation.isPending || layerMutation.isPending || decayMutation.isPending || pickerMutation.isPending;

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        因子分析
      </Typography>

      {/* Factor List */}
      <FactorList selectedFactor={selectedFactor} onSelect={setSelectedFactor} />

      {/* Actions */}
      {selectedFactor && (
        <>
          <Divider />
          <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
            <Button
              variant="outlined"
              size="small"
              onClick={handleIC}
              disabled={isRunning}
              startIcon={icMutation.isPending ? <CircularProgress size={14} /> : null}
            >
              IC分析
            </Button>
            <Button
              variant="outlined"
              size="small"
              onClick={handleLayer}
              disabled={isRunning}
              startIcon={layerMutation.isPending ? <CircularProgress size={14} /> : null}
            >
              分层回测
            </Button>
            <Button
              variant="outlined"
              size="small"
              onClick={handleDecay}
              disabled={isRunning}
              startIcon={decayMutation.isPending ? <CircularProgress size={14} /> : null}
            >
              因子衰减
            </Button>
            <Button
              variant="outlined"
              size="small"
              onClick={handlePick}
              disabled={isRunning}
              startIcon={pickerMutation.isPending ? <CircularProgress size={14} /> : null}
            >
              多因子选股
            </Button>
          </Box>
        </>
      )}

      {/* ---- P1-8: Multi-factor combination UI ---- */}
      <Divider />
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        多因子组合
      </Typography>

      {factorsLoading ? (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
          {[1, 2, 3].map((i) => <Skeleton key={i} variant="rectangular" height={40} sx={{ borderRadius: 1 }} />)}
        </Box>
      ) : allFactors && allFactors.length > 0 ? (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {allFactors.map((factor) => {
            const checked = multiSelected.has(factor.id);
            const weight = multiWeights[factor.id] ?? 50;
            return (
              <Box
                key={factor.id}
                sx={{
                  p: 1,
                  borderRadius: 1,
                  bgcolor: COLORS.bgCard,
                  border: `1px solid ${checked ? COLORS.accentPrimary : COLORS.borderColor}`,
                  transition: 'border-color 0.15s',
                }}
              >
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                  <Checkbox
                    size="small"
                    checked={checked}
                    onChange={() => handleToggleMultiFactor(factor.id)}
                    sx={{ color: COLORS.textMuted, '&.Mui-checked': { color: COLORS.accentPrimary }, p: 0.25 }}
                  />
                  <Box sx={{ flex: 1, minWidth: 0 }}>
                    <Typography sx={{ fontSize: 11, fontWeight: 500, color: COLORS.textPrimary }}>
                      {factor.name}
                    </Typography>
                    {checked && (
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 0.25 }}>
                        <Typography sx={{ fontSize: 9, color: COLORS.textMuted, flexShrink: 0 }}>
                          权重
                        </Typography>
                        <Slider
                          size="small"
                          min={0}
                          max={100}
                          value={weight}
                          onChange={(_, v) => handleWeightChange(factor.id, v as number)}
                          sx={{
                            color: COLORS.accentPrimary,
                            '& .MuiSlider-thumb': { width: 12, height: 12 },
                            '& .MuiSlider-track': { height: 3 },
                            '& .MuiSlider-rail': { height: 3 },
                          }}
                        />
                        <Typography sx={{ fontSize: 9, color: COLORS.textSecondary, flexShrink: 0, fontFamily: 'monospace', minWidth: 24 }}>
                          {weight}
                        </Typography>
                      </Box>
                    )}
                  </Box>
                  <Chip
                    label={factor.category === 'technical' ? '技术' : '基本面'}
                    size="small"
                    sx={{
                      height: 16,
                      fontSize: 8,
                      bgcolor: factor.category === 'technical' ? '#3b82f622' : '#8b5cf622',
                      color: factor.category === 'technical' ? '#3b82f6' : '#8b5cf6',
                    }}
                  />
                </Box>
              </Box>
            );
          })}

          <Button
            variant="contained"
            size="small"
            onClick={handleMultiPick}
            disabled={multiSelected.size === 0 || multiLoading}
            startIcon={multiLoading ? <CircularProgress size={14} /> : null}
            sx={{ fontSize: 11, textTransform: 'none' }}
          >
            {multiLoading ? '计算中...' : '开始选股'}
          </Button>

          {/* Multi-factor result table */}
          {multiResult && (
            <>
              <Divider />
              <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 11 }}>
                  选股结果 ({multiResult.picks.length} 只)
                </Typography>
                <Typography sx={{ fontSize: 9, color: COLORS.textMuted }}>
                  {multiResult.run_date}
                </Typography>
              </Box>
              <TableContainer
                sx={{
                  maxHeight: 250,
                  bgcolor: COLORS.bgCard,
                  borderRadius: 1,
                  border: `1px solid ${COLORS.borderColor}`,
                }}
              >
                <Table size="small" stickyHeader>
                  <TableHead>
                    <TableRow>
                      <TableCell sx={{ py: 0.5, fontSize: 10, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary, fontWeight: 600 }}>排名</TableCell>
                      <TableCell sx={{ py: 0.5, fontSize: 10, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary, fontWeight: 600 }}>代码</TableCell>
                      <TableCell sx={{ py: 0.5, fontSize: 10, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary, fontWeight: 600 }}>名称</TableCell>
                      <TableCell align="right" sx={{ py: 0.5, fontSize: 10, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary, fontWeight: 600 }}>得分</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {multiResult.picks.map((pick) => (
                      <TableRow key={pick.code} hover>
                        <TableCell sx={{ py: 0.5, fontSize: 10, color: COLORS.textMuted }}>{pick.rank}</TableCell>
                        <TableCell sx={{ py: 0.5, fontSize: 10, color: COLORS.textPrimary, fontFamily: 'monospace' }}>{pick.code}</TableCell>
                        <TableCell sx={{ py: 0.5, fontSize: 10, color: COLORS.textPrimary }}>{pick.name}</TableCell>
                        <TableCell align="right" sx={{ py: 0.5, fontSize: 10 }}>
                          <Chip
                            label={pick.score.toFixed(4)}
                            size="small"
                            sx={{
                              height: 18,
                              fontSize: 9,
                              fontWeight: 600,
                              bgcolor: pick.score >= 0.8 ? `${COLORS.colorDown}22` : `${COLORS.accentSecondary}22`,
                              color: pick.score >= 0.8 ? COLORS.colorDown : COLORS.accentSecondary,
                            }}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </>
          )}
        </Box>
      ) : (
        <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12, textAlign: 'center', py: 1 }}>
          暂无可用因子
        </Typography>
      )}

      {/* Results */}
      {icResult && (
        <>
          <Divider />
          <ICAnalysis result={icResult} />
        </>
      )}

      {layerResult && (
        <>
          <Divider />
          <LayeredBacktest result={layerResult} />
        </>
      )}

      {decayResult && (
        <>
          <Divider />
          <FactorDecay result={decayResult} />
        </>
      )}

      {pickerMutation.data && (() => {
        const picksData = (pickerMutation.data as unknown as { data?: StockPickerResponse })?.data;
        const picks = picksData?.picks ?? [];
        if (picks.length === 0) return null;
        return (
          <>
            <Divider />
            <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
              选股结果 ({picks.length} 只)
            </Typography>
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
              {picks.map((pick) => (
                <Box
                  key={pick.code}
                  sx={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    py: 0.5,
                    px: 1,
                    borderRadius: 1,
                    bgcolor: COLORS.bgCard,
                  }}
                >
                  <Box>
                    <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
                      {pick.code}
                    </Typography>
                    <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                      {pick.name}
                    </Typography>
                  </Box>
                  <Typography variant="body2" sx={{ fontSize: 12, color: COLORS.accentPrimary }}>
                    {pick.score.toFixed(4)}
                  </Typography>
                </Box>
              ))}
            </Box>
          </>
        );
      })()}

      {/* Errors */}
      {(icMutation.isError || layerMutation.isError || decayMutation.isError || pickerMutation.isError) && (
        <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12 }}>
          操作失败，请重试
        </Typography>
      )}
    </Box>
  );
}
