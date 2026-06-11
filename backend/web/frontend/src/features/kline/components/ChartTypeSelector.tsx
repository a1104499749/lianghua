/**
 * ChartTypeSelector — Toggle button group for switching between
 * 7 chart types: Candlestick, Line, Heikin-Ashi, Hollow Candle, OHLC Bar,
 * Area, and TimeShare.
 *
 * TimeShare is disabled when the market doesn't support it.
 *
 * T02: 面板重构 — 扩展至 7 种类型
 * TODO: T03 指标交互增强
 */

import React from 'react';
import ToggleButton from '@mui/material/ToggleButton';
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup';
import Tooltip from '@mui/material/Tooltip';
import Box from '@mui/material/Box';
import { COLORS, CHART_TYPE_EXTENDED_LABELS } from '@/config/constants';
import type { ChartTypeVariant } from '@/types/common';

/** All 7 chart types in display order */
const CHART_TYPES: ChartTypeVariant[] = [
  'candlestick',
  'line',
  'heikin_ashi',
  'hollow_candle',
  'ohlc_bar',
  'area',
  'timeshare',
];

interface ChartTypeSelectorProps {
  /** Currently selected chart type */
  value: ChartTypeVariant;
  /** Callback when a new type is selected */
  onChange: (type: ChartTypeVariant) => void;
  /** T02: Whether the market supports time-share charts */
  supportsTimeShare?: boolean;
}

const ChartTypeSelector: React.FC<ChartTypeSelectorProps> = ({
  value,
  onChange,
  supportsTimeShare = true,
}) => {
  const handleChange = (
    _event: React.MouseEvent<HTMLElement>,
    newValue: ChartTypeVariant | null,
  ): void => {
    if (newValue !== null) {
      onChange(newValue);
    }
  };

  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 0.5,
      }}
    >
      <ToggleButtonGroup
        value={value}
        exclusive
        onChange={handleChange}
        size="small"
        sx={{
          '& .MuiToggleButton-root': {
            px: 1.25,
            py: 0.4,
            fontSize: 11,
            fontWeight: 600,
            color: COLORS.textMuted,
            border: `1px solid ${COLORS.borderColor}`,
            borderRadius: '4px !important',
            textTransform: 'none',
            lineHeight: 1.4,
            transition: 'all 0.15s ease',
            '&:not(:last-of-type)': {
              mr: 0.5,
            },
            '&.Mui-selected': {
              color: COLORS.textPrimary,
              backgroundColor: `${COLORS.accentPrimary}20`,
              borderColor: COLORS.accentPrimary,
            },
            '&:hover': {
              backgroundColor: `${COLORS.accentPrimary}10`,
            },
            '&.Mui-disabled': {
              color: `${COLORS.textMuted}44`,
              borderColor: `${COLORS.borderColor}44`,
            },
          },
          '& .MuiToggleButtonGroup-grouped': {
            '&:not(:first-of-type)': {
              borderRadius: '4px',
              ml: 0,
            },
            '&:first-of-type': {
              borderRadius: '4px',
            },
          },
        }}
      >
        {CHART_TYPES.map((type) => {
          const disabled = type === 'timeshare' && !supportsTimeShare;
          const label = CHART_TYPE_EXTENDED_LABELS[type];

          if (disabled) {
            return (
              <Tooltip
                key={type}
                title="分时图仅 A 股/港股交易时段可用"
                arrow
              >
                <span>
                  <ToggleButton value={type} disabled>
                    {label}
                  </ToggleButton>
                </span>
              </Tooltip>
            );
          }

          return (
            <ToggleButton key={type} value={type}>
              {label}
            </ToggleButton>
          );
        })}
      </ToggleButtonGroup>
    </Box>
  );
};

export default ChartTypeSelector;
