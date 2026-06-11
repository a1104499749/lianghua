/**
 * AlertRuleForm - Form for creating/editing alert rules.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import TextField from '@mui/material/TextField';
import Button from '@mui/material/Button';
import FormControl from '@mui/material/FormControl';
import FormControlLabel from '@mui/material/FormControlLabel';
import InputLabel from '@mui/material/InputLabel';
import MenuItem from '@mui/material/MenuItem';
import Select from '@mui/material/Select';
import Switch from '@mui/material/Switch';
import Typography from '@mui/material/Typography';
import CircularProgress from '@mui/material/CircularProgress';
import { COLORS } from '@/config/constants';
import { useStockStore } from '@/stores/useStockStore';
import { useCreateAlert } from '../hooks/useAlerts';
import ConditionBuilder from './ConditionBuilder';
import type { AlertCondition, AlertLogic, CreateAlertRequest } from '@/types/alert';

interface AlertRuleFormProps {
  onSuccess?: () => void;
}

export default function AlertRuleForm({ onSuccess }: AlertRuleFormProps) {
  const currentStock = useStockStore((s) => s.currentStock);
  const createAlert = useCreateAlert();

  const [name, setName] = useState('');
  const [conditions, setConditions] = useState<AlertCondition[]>([]);
  const [logic, setLogic] = useState<AlertLogic>('and');
  const [enabled, setEnabled] = useState(true);

  const handleSubmit = () => {
    if (!currentStock || !name || conditions.length === 0) return;

    const request: CreateAlertRequest = {
      code: currentStock,
      name,
      period: 'day',
      conditions,
      logic,
      enabled,
    };

    createAlert.mutate(request, {
      onSuccess: () => {
        setName('');
        setConditions([]);
        onSuccess?.();
      },
    });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        新建预警规则
      </Typography>

      <TextField
        label="规则名称"
        size="small"
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="例如: MA金叉预警"
      />

      <ConditionBuilder conditions={conditions} onChange={setConditions} />

      {conditions.length > 1 && (
        <FormControl size="small">
          <InputLabel>条件逻辑</InputLabel>
          <Select
            value={logic}
            label="条件逻辑"
            onChange={(e) => setLogic(e.target.value as AlertLogic)}
          >
            <MenuItem value="and">全部满足 (AND)</MenuItem>
            <MenuItem value="or">任一满足 (OR)</MenuItem>
          </Select>
        </FormControl>
      )}

      <FormControlLabel
        control={
          <Switch
            checked={enabled}
            onChange={(e) => setEnabled(e.target.checked)}
            size="small"
          />
        }
        label={<Typography variant="body2" sx={{ fontSize: 12 }}>立即启用</Typography>}
      />

      <Button
        variant="contained"
        size="small"
        onClick={handleSubmit}
        disabled={createAlert.isPending || !name || conditions.length === 0}
        startIcon={createAlert.isPending ? <CircularProgress size={16} /> : null}
      >
        {createAlert.isPending ? '创建中...' : '创建规则'}
      </Button>

      {createAlert.isError && (
        <Typography variant="body2" sx={{ color: COLORS.colorUp, fontSize: 12 }}>
          创建失败: {(createAlert.error as Error)?.message || '未知错误'}
        </Typography>
      )}
    </Box>
  );
}
