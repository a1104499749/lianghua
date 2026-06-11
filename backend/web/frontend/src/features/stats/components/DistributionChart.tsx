/**
 * DistributionChart - Bar chart for volume/price distribution.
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

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

interface DistributionChartProps {
  title: string;
  labels: string[];
  values: number[];
  color?: string;
}

export default function DistributionChart({
  title,
  labels,
  values,
  color = COLORS.accentPrimary,
}: DistributionChartProps) {
  const chartData = useMemo(
    () => ({
      labels,
      datasets: [
        {
          label: title,
          data: values,
          backgroundColor: `${color}88`,
          borderColor: color,
          borderWidth: 1,
          borderRadius: 4,
        },
      ],
    }),
    [labels, values, title, color]
  );

  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          mode: 'index' as const,
          intersect: false,
        },
      },
      scales: {
        x: {
          ticks: { color: COLORS.textMuted, font: { size: 10 }, maxRotation: 45 },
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

  if (labels.length === 0) {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: 200 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
          暂无分布数据
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ height: 200, width: '100%' }}>
      <Bar data={chartData} options={options} />
    </Box>
  );
}
