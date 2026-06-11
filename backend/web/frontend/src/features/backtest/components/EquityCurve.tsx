/**
 * EquityCurve - Chart.js line chart for backtest equity curve.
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
import type { EquityCurvePoint } from '@/types/backtest';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

interface EquityCurveProps {
  data: EquityCurvePoint[];
}

export default function EquityCurve({ data }: EquityCurveProps) {
  const chartData = useMemo(
    () => ({
      labels: data.map((d) => d.time_key),
      datasets: [
        {
          label: '策略净值',
          data: data.map((d) => d.equity),
          borderColor: COLORS.accentPrimary,
          backgroundColor: `${COLORS.accentPrimary}33`,
          fill: true,
          tension: 0.3,
          pointRadius: 0,
          borderWidth: 2,
        },
        ...(data[0]?.benchmark !== undefined
          ? [
              {
                label: '基准',
                data: data.map((d) => d.benchmark ?? 0),
                borderColor: COLORS.textMuted,
                backgroundColor: 'transparent',
                fill: false,
                tension: 0.3,
                pointRadius: 0,
                borderWidth: 1,
                borderDash: [5, 5],
              },
            ]
          : []),
      ],
    }),
    [data]
  );

  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          position: 'top' as const,
          labels: { color: COLORS.textSecondary, font: { size: 11 } },
        },
        tooltip: {
          mode: 'index' as const,
          intersect: false,
        },
      },
      scales: {
        x: {
          display: true,
          ticks: { color: COLORS.textMuted, maxTicksLimit: 8, font: { size: 10 } },
          grid: { color: `${COLORS.borderColor}66` },
        },
        y: {
          display: true,
          ticks: { color: COLORS.textMuted, font: { size: 10 } },
          grid: { color: `${COLORS.borderColor}66` },
        },
      },
      interaction: {
        mode: 'nearest' as const,
        axis: 'x' as const,
        intersect: false,
      },
    }),
    []
  );

  if (data.length === 0) {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 200 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
          暂无收益数据
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ height: 250, width: '100%' }}>
      <Line data={chartData} options={options} />
    </Box>
  );
}
