/**
 * BacktestProgressPanel - Shows real-time backtest progress.
 * Reads progressPercent, progressVisible, progressTaskId from useAppStore.
 * Displays a MUI LinearProgress bar with phase description and percentage.
 */

import { useEffect, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import LinearProgress from '@mui/material/LinearProgress';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import { useAppStore } from '@/stores/useAppStore';

/** Resolve human-readable phase from percentage */
function getPhaseDetail(percent: number): { phase: string; description: string } {
  if (percent <= 0) return { phase: '等待中', description: '任务已排队，等待执行...' };
  if (percent <= 20) return { phase: '数据准备', description: '正在从数据源获取历史行情数据...' };
  if (percent <= 60) return { phase: '策略计算', description: '正在执行回测算法，计算交易信号...' };
  if (percent < 100) return { phase: '生成报告', description: '正在汇总结果，生成分析报告...' };
  return { phase: '完成', description: '回测任务已全部完成' };
}

export default function BacktestProgressPanel() {
  const progressPercent = useAppStore((s) => s.progressPercent);
  const progressVisible = useAppStore((s) => s.progressVisible);
  const progressTaskId = useAppStore((s) => s.progressTaskId);
  const progressMessage = useAppStore((s) => s.progressMessage);
  const hideProgress = useAppStore((s) => s.hideProgress);

  const [doneAnimating, setDoneAnimating] = useState(false);

  const { phase, description } = getPhaseDetail(progressPercent);
  const isDone = progressPercent >= 100;

  // Auto-hide 3 seconds after completing
  useEffect(() => {
    if (!isDone) {
      setDoneAnimating(false);
      return;
    }

    setDoneAnimating(true);
    const timer = setTimeout(() => {
      hideProgress();
      setDoneAnimating(false);
    }, 3000);

    return () => clearTimeout(timer);
  }, [isDone, hideProgress]);

  // Empty state
  if (!progressVisible && !progressTaskId) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          回测进度
        </Typography>
        <Box sx={{ textAlign: 'center', py: 4 }}>
          <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
            无进行中的回测任务
          </Typography>
        </Box>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          回测进度
        </Typography>
        {progressTaskId && (
          <Chip
            label={`任务 ID: ${progressTaskId.slice(0, 8)}...`}
            size="small"
            sx={{
              height: 18,
              fontSize: 9,
              bgcolor: COLORS.bgCard,
              color: COLORS.textMuted,
              fontFamily: 'monospace',
            }}
          />
        )}
      </Box>

      {/* Phase indicator */}
      <Box
        sx={{
          p: 2,
          borderRadius: 1,
          bgcolor: COLORS.bgCard,
          border: `1px solid ${doneAnimating ? COLORS.colorDown : COLORS.borderColor}`,
          transition: 'border-color 0.3s',
        }}
      >
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
          <Box>
            <Typography sx={{ fontSize: 13, fontWeight: 600, color: COLORS.textPrimary }}>
              {phase}
            </Typography>
            <Typography sx={{ fontSize: 11, color: COLORS.textSecondary, mt: 0.25 }}>
              {description}
            </Typography>
          </Box>
          <Typography
            sx={{
              fontSize: 20,
              fontWeight: 700,
              color: doneAnimating ? COLORS.colorDown : COLORS.accentPrimary,
              fontVariantNumeric: 'tabular-nums',
              transition: 'color 0.3s',
            }}
          >
            {progressPercent}%
          </Typography>
        </Box>

        <LinearProgress
          variant="determinate"
          value={progressPercent}
          sx={{
            height: 6,
            borderRadius: 3,
            bgcolor: COLORS.bgPrimary,
            '& .MuiLinearProgress-bar': {
              borderRadius: 3,
              bgcolor: doneAnimating
                ? COLORS.colorDown
                : `linear-gradient(90deg, ${COLORS.accentPrimary}, ${COLORS.accentSecondary})`,
              transition: 'transform 0.4s ease',
            },
          }}
        />

        {/* Done message */}
        {doneAnimating && (
          <Typography
            sx={{
              fontSize: 12,
              color: COLORS.colorDown,
              fontWeight: 600,
              mt: 1,
              textAlign: 'center',
            }}
          >
            ✅ 回测完成，3秒后自动关闭
          </Typography>
        )}
      </Box>

      {/* Progress detail message */}
      {progressMessage && !doneAnimating && (
        <Typography sx={{ fontSize: 11, color: COLORS.textMuted, fontFamily: 'monospace' }}>
          {progressMessage}
        </Typography>
      )}
    </Box>
  );
}
