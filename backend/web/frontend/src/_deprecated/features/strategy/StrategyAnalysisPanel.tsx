/**
 * StrategyAnalysisPanel - Strategy selection and analysis results.
 * Displays strategy metadata, performance metrics, and signal table.
 *
 * TODO: 替换为真实 API 后端就绪后移除 mock 数据
 */

import { useEffect, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Select from '@mui/material/Select';
import MenuItem from '@mui/material/MenuItem';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import Button from '@mui/material/Button';
import Chip from '@mui/material/Chip';
import Card from '@mui/material/Card';
import CardContent from '@mui/material/CardContent';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Skeleton from '@mui/material/Skeleton';
import CircularProgress from '@mui/material/CircularProgress';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';
import { useStockStore } from '@/stores/useStockStore';
import strategyService from '@/services/strategyService';
import type { StrategyInfo, StrategyAnalysisResult, StrategySignal } from '@/types/strategy';

/** Maps category to a display label and color */
const CATEGORY_CONFIG: Record<StrategyInfo['category'], { label: string; color: string }> = {
  trend: { label: '趋势跟踪', color: '#3b82f6' },
  mean_reversion: { label: '均值回归', color: '#8b5cf6' },
  momentum: { label: '动量策略', color: '#f97316' },
  arbitrage: { label: '套利策略', color: '#06b6d4' },
  ml: { label: '机器学习', color: '#ec4899' },
  custom: { label: '自定义', color: '#14b8a6' },
};

export default function StrategyAnalysisPanel() {
  const currentStock = useStockStore((s) => s.currentStock);
  const strategies = useAppStore((s) => s.strategies);
  const selectedStrategy = useAppStore((s) => s.selectedStrategy);
  const setStrategies = useAppStore((s) => s.setStrategies);
  const setSelectedStrategy = useAppStore((s) => s.setSelectedStrategy);
  const addToast = useAppStore((s) => s.addToast);

  const [analysisResult, setAnalysisResult] = useState<StrategyAnalysisResult | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Load strategies on mount
  useEffect(() => {
    const load = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const data = await strategyService.fetchStrategies();
        setStrategies(data);
      } catch (err) {
        const msg = err instanceof Error ? err.message : '加载策略失败';
        setError(msg);
        addToast(msg, 'error');
      } finally {
        setIsLoading(false);
      }
    };
    load();
  }, [setStrategies, addToast]);

  // Reset analysis when stock or strategy changes
  useEffect(() => {
    setAnalysisResult(null);
    setError(null);
  }, [currentStock, selectedStrategy?.id]);

  const handleStrategyChange = (strategyId: string) => {
    const strategy = strategies.find((s) => s.id === strategyId);
    setSelectedStrategy(strategy ?? null);
  };

  const handleRunAnalysis = async () => {
    if (!currentStock || !selectedStrategy) return;
    setIsAnalyzing(true);
    setError(null);
    try {
      const result = await strategyService.fetchStrategyAnalysis(currentStock, selectedStrategy.id);
      setAnalysisResult(result);
    } catch (err) {
      const msg = err instanceof Error ? err.message : '策略分析失败';
      setError(msg);
      addToast(msg, 'error');
    } finally {
      setIsAnalyzing(false);
    }
  };

  // Loading state
  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          策略分析
        </Typography>
        <Skeleton variant="rectangular" height={48} />
        <Skeleton variant="rectangular" height={100} />
        <Skeleton variant="rectangular" height={200} />
      </Box>
    );
  }

  // Error state
  if (error && strategies.length === 0) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          策略分析
        </Typography>
        <Box sx={{ textAlign: 'center', py: 4 }}>
          <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12 }}>
            {error}
          </Typography>
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        策略分析
      </Typography>

      {/* Strategy selector */}
      <FormControl fullWidth size="small">
        <InputLabel sx={{ fontSize: 12 }}>选择策略</InputLabel>
        <Select
          value={selectedStrategy?.id ?? ''}
          onChange={(e) => handleStrategyChange(e.target.value)}
          label="选择策略"
          sx={{
            fontSize: 12,
            bgcolor: COLORS.bgCard,
            '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor },
          }}
        >
          <MenuItem value="" disabled sx={{ fontSize: 12 }}>
            <em>-- 请选择 --</em>
          </MenuItem>
          {strategies.map((s) => (
            <MenuItem key={s.id} value={s.id} sx={{ fontSize: 12 }}>
              {s.name}
            </MenuItem>
          ))}
        </Select>
      </FormControl>

      {/* Strategy info & performance */}
      {selectedStrategy && (
        <>
          {/* Description & category */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
            <Chip
              label={CATEGORY_CONFIG[selectedStrategy.category]?.label ?? selectedStrategy.category}
              size="small"
              sx={{
                height: 20,
                fontSize: 10,
                bgcolor: `${CATEGORY_CONFIG[selectedStrategy.category]?.color ?? '#888'}22`,
                color: CATEGORY_CONFIG[selectedStrategy.category]?.color ?? '#888',
              }}
            />
            <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, flex: 1 }}>
              {selectedStrategy.description}
            </Typography>
          </Box>

          {/* Performance cards */}
          {selectedStrategy.performance && (
            <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
              <PerfCard label="年化收益" value={`${selectedStrategy.performance.annual_return.toFixed(1)}%`} />
              <PerfCard label="夏普比率" value={selectedStrategy.performance.sharpe_ratio.toFixed(2)} />
              <PerfCard label="最大回撤" value={`${selectedStrategy.performance.max_drawdown.toFixed(1)}%`} highlight />
              <PerfCard label="胜率" value={`${selectedStrategy.performance.win_rate.toFixed(1)}%`} />
              <Box sx={{ gridColumn: '1 / -1' }}>
                <PerfCard
                  label="回测期间 / 交易次数"
                  value={`${selectedStrategy.performance.period} / ${selectedStrategy.performance.total_trades} 笔`}
                />
              </Box>
            </Box>
          )}

          {/* Run button */}
          <Button
            variant="contained"
            size="small"
            onClick={handleRunAnalysis}
            disabled={isAnalyzing || !currentStock}
            startIcon={isAnalyzing ? <CircularProgress size={14} /> : <PlayArrowIcon sx={{ fontSize: 16 }} />}
            sx={{ fontSize: 11, textTransform: 'none', py: 0.5 }}
          >
            {isAnalyzing ? '分析中...' : '运行分析'}
          </Button>

          {/* Error on analysis */}
          {error && analysisResult === null && (
            <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 11, textAlign: 'center' }}>
              {error}
            </Typography>
          )}

          {/* Signal table */}
          {analysisResult && (
            <SignalTable signals={analysisResult.signals} />
          )}
        </>
      )}

      {/* Empty state: no strategy selected */}
      {!selectedStrategy && strategies.length > 0 && (
        <Box sx={{ textAlign: 'center', py: 3 }}>
          <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
            请选择策略并运行分析
          </Typography>
        </Box>
      )}
    </Box>
  );
}

function PerfCard({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <Box
      sx={{
        p: 1,
        borderRadius: 1,
        bgcolor: COLORS.bgCard,
        border: highlight ? `1px solid ${COLORS.colorUp}44` : `1px solid ${COLORS.borderColor}`,
      }}
    >
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
        {label}
      </Typography>
      <Typography
        variant="body2"
        sx={{
          fontWeight: 600,
          fontSize: 12,
          color: highlight ? COLORS.colorUp : COLORS.textPrimary,
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

function SignalTable({ signals }: { signals: StrategySignal[] }) {
  const signalColor = (type: StrategySignal['type']) => {
    switch (type) {
      case 'buy': return COLORS.colorUp;
      case 'sell': return COLORS.colorDown;
      case 'hold': return COLORS.textMuted;
    }
  };

  const signalLabel = (type: StrategySignal['type']) => {
    switch (type) {
      case 'buy': return '买入';
      case 'sell': return '卖出';
      case 'hold': return '持有';
    }
  };

  return (
    <TableContainer
      sx={{
        maxHeight: 280,
        bgcolor: COLORS.bgCard,
        borderRadius: 1,
        border: `1px solid ${COLORS.borderColor}`,
      }}
    >
      <Table size="small" stickyHeader>
        <TableHead>
          <TableRow>
            <TableCell sx={{ py: 0.5, fontSize: 10, fontWeight: 600, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary }}>
              日期
            </TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 10, fontWeight: 600, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary }}>
              信号
            </TableCell>
            <TableCell align="right" sx={{ py: 0.5, fontSize: 10, fontWeight: 600, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary }}>
              价格
            </TableCell>
            <TableCell sx={{ py: 0.5, fontSize: 10, fontWeight: 600, bgcolor: COLORS.bgSecondary, color: COLORS.textSecondary }}>
              原因
            </TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {signals.map((signal, i) => (
            <TableRow key={`${signal.date}-${i}`} hover>
              <TableCell sx={{ py: 0.5, fontSize: 10, color: COLORS.textPrimary }}>
                {signal.date}
              </TableCell>
              <TableCell sx={{ py: 0.5 }}>
                <Chip
                  label={signalLabel(signal.type)}
                  size="small"
                  sx={{
                    height: 18,
                    fontSize: 9,
                    fontWeight: 600,
                    bgcolor: `${signalColor(signal.type)}22`,
                    color: signalColor(signal.type),
                  }}
                />
              </TableCell>
              <TableCell align="right" sx={{ py: 0.5, fontSize: 10, color: COLORS.textPrimary, fontFamily: 'monospace' }}>
                {signal.price.toFixed(2)}
              </TableCell>
              <TableCell sx={{ py: 0.5, fontSize: 10, color: COLORS.textSecondary }}>
                {signal.reason || '-'}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}
