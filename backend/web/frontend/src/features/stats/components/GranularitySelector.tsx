/**
 * GranularitySelector - Select stats granularity and time range.
 * P1-9: Added custom start/end date pickers.
 */

import Box from '@mui/material/Box';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Typography from '@mui/material/Typography';
import TextField from '@mui/material/TextField';
import { COLORS } from '@/config/constants';
import type { GranularityType, TimeRangePreset } from '@/types/common';

interface GranularitySelectorProps {
  granularity: GranularityType;
  onGranularityChange: (g: GranularityType) => void;
  range: TimeRangePreset;
  onRangeChange: (r: TimeRangePreset) => void;
  /** P1-9: Custom date range */
  customStartDate?: string;
  customEndDate?: string;
  onCustomStartDateChange?: (v: string) => void;
  onCustomEndDateChange?: (v: string) => void;
}

const GRANULARITIES: { value: GranularityType; label: string }[] = [
  { value: 'K_1M', label: '1分' },
  { value: 'K_5M', label: '5分' },
  { value: 'K_30M', label: '30分' },
  { value: 'K_60M', label: '60分' },
  { value: 'K_DAY', label: '日线' },
  { value: 'K_WEEK', label: '周线' },
  { value: 'K_MON', label: '月线' },
];

const RANGES: { value: TimeRangePreset; label: string }[] = [
  { value: '30d', label: '30天' },
  { value: '90d', label: '90天' },
  { value: '1y', label: '1年' },
  { value: '3y', label: '3年' },
];

export default function GranularitySelector({
  granularity,
  onGranularityChange,
  range,
  onRangeChange,
  customStartDate,
  customEndDate,
  onCustomStartDateChange,
  onCustomEndDateChange,
}: GranularitySelectorProps) {
  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5, display: 'block' }}>
          粒度
        </Typography>
        <ToggleButtonGroup
          value={granularity}
          exclusive
          onChange={(_, v) => v && onGranularityChange(v)}
          size="small"
          fullWidth
        >
          {GRANULARITIES.map((g) => (
            <ToggleButton key={g.value} value={g.value} sx={{ py: 0.25, fontSize: 11, textTransform: 'none' }}>
              {g.label}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>

      <Box>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5, display: 'block' }}>
          时间范围
        </Typography>
        <ToggleButtonGroup
          value={range}
          exclusive
          onChange={(_, v) => v && onRangeChange(v)}
          size="small"
          fullWidth
        >
          {RANGES.map((r) => (
            <ToggleButton key={r.value} value={r.value} sx={{ py: 0.25, fontSize: 11, textTransform: 'none' }}>
              {r.label}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>

      {/* P1-9: Custom date range */}
      <Box>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5, display: 'block' }}>
          自定义日期范围
        </Typography>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <TextField
            size="small"
            type="date"
            label="开始"
            value={customStartDate ?? ''}
            onChange={(e) => onCustomStartDateChange?.(e.target.value)}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11, py: 0.5 } }}
            sx={{
              flex: 1,
              '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor },
              '& .MuiInputBase-root': { bgcolor: COLORS.bgCard },
            }}
          />
          <TextField
            size="small"
            type="date"
            label="结束"
            value={customEndDate ?? ''}
            onChange={(e) => onCustomEndDateChange?.(e.target.value)}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11, py: 0.5 } }}
            sx={{
              flex: 1,
              '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor },
              '& .MuiInputBase-root': { bgcolor: COLORS.bgCard },
            }}
          />
        </Box>
      </Box>
    </Box>
  );
}
