/**
 * ChartTypeSelector - Dropdown for selecting chart type (candlestick, line, etc.).
 * Filters by current market (e.g. US market hides timeshare).
 */

import { FormControl, InputLabel, MenuItem, Select, type SelectChangeEvent } from '@mui/material';
import type React from 'react';
import { ChartTypeRegistry } from '../adapters/ChartTypeRegistry';
import { MarketRegistry } from '../markets/MarketRegistry';
import type { ChartTypeVariant } from '../types';

export interface ChartTypeSelectorProps {
  value: ChartTypeVariant;
  marketId: 'ashare' | 'hkstock' | 'usstock';
  onChange: (variant: ChartTypeVariant) => void;
  size?: 'small' | 'medium';
}

export const ChartTypeSelector: React.FC<ChartTypeSelectorProps> = ({ value, marketId, onChange, size = 'small' }) => {
  const market = MarketRegistry.getAll().find((m) => m.id === marketId) ?? MarketRegistry.getDefault();
  const availableTypes = ChartTypeRegistry.getAvailableTypes(market);

  return (
    <FormControl size={size} sx={{ minWidth: 120 }}>
      <InputLabel id="chart-type-selector-label">图表</InputLabel>
      <Select
        labelId="chart-type-selector-label"
        id="chart-type-selector"
        value={value}
        label="图表"
        onChange={(e: SelectChangeEvent) => onChange(e.target.value as ChartTypeVariant)}
      >
        {availableTypes.map((variant) => {
          const adapter = ChartTypeRegistry.get(variant);
          return (
            <MenuItem key={variant} value={variant}>
              {adapter.label}
            </MenuItem>
          );
        })}
      </Select>
    </FormControl>
  );
};

export default ChartTypeSelector;
