/**
 * IndicatorConfig - Technical indicator configuration panel.
 * Allows users to select and configure overlay/independent indicators.
 */

import { useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import TextField from '@mui/material/TextField';
import { COLORS } from '@/config/constants';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import { indicatorRegistry } from './indicatorRegistry';

/** Default indicator groups */
const OVERLAY_INDICATORS = [
  { id: 'MA', label: 'MA', desc: '移动平均线' },
  { id: 'EMA', label: 'EMA', desc: '指数移动平均' },
  { id: 'BOLL', label: 'BOLL', desc: '布林带' },
  { id: 'SAR', label: 'SAR', desc: '抛物线指标' },
  { id: 'VWAP', label: 'VWAP', desc: '成交量加权均价' },
];

const INDEPENDENT_INDICATORS = [
  { id: 'MACD', label: 'MACD', desc: '指数平滑异同平均' },
  { id: 'RSI', label: 'RSI', desc: '相对强弱指数' },
  { id: 'KDJ', label: 'KDJ', desc: '随机指标' },
  { id: 'ATR', label: 'ATR', desc: '平均真实波幅' },
  { id: 'OBV', label: 'OBV', desc: '能量潮' },
  { id: 'WR', label: 'WR', desc: '威廉指标' },
  { id: 'CCI', label: 'CCI', desc: '顺势指标' },
  { id: 'DMI', label: 'DMI', desc: '趋向指标' },
  { id: 'BIAS', label: 'BIAS', desc: '乖离率' },
  { id: 'TRIX', label: 'TRIX', desc: '三重指数平均' },
  { id: 'DMA', label: 'DMA', desc: '平行线差' },
  { id: 'ROC', label: 'ROC', desc: '变动速率' },
];

export default function IndicatorConfig() {
  const { activeOverlay, activeIndependent, params, toggleIndicator, updateParams } =
    useIndicatorStore();
  const [selectedParam, setSelectedParam] = useState<string | null>(null);

  /**
   * Parse a comma-separated number string and convert to Record<string, number>.
   * Uses sequential key naming (p1, p2, ...) for backward compatibility.
   */
  const handleParamChange = (indicatorId: string, value: string) => {
    const nums = value
      .split(',')
      .map((s) => parseInt(s.trim(), 10))
      .filter((n) => !isNaN(n));
    if (nums.length > 0) {
      const recordParams: Record<string, number> = {};
      nums.forEach((n, i) => {
        recordParams[`p${i + 1}`] = n;
      });
      updateParams(indicatorId, recordParams);
    }
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {/* Overlay indicators */}
      <Box>
        <Typography
          variant="overline"
          sx={{ color: COLORS.textMuted, fontSize: 11, display: 'block', mb: 1 }}
        >
          叠加指标
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
          {OVERLAY_INDICATORS.map((ind) => (
            <Chip
              key={ind.id}
              label={ind.label}
              size="small"
              variant={activeOverlay.includes(ind.id) ? 'filled' : 'outlined'}
              color={activeOverlay.includes(ind.id) ? 'primary' : 'default'}
              onClick={() => toggleIndicator(ind.id, 'overlay')}
              sx={{ fontSize: 12 }}
            />
          ))}
        </Box>
      </Box>

      {/* Independent indicators */}
      <Box>
        <Typography
          variant="overline"
          sx={{ color: COLORS.textMuted, fontSize: 11, display: 'block', mb: 1 }}
        >
          独立指标
        </Typography>
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.75 }}>
          {INDEPENDENT_INDICATORS.map((ind) => (
            <Chip
              key={ind.id}
              label={ind.label}
              size="small"
              variant={activeIndependent.includes(ind.id) ? 'filled' : 'outlined'}
              color={activeIndependent.includes(ind.id) ? 'primary' : 'default'}
              onClick={() => toggleIndicator(ind.id, 'independent')}
              sx={{ fontSize: 12 }}
            />
          ))}
        </Box>
      </Box>

      {/* Parameter configuration */}
      <Box>
        <Typography
          variant="overline"
          sx={{ color: COLORS.textMuted, fontSize: 11, display: 'block', mb: 1 }}
        >
          参数设置
        </Typography>
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {[...activeOverlay, ...activeIndependent].map((id) => (
            <Box
              key={id}
              sx={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 1,
                p: 1,
                bgcolor: COLORS.bgCard,
                borderRadius: 1,
                border: `1px solid ${COLORS.borderColor}`,
              }}
            >
              <Typography variant="body2" sx={{ fontSize: 12, color: COLORS.textSecondary, minWidth: 50 }}>
                {id}
              </Typography>
              <TextField
                size="small"
                value={params[id] ? Object.values(params[id]).join(', ') : ''}
                onChange={(e) => handleParamChange(id, e.target.value)}
                placeholder="5, 10, 20"
                sx={{ flex: 1 }}
                inputProps={{
                  style: { fontSize: 12, fontFamily: 'monospace', padding: '4px 8px' },
                }}
              />
            </Box>
          ))}
          {[...activeOverlay, ...activeIndependent].length === 0 && (
            <Typography
              variant="body2"
              sx={{ color: COLORS.textMuted, fontSize: 12, textAlign: 'center', py: 2 }}
            >
              请先选择指标
            </Typography>
          )}
        </Box>
      </Box>
    </Box>
  );
}
