/**
 * TradeFilter - Trade record filter component.
 *
 * Features:
 * - Category filter chips (全部, 买入, 卖出, 分红, 红股, 新股, 转账, 费用)
 * - Date range inputs (start date, end date)
 * - Quick date buttons (1月, 3月, 6月, 1年, 3年, 全部)
 * - "全部" button dynamically calculates earliest date from trades
 */

import { useState, useEffect } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import TextField from '@mui/material/TextField';
import Button from '@mui/material/Button';
import { COLORS } from '@/config/constants';
import { getQuickDateRange, findEarliestTradeDate } from '@/utils/formatters';
import type { TradeRecord, TradeCategory } from '@/types/trade';

/** Category filter options */
const CATEGORY_OPTIONS: { value: string; label: string }[] = [
  { value: 'all', label: '全部' },
  { value: 'stock_buy', label: '买入' },
  { value: 'stock_sell', label: '卖出' },
  { value: 'dividend', label: '分红/利息' },
  { value: 'bonus_share', label: '红股' },
  { value: 'ipo', label: '新股/打新' },
  { value: 'transfer', label: '转账' },
  { value: 'fee', label: '费用' },
];

/** Quick date range options */
const QUICK_DATE_OPTIONS = ['1月', '3月', '6月', '1年', '3年', '全部'];

interface TradeFilterProps {
  /** Current filter state */
  filter: {
    category: string;
    startDate: string;
    endDate: string;
  };
  /** Callback when filter changes */
  onFilterChange: (filter: { category: string; startDate: string; endDate: string }) => void;
  /** All trades (for calculating earliest date) */
  trades?: TradeRecord[];
}

/**
 * Trade filter component with category, date range, and quick date buttons.
 *
 * @param props - Component props
 * @returns React component
 */
export function TradeFilter({ filter, onFilterChange, trades = [] }: TradeFilterProps) {
  const [activeQuickRange, setActiveQuickRange] = useState<string>('');

  // Calculate earliest date from trades
  const earliestDate = findEarliestTradeDate(trades);

  // Handle category change
  const handleCategoryChange = (value: string) => {
    onFilterChange({
      ...filter,
      category: value,
    });
    setActiveQuickRange(''); // Clear quick date selection
  };

  // Handle date input change
  const handleDateChange = (field: 'startDate' | 'endDate', value: string) => {
    onFilterChange({
      ...filter,
      [field]: value,
    });
    setActiveQuickRange(''); // Clear quick date selection
  };

  // Handle quick date button click
  const handleQuickDate = (range: string) => {
    const dateRange = getQuickDateRange(range, earliestDate);
    onFilterChange({
      ...filter,
      startDate: dateRange.start,
      endDate: dateRange.end,
    });
    setActiveQuickRange(range);
  };

  // Reset active quick range when dates change externally
  useEffect(() => {
    // Check if current dates match any quick range
    const matchingRange = QUICK_DATE_OPTIONS.find(range => {
      const dateRange = getQuickDateRange(range, earliestDate);
      return dateRange.start === filter.startDate && dateRange.end === filter.endDate;
    });
    setActiveQuickRange(matchingRange || '');
  }, [filter.startDate, filter.endDate, earliestDate]);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* Category filter */}
      <Box>
        <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary, mb: 0.5 }}>
          交易分类
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
          {CATEGORY_OPTIONS.map((opt) => (
            <Chip
              key={opt.value}
              label={opt.label}
              size="small"
              variant={filter.category === opt.value ? 'filled' : 'outlined'}
              onClick={() => handleCategoryChange(opt.value)}
              sx={{
                fontSize: 11,
                height: 26,
                bgcolor: filter.category === opt.value ? `${COLORS.accentPrimary}30` : 'transparent',
                color: filter.category === opt.value ? COLORS.accentPrimary : COLORS.textSecondary,
                borderColor: COLORS.borderColor,
                '&:hover': { bgcolor: `${COLORS.accentPrimary}15` },
              }}
            />
          ))}
        </Box>
      </Box>

      {/* Date range */}
      <Box>
        <Typography sx={{ fontSize: 11, fontWeight: 600, color: COLORS.textSecondary, mb: 0.5 }}>
          日期范围
        </Typography>
        <Box sx={{ display: 'flex', gap: 1, mb: 0.5 }}>
          <TextField
            size="small"
            type="date"
            label="开始"
            value={filter.startDate}
            onChange={(e) => handleDateChange('startDate', e.target.value)}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11 } }}
            sx={{ flex: 1, '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor } }}
          />
          <TextField
            size="small"
            type="date"
            label="结束"
            value={filter.endDate}
            onChange={(e) => handleDateChange('endDate', e.target.value)}
            InputLabelProps={{ shrink: true, sx: { fontSize: 10 } }}
            inputProps={{ sx: { fontSize: 11 } }}
            sx={{ flex: 1, '& .MuiOutlinedInput-notchedOutline': { borderColor: COLORS.borderColor } }}
          />
        </Box>

        {/* Quick date buttons */}
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
          {QUICK_DATE_OPTIONS.map((range) => (
            <Button
              key={range}
              size="small"
              variant={activeQuickRange === range ? 'contained' : 'outlined'}
              onClick={() => handleQuickDate(range)}
              sx={{
                fontSize: 10,
                py: 0.25,
                minWidth: 36,
                height: 24,
                textTransform: 'none',
              }}
            >
              {range}
            </Button>
          ))}
        </Box>
      </Box>
    </Box>
  );
}

export default TradeFilter;
