/**
 * ICAnalysis - IC analysis result display.
 */

import { useMemo } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { Line } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend,
} from 'chart.js';
import { COLORS } from '@/config/constants';
import type { ICAnalysisResult } from '@/types/factor';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

interface ICAnalysisProps {
  result: ICAnalysisResult;
}

export default function ICAnalysis({ result }: ICAnalysisProps) {
  const chartData = useMemo(
    () => ({
      labels: result.ic_series.map((d) => d.date),
      datasets: [
        {
          label: 'IC值',
          data: result.ic_series.map((d) => d.ic),
          borderColor: COLORS.accentPrimary,
          backgroundColor: `${COLORS.accentPrimary}33`,
          fill: false,
          tension: 0.3,
          pointRadius: 1,
          borderWidth: 1.5,
        },
        {
          label: '零线',
          data: result.ic_series.map(() => 0),
          borderColor: COLORS.textMuted,
          borderDash: [5, 5],
          borderWidth: 1,
          pointRadius: 0,
          fill: false,
        },
      ],
    }),
    [result]
  );

  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          position: 'top' as const,
          labels: { color: COLORS.textSecondary, font: { size: 10 } },
        },
      },
      scales: {
        x: {
          ticks: { color: COLORS.textMuted, maxTicksLimit: 8, font: { size: 9 } },
          grid: { display: false },
        },
        y: {
          ticks: { color: COLORS.textMuted, font: { size: 9 } },
          grid: { color: `${COLORS.borderColor}66` },
        },
      },
    }),
    []
  );

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        IC 分析结果
      </Typography>

      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 1 }}>
        <MetricItem label="IC均值" value={result.ic_mean.toFixed(4)} />
        <MetricItem label="IC标准差" value={result.ic_std.toFixed(4)} />
        <MetricItem label="IC_IR" value={result.ic_ir.toFixed(4)} />
        <MetricItem label="IC正比例" value={`${(result.ic_positive_ratio * 100).toFixed(1)}%`} />
      </Box>

      <Box sx={{ height: 200, width: '100%' }}>
        <Line data={chartData} options={options} />
      </Box>
    </Box>
  );
}

function MetricItem({ label, value }: { label: string; value: string }) {
  return (
    <Box sx={{ p: 0.75, borderRadius: 1, bgcolor: COLORS.bgCard }}>
      <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, display: 'block' }}>
        {label}
      </Typography>
      <Typography variant="body2" sx={{ fontWeight: 500, fontSize: 12 }}>
        {value}
      </Typography>
    </Box>
  );
}
