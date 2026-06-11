/**
 * ConditionBuilder - Build alert conditions with indicator, operator, and value.
 */

import Box from '@mui/material/Box';
import TextField from '@mui/material/TextField';
import FormControl from '@mui/material/FormControl';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import IconButton from '@mui/material/IconButton';
import Typography from '@mui/material/Typography';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import { COLORS } from '@/config/constants';
import type { AlertCondition, AlertOperator } from '@/types/alert';

interface ConditionBuilderProps {
  conditions: AlertCondition[];
  onChange: (conditions: AlertCondition[]) => void;
}

const INDICATORS = [
  { value: 'price', label: '价格' },
  { value: 'ma5', label: 'MA5' },
  { value: 'ma10', label: 'MA10' },
  { value: 'ma20', label: 'MA20' },
  { value: 'ma60', label: 'MA60' },
  { value: 'rsi', label: 'RSI' },
  { value: 'macd', label: 'MACD' },
  { value: 'kdj_k', label: 'KDJ-K' },
  { value: 'kdj_d', label: 'KDJ-D' },
  { value: 'volume', label: '成交量' },
];

const OPERATORS: { value: AlertOperator; label: string }[] = [
  { value: '>', label: '大于 (>)' },
  { value: '<', label: '小于 (<)' },
  { value: '>=', label: '大于等于 (>=)' },
  { value: '<=', label: '小于等于 (<=)' },
  { value: '==', label: '等于 (==)' },
  { value: 'cross_above', label: '上穿' },
  { value: 'cross_below', label: '下穿' },
];

export default function ConditionBuilder({ conditions, onChange }: ConditionBuilderProps) {
  const addCondition = () => {
    onChange([
      ...conditions,
      { indicator: 'price', operator: '>', value: 0 },
    ]);
  };

  const removeCondition = (index: number) => {
    onChange(conditions.filter((_, i) => i !== index));
  };

  const updateCondition = (index: number, field: keyof AlertCondition, value: string | number) => {
    const updated = conditions.map((c, i) =>
      i === index ? { ...c, [field]: value } : c
    );
    onChange(updated);
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="caption" sx={{ color: COLORS.textSecondary }}>
          条件 ({conditions.length})
        </Typography>
        <IconButton size="small" onClick={addCondition} sx={{ color: COLORS.accentPrimary }}>
          <AddIcon fontSize="small" />
        </IconButton>
      </Box>

      {conditions.map((cond, i) => (
        <Box
          key={i}
          sx={{
            display: 'flex',
            gap: 0.5,
            alignItems: 'center',
            p: 1,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
          }}
        >
          <FormControl size="small" sx={{ minWidth: 80 }}>
            <Select
              value={cond.indicator}
              onChange={(e) => updateCondition(i, 'indicator', e.target.value)}
              sx={{ fontSize: 12 }}
            >
              {INDICATORS.map((ind) => (
                <MenuItem key={ind.value} value={ind.value} sx={{ fontSize: 12 }}>
                  {ind.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>

          <FormControl size="small" sx={{ minWidth: 100 }}>
            <Select
              value={cond.operator}
              onChange={(e) => updateCondition(i, 'operator', e.target.value)}
              sx={{ fontSize: 12 }}
            >
              {OPERATORS.map((op) => (
                <MenuItem key={op.value} value={op.value} sx={{ fontSize: 12 }}>
                  {op.label}
                </MenuItem>
              ))}
            </Select>
          </FormControl>

          <TextField
            size="small"
            type="number"
            value={cond.value}
            onChange={(e) => updateCondition(i, 'value', Number(e.target.value))}
            sx={{ width: 80, '& input': { fontSize: 12, py: 0.5 } }}
          />

          <IconButton
            size="small"
            onClick={() => removeCondition(i)}
            sx={{ color: COLORS.textMuted }}
          >
            <DeleteIcon fontSize="small" />
          </IconButton>
        </Box>
      ))}

      {conditions.length === 0 && (
        <Typography variant="caption" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 1 }}>
          点击 + 添加条件
        </Typography>
      )}
    </Box>
  );
}
