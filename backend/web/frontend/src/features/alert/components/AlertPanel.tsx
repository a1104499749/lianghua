/**
 * AlertPanel - Price and indicator alert configuration.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import Switch from '@mui/material/Switch';
import IconButton from '@mui/material/IconButton';
import Chip from '@mui/material/Chip';
import Collapse from '@mui/material/Collapse';
import AddIcon from '@mui/icons-material/Add';
import DeleteIcon from '@mui/icons-material/Delete';
import { COLORS } from '@/config/constants';
import { useAlertRules, useAlertHistory, useDeleteAlert, useToggleAlert } from '../hooks/useAlerts';
import AlertRuleForm from './AlertRuleForm';
import AlertHistory from './AlertHistory';

export default function AlertPanel() {
  const [showForm, setShowForm] = useState(false);
  const { data: rules, isLoading } = useAlertRules();
  const { data: history } = useAlertHistory();
  const deleteAlert = useDeleteAlert();
  const toggleAlert = useToggleAlert();

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
          预警系统
        </Typography>
        <Button
          size="small"
          startIcon={<AddIcon />}
          onClick={() => setShowForm(!showForm)}
          sx={{ fontSize: 11 }}
        >
          {showForm ? '收起' : '新建'}
        </Button>
      </Box>

      {/* Create Form */}
      <Collapse in={showForm}>
        <AlertRuleForm onSuccess={() => setShowForm(false)} />
      </Collapse>

      {/* Rules List */}
      <Divider />
      <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
        预警规则 ({rules?.length ?? 0})
      </Typography>

      {isLoading && (
        <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center' }}>
          加载中...
        </Typography>
      )}

      {rules && rules.length === 0 && !showForm && (
        <Box sx={{ textAlign: 'center', py: 2 }}>
          <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
            暂无预警规则
          </Typography>
          <Button
            size="small"
            onClick={() => setShowForm(true)}
            sx={{ mt: 1, fontSize: 11 }}
          >
            创建第一条规则
          </Button>
        </Box>
      )}

      {rules?.map((rule) => (
        <Box
          key={rule.id}
          sx={{
            p: 1.5,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
            display: 'flex',
            flexDirection: 'column',
            gap: 0.5,
          }}
        >
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <Switch
                checked={rule.enabled}
                onChange={() => rule.id && toggleAlert.mutate(rule.id)}
                size="small"
              />
              <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
                {rule.name}
              </Typography>
            </Box>
            <IconButton
              size="small"
              onClick={() => rule.id && deleteAlert.mutate(rule.id)}
              sx={{ color: COLORS.textMuted }}
            >
              <DeleteIcon fontSize="small" />
            </IconButton>
          </Box>

          <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
            <Chip label={rule.code} size="small" sx={{ height: 20, fontSize: 10 }} />
            <Chip label={rule.period} size="small" sx={{ height: 20, fontSize: 10 }} />
            <Chip
              label={`${rule.conditions.length} 个条件`}
              size="small"
              sx={{ height: 20, fontSize: 10 }}
            />
          </Box>

          <Typography variant="caption" sx={{ color: COLORS.textMuted }}>
            {rule.conditions
              .map((c) => `${c.indicator} ${c.operator} ${c.value}`)
              .join(` ${rule.logic === 'and' ? '且' : '或'} `)}
          </Typography>
        </Box>
      ))}

      {/* History */}
      {history && history.length > 0 && (
        <>
          <Divider />
          <Typography variant="subtitle2" sx={{ color: COLORS.textSecondary, fontSize: 12 }}>
            触发历史
          </Typography>
          <AlertHistory records={history} />
        </>
      )}
    </Box>
  );
}
