/**
 * StrategySelector - Dropdown for selecting backtest strategy.
 */

import Box from '@mui/material/Box';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import type { BacktestStrategy } from '@/types/backtest';

interface StrategySelectorProps {
  value: BacktestStrategy;
  onChange: (strategy: BacktestStrategy) => void;
}

const STRATEGIES: { value: BacktestStrategy; label: string }[] = [
  { value: 'ma_cross', label: '均线交叉 (MA Cross)' },
  { value: 'multi_ma', label: '多均线策略 (Multi MA)' },
];

export default function StrategySelector({ value, onChange }: StrategySelectorProps) {
  return (
    <Box>
      <FormControl fullWidth size="small">
        <InputLabel>策略类型</InputLabel>
        <Select
          value={value}
          label="策略类型"
          onChange={(e) => onChange(e.target.value as BacktestStrategy)}
        >
          {STRATEGIES.map((s) => (
            <MenuItem key={s.value} value={s.value}>
              {s.label}
            </MenuItem>
          ))}
        </Select>
      </FormControl>
    </Box>
  );
}
