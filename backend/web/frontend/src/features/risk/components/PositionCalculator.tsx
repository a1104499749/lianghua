/**
 * PositionCalculator - Position sizing configuration.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Slider from '@mui/material/Slider';
import { COLORS } from '@/config/constants';
import type { PositionConfig, PositionSizerType } from '@/types/risk';

interface PositionCalculatorProps {
  config: PositionConfig;
  onChange: (config: PositionConfig) => void;
}

const SIZER_TYPES: { value: PositionSizerType; label: string }[] = [
  { value: 'fixed', label: '固定比例' },
  { value: 'kelly', label: '凯利公式' },
  { value: 'volatility', label: '波动率' },
];

export default function PositionCalculator({ config, onChange }: PositionCalculatorProps) {
  const update = (key: keyof PositionConfig, value: unknown) => {
    onChange({ ...config, [key]: value });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
        仓位管理
      </Typography>

      <FormControl size="small" fullWidth>
        <InputLabel>仓位方法</InputLabel>
        <Select
          value={config.type}
          label="仓位方法"
          onChange={(e) => update('type', e.target.value)}
        >
          {SIZER_TYPES.map((t) => (
            <MenuItem key={t.value} value={t.value}>
              {t.label}
            </MenuItem>
          ))}
        </Select>
      </FormControl>

      {config.type === 'fixed' && (
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            单笔仓位: {config.fixed_pct}%
          </Typography>
          <Slider
            value={config.fixed_pct}
            onChange={(_, v) => update('fixed_pct', v)}
            min={1}
            max={50}
            step={1}
            size="small"
            sx={{ mt: 0.5 }}
          />
        </Box>
      )}

      <Box>
        <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
          单股上限: {config.max_single_position_pct}%
        </Typography>
        <Slider
          value={config.max_single_position_pct}
          onChange={(_, v) => update('max_single_position_pct', v)}
          min={5}
          max={100}
          step={5}
          size="small"
          sx={{ mt: 0.5 }}
        />
      </Box>
    </Box>
  );
}
