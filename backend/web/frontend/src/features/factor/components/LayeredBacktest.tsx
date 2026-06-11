/**
 * LayeredBacktest - Layer backtest result display.
 */

import { useMemo } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import { Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Tooltip,
  Legend,
} from 'chart.js';
import { COLORS } from '@/config/constants';
import type { LayerBacktestResult } from '@/types/factor';

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

interface LayeredBacktestProps {
  result: LayerBacktestResult;
}

export default function LayeredBacktest({ result }: LayeredBacktestProps) {
  const chartData = useMemo(
    () => ({
      labels: result.groups.map((g) => `分组 ${g.group_id}`),
      datasets: [
        {
          label: '年化收益 (%)',
          data: result.groups.map((g) => g.annual_return * 100),
          backgroundColor: result.groups.map((g) =>
            g.annual_return >= 0 ? `${COLORS.colorDown}88` : `${COLORS.colorUp}88`
          ),
          borderColor: result.groups.map((g) =>
            g.annual_return >= 0 ? COLORS.colorDown : COLORS.colorUp
          ),
          borderWidth: 1,
          borderRadius: 4,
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
        legend: { display: false },
      },
      scales: {
        x: {
          ticks: { color: COLORS.textMuted, font: { size: 10 } },
          grid: { display: false },
        },
        y: {
          ticks: { color: COLORS.textMuted, font: { size: 10 }, callback: (v: unknown) => `${v}%` },
          grid: { color: `${COLORS.borderColor}66` },
        },
      },
    }),
    []
  );

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        分层回测 (分组数: {result.n_groups})
      </Typography>

      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
        <MetricItem label="多空收益" value={`${(result.long_short_return * 100).toFixed(2)}%`} />
        <MetricItem label="单调性" value={result.monotonicity.toFixed(4)} />
      </Box>

      <Box sx={{ height: 200, width: '100%' }}>
        <Bar data={chartData} options={options} />
      </Box>

      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
        {result.groups.map((g) => (
          <Box
            key={g.group_id}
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
            <Typography variant="caption" sx={{ fontSize: 11 }}>
              分组 {g.group_id}
            </Typography>
            <Box sx={{ display: 'flex', gap: 2 }}>
              <Typography
                variant="caption"
                sx={{
                  fontSize: 11,
                  color: g.annual_return >= 0 ? COLORS.colorDown : COLORS.colorUp,
                }}
              >
                {(g.annual_return * 100).toFixed(2)}%
              </Typography>
              <Typography variant="caption" sx={{ fontSize: 11, color: COLORS.textMuted }}>
                夏普: {g.sharpe.toFixed(2)}
              </Typography>
            </Box>
          </Box>
        ))}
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
