/**
 * RecentAlerts - Recent alert triggers display.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import { COLORS } from '@/config/constants';
import { useDashboardAlerts } from '../hooks/useDashboard';

export default function RecentAlerts() {
  const { data: alerts, isLoading } = useDashboardAlerts();

  if (isLoading) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2, fontSize: 12 }}>
        加载中...
      </Typography>
    );
  }

  if (!alerts || alerts.length === 0) {
    return (
      <Box sx={{ textAlign: 'center', py: 2 }}>
        <Typography variant="body2" sx={{ color: COLORS.textMuted, fontSize: 12 }}>
          暂无预警触发
        </Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
      {alerts.slice(0, 5).map((alert) => (
        <Box
          key={alert.id}
          sx={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            py: 0.75,
            px: 1,
            borderRadius: 1,
            bgcolor: COLORS.bgCard,
          }}
        >
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="body2" sx={{ fontSize: 12, fontWeight: 500, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {alert.rule_name}
            </Typography>
            <Box sx={{ display: 'flex', gap: 0.5, mt: 0.25 }}>
              <Chip label={alert.code} size="small" sx={{ height: 16, fontSize: 9 }} />
              <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                {alert.triggered_at}
              </Typography>
            </Box>
          </Box>
          <Chip
            label={alert.status === 'triggered' ? '触发' : alert.status === 'acknowledged' ? '确认' : '过期'}
            size="small"
            sx={{
              height: 18,
              fontSize: 10,
              bgcolor: alert.status === 'triggered' ? `${COLORS.colorUp}22` : `${COLORS.textMuted}22`,
              color: alert.status === 'triggered' ? COLORS.colorUp : COLORS.textMuted,
              ml: 1,
            }}
          />
        </Box>
      ))}
    </Box>
  );
}
