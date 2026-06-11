/**
 * BacktestConfig - Configuration form for backtest parameters.
 */

import Box from '@mui/material/Box';
import TextField from '@mui/material/TextField';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Typography from '@mui/material/Typography';
import { COLORS } from '@/config/constants';
import type { BacktestParams, BacktestStrategy } from '@/types/backtest';
import StrategySelector from './StrategySelector';

interface BacktestConfigProps {
  params: BacktestParams;
  onChange: (params: BacktestParams) => void;
}

export default function BacktestConfig({ params, onChange }: BacktestConfigProps) {
  const update = (key: keyof BacktestParams, value: unknown) => {
    onChange({ ...params, [key]: value });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        策略配置
      </Typography>

      <StrategySelector
        value={params.strategy}
        onChange={(strategy) => update('strategy', strategy)}
      />

      {params.strategy === 'ma_cross' && (
        <Box sx={{ display: 'flex', gap: 1 }}>
          <TextField
            label="快线周期"
            type="number"
            size="small"
            value={params.fast_period || 5}
            onChange={(e) => update('fast_period', Number(e.target.value))}
            InputProps={{ inputProps: { min: 1, max: 100 } }}
            sx={{ flex: 1 }}
          />
          <TextField
            label="慢线周期"
            type="number"
            size="small"
            value={params.slow_period || 20}
            onChange={(e) => update('slow_period', Number(e.target.value))}
            InputProps={{ inputProps: { min: 1, max: 200 } }}
            sx={{ flex: 1 }}
          />
        </Box>
      )}

      {params.strategy === 'multi_ma' && (
        <FormControl size="small" fullWidth>
          <InputLabel>均线类型</InputLabel>
          <Select
            value={params.ma_type || 'MA'}
            label="均线类型"
            onChange={(e) => update('ma_type', e.target.value)}
          >
            <MenuItem value="MA">简单移动平均 (MA)</MenuItem>
            <MenuItem value="EMA">指数移动平均 (EMA)</MenuItem>
          </Select>
        </FormControl>
      )}

      <Box sx={{ display: 'flex', gap: 1 }}>
        <TextField
          label="初始资金"
          type="number"
          size="small"
          value={params.initial_capital || 100000}
          onChange={(e) => update('initial_capital', Number(e.target.value))}
          InputProps={{ inputProps: { min: 10000, step: 10000 } }}
          sx={{ flex: 1 }}
        />
      </Box>

      <Box sx={{ display: 'flex', gap: 1 }}>
        <TextField
          label="开始日期"
          type="date"
          size="small"
          value={params.start_date || ''}
          onChange={(e) => update('start_date', e.target.value)}
          InputLabelProps={{ shrink: true }}
          sx={{ flex: 1 }}
        />
        <TextField
          label="结束日期"
          type="date"
          size="small"
          value={params.end_date || ''}
          onChange={(e) => update('end_date', e.target.value)}
          InputLabelProps={{ shrink: true }}
          sx={{ flex: 1 }}
        />
      </Box>
    </Box>
  );
}
