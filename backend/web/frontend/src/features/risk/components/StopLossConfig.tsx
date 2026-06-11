/**
 * StopLossConfig - Stop loss configuration component.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import FormControl from '@mui/material/FormControl';
import FormControlLabel from '@mui/material/FormControlLabel';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Switch from '@mui/material/Switch';
import Slider from '@mui/material/Slider';
import TextField from '@mui/material/TextField';
import { COLORS } from '@/config/constants';
import type { StopLossConfig as StopLossConfigType, StopLossType } from '@/types/risk';

interface StopLossConfigProps {
  config: StopLossConfigType;
  onChange: (config: StopLossConfigType) => void;
}

const STOP_LOSS_TYPES: { value: StopLossType; label: string }[] = [
  { value: 'fixed', label: '固定百分比' },
  { value: 'trailing', label: '跟踪止损' },
  { value: 'atr', label: 'ATR止损' },
  { value: 'time', label: '时间止损' },
];

export default function StopLossConfig({ config, onChange }: StopLossConfigProps) {
  const update = (key: keyof StopLossConfigType, value: unknown) => {
    onChange({ ...config, [key]: value });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
          止损配置
        </Typography>
        <Switch
          checked={config.enabled}
          onChange={(e) => update('enabled', e.target.checked)}
          size="small"
        />
      </Box>

      {config.enabled && (
        <>
          <FormControl size="small" fullWidth>
            <InputLabel>止损类型</InputLabel>
            <Select
              value={config.type}
              label="止损类型"
              onChange={(e) => update('type', e.target.value)}
            >
              {STOP_LOSS_TYPES.map((t) => (
                <MenuItem key={t.value} value={t.value}>
                  {t.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>

          {config.type === 'fixed' && (
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                止损比例: {config.pct}%
              </Typography>
              <Slider
                value={config.pct}
                onChange={(_, v) => update('pct', v)}
                min={1}
                max={20}
                step={0.5}
                size="small"
                sx={{ mt: 0.5 }}
              />
            </Box>
          )}

          {config.type === 'trailing' && (
            <Box>
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                跟踪比例: {config.trailing_pct ?? 3}%
              </Typography>
              <Slider
                value={config.trailing_pct ?? 3}
                onChange={(_, v) => update('trailing_pct', v)}
                min={1}
                max={15}
                step={0.5}
                size="small"
                sx={{ mt: 0.5 }}
              />
            </Box>
          )}

          {config.type === 'atr' && (
            <TextField
              label="ATR倍数"
              type="number"
              size="small"
              value={config.atr_multiplier ?? 2.0}
              onChange={(e) => update('atr_multiplier', Number(e.target.value))}
              InputProps={{ inputProps: { min: 0.5, max: 5, step: 0.5 } }}
            />
          )}

          {config.type === 'time' && (
            <TextField
              label="持仓天数"
              type="number"
              size="small"
              value={config.time_stop_days ?? 10}
              onChange={(e) => update('time_stop_days', Number(e.target.value))}
              InputProps={{ inputProps: { min: 1, max: 60 } }}
            />
          )}
        </>
      )}
    </Box>
  );
}
