/**
 * FactorDecay - Factor decay analysis chart.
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
import type { FactorDecayResult } from '@/types/factor';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

interface FactorDecayProps {
  result: FactorDecayResult;
}

export default function FactorDecay({ result }: FactorDecayProps) {
  const chartData = useMemo(
    () => ({
      labels: result.ic_by_day.map((d) => `${d.days}天`),
      datasets: [
        {
          label: 'IC值',
          data: result.ic_by_day.map((d) => d.ic),
          borderColor: COLORS.accentSecondary,
          backgroundColor: `${COLORS.accentSecondary}33`,
          fill: true,
          tension: 0.3,
          pointRadius: 3,
          borderWidth: 2,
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
          ticks: { color: COLORS.textMuted, font: { size: 10 } },
          grid: { display: false },
        },
        y: {
          ticks: { color: COLORS.textMuted, font: { size: 10 } },
          grid: { color: `${COLORS.borderColor}66` },
        },
      },
    }),
    []
  );

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        因子衰减分析
      </Typography>

      <Box sx={{ p: 1, borderRadius: 1, bgcolor: COLORS.bgCard }}>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          半衰期
        </Typography>
        <Typography variant="body2" sx={{ fontWeight: 600, fontSize: 14, color: COLORS.accentSecondary }}>
          {result.half_life} 天
        </Typography>
      </Box>

      <Box sx={{ height: 200, width: '100%' }}>
        <Line data={chartData} options={options} />
      </Box>
    </Box>
  );
}
