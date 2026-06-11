/**
 * AlertHistory - Display alert trigger history.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import type { AlertHistoryRecord } from '@/types/alert';

interface AlertHistoryProps {
  records: AlertHistoryRecord[];
}

const STATUS_MAP: Record<string, { label: string; color: string }> = {
  triggered: { label: '已触发', color: COLORS.colorUp },
  acknowledged: { label: '已确认', color: COLORS.accentPrimary },
  expired: { label: '已过期', color: COLORS.textMuted },
};

export default function AlertHistory({ records }: AlertHistoryProps) {
  if (records.length === 0) {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', py: 3 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted }}>
          暂无预警历史
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      {records.slice(0, 20).map((record) => {
        const status = STATUS_MAP[record.status] || STATUS_MAP.triggered;
        return (
          <Box
            key={record.id}
            sx={{
              p: 1,
              borderRadius: 1,
              bgcolor: COLORS.bgCard,
              display: 'flex',
              flexDirection: 'column',
              gap: 0.25,
            }}
          >
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500 }}>
                {record.rule_name}
              </Typography>
              <Chip
                label={status.label}
                size="small"
                sx={{
                  height: 18,
                  fontSize: 10,
                  bgcolor: `${status.color}22`,
                  color: status.color,
                }}
              />
            </Box>
            <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
              <Typography variant="caption" sx={{ color: COLORS.textMuted }}>
                {record.code}
              </Typography>
              <Typography variant="caption" sx={{ color: COLORS.textMuted }}>
                {record.triggered_at}
              </Typography>
            </Box>
            {record.trigger_detail && (
              <Typography variant="caption" sx={{ color: COLORS.textSecondary, fontSize: 11 }}>
                {record.trigger_detail}
              </Typography>
            )}
          </Box>
        );
      })}
    </Box>
  );
}
