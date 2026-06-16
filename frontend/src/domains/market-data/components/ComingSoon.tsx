/**
 * ComingSoon - Placeholder shown for v2 domains not yet migrated on backend.
 *
 * Usage:
 *   const { ready } = useDomainReady('portfolio');
 *   if (!ready) return <ComingSoon domain="portfolio" estimated="Phase 5 末" />;
 */
import React from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';

export interface ComingSoonProps {
  domain: string;
  estimated?: string;
  reason?: string;
}

export const ComingSoon: React.FC<ComingSoonProps> = ({ domain, estimated, reason }) => {
  return (
    <Box sx={{
      p: 4,
      m: 2,
      border: '1px dashed',
      borderColor: 'divider',
      borderRadius: 2,
      textAlign: 'center',
      bgcolor: 'background.paper',
    }}>
      <Typography variant="h6" gutterBottom>
        {domain} - Coming Soon
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
        {reason ?? '后端 v2 DDD 改造进行中,该领域 API 暂不可用'}
      </Typography>
      {estimated && (
        <Chip
          label={`计划: ${estimated}`}
          size="small"
          color="primary"
          variant="outlined"
        />
      )}
    </Box>
  );
};

export default ComingSoon;
