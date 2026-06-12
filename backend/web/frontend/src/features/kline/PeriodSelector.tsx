/**
 * PeriodSelector - K-line period toggle buttons.
 */

import Box from '@mui/material/Box';
import { COLORS } from '@/config/constants';
import type { KLinePeriod } from '@/types/common';

interface PeriodSelectorProps {
  currentPeriod: KLinePeriod;
  onPeriodChange: (period: KLinePeriod) => void;
}

const PERIODS: { value: KLinePeriod; label: string }[] = [
  { value: '1m', label: '1分' },
  { value: '3m', label: '3分' },
  { value: '5m', label: '5分' },
  { value: '10m', label: '10分' },
  { value: '15m', label: '15分' },
  { value: '30m', label: '30分' },
  { value: '60m', label: '60分' },
  { value: '120m', label: '120分' },
  { value: 'day', label: '日线' },
  { value: 'week', label: '周线' },
  { value: 'month', label: '月线' },
  { value: 'quarter', label: '季线' },
  { value: 'year', label: '年线' },
];

const PeriodSelector: React.FC<PeriodSelectorProps> = ({
  currentPeriod,
  onPeriodChange,
}) => {
  return (
    <Box
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: 0.75,
        mb: 1.5,
      }}
    >
      {PERIODS.map((period) => (
        <Box
          key={period.value}
          onClick={() => onPeriodChange(period.value)}
          sx={{
            px: 1.25,
            py: 0.6,
            bgcolor: currentPeriod === period.value ? 'rgba(59, 130, 246, 0.2)' : COLORS.bgCard,
            border: `1px solid ${currentPeriod === period.value ? COLORS.accentPrimary : COLORS.borderColor}`,
            borderRadius: 0.5,
            color: currentPeriod === period.value ? COLORS.accentSecondary : COLORS.textSecondary,
            fontSize: 12,
            cursor: 'pointer',
            transition: 'all 0.15s ease',
            fontWeight: currentPeriod === period.value ? 500 : 400,
            '&:hover': {
              bgcolor: '#292e36',
              color: COLORS.textPrimary,
            },
          }}
        >
          {period.label}
        </Box>
      ))}
    </Box>
  );
};

export default PeriodSelector;
