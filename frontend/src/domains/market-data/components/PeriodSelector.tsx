/**
 * PeriodSelector - Dropdown for selecting K-line period.
 * Pure presentational component. No data fetching.
 */

import { FormControl, InputLabel, MenuItem, Select, type SelectChangeEvent } from '@mui/material';
import type React from 'react';
import { KLINE_PERIOD_OPTIONS, type KLinePeriod } from '../types/KLinePeriod';

export interface PeriodSelectorProps {
  value: KLinePeriod;
  onChange: (period: KLinePeriod) => void;
  size?: 'small' | 'medium';
}

export const PeriodSelector: React.FC<PeriodSelectorProps> = ({ value, onChange, size = 'small' }) => {
  return (
    <FormControl size={size} sx={{ minWidth: 100 }}>
      <InputLabel id="period-selector-label">周期</InputLabel>
      <Select
        labelId="period-selector-label"
        id="period-selector"
        value={value}
        label="周期"
        onChange={(e: SelectChangeEvent) => onChange(e.target.value as KLinePeriod)}
      >
        {KLINE_PERIOD_OPTIONS.map((opt) => (
          <MenuItem key={opt.value} value={opt.value}>
            {opt.label}
          </MenuItem>
        ))}
      </Select>
    </FormControl>
  );
};

export default PeriodSelector;
