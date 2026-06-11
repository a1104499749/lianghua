/**
 * PresetSelector - Quick risk preset selection.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import { COLORS } from '@/config/constants';
import { useApplyRiskPreset } from '../hooks/useRisk';
import type { RiskPreset } from '@/types/risk';

const PRESETS: { value: RiskPreset; label: string; description: string; color: string }[] = [
  { value: 'conservative', label: '保守', description: '低风险低收益', color: COLORS.colorDown },
  { value: 'balanced', label: '均衡', description: '平衡风险收益', color: COLORS.accentPrimary },
  { value: 'aggressive', label: '激进', description: '高风险高收益', color: COLORS.colorUp },
  { value: 'atr_based', label: 'ATR自适应', description: '基于波动率', color: COLORS.accentSecondary },
];

export default function PresetSelector() {
  const applyPreset = useApplyRiskPreset();

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
        快捷方案
      </Typography>

      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1 }}>
        {PRESETS.map((preset) => (
          <Button
            key={preset.value}
            variant="outlined"
            size="small"
            onClick={() => applyPreset.mutate(preset.value)}
            disabled={applyPreset.isPending}
            sx={{
              display: 'flex',
              flexDirection: 'column',
              py: 1,
              borderColor: `${preset.color}44`,
              '&:hover': { borderColor: preset.color },
            }}
          >
            {applyPreset.isPending ? (
              <CircularProgress size={16} />
            ) : (
              <>
                <Typography variant="body2" sx={{ fontWeight: 500, color: preset.color, fontSize: 12 }}>
                  {preset.label}
                </Typography>
                <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
                  {preset.description}
                </Typography>
              </>
            )}
          </Button>
        ))}
      </Box>
    </Box>
  );
}
