/**
 * RiskPanel - Risk management and control settings.
 */

import { useEffect, useState } from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Button from '@mui/material/Button';
import Divider from '@mui/material/Divider';
import CircularProgress from '@mui/material/CircularProgress';
import Slider from '@mui/material/Slider';
import { COLORS } from '@/config/constants';
import { useRiskConfig, useUpdateRiskConfig, useResetRiskConfig } from '../hooks/useRisk';
import StopLossConfig from './StopLossConfig';
import PositionCalculator from './PositionCalculator';
import PresetSelector from './PresetSelector';
import type { RiskConfig } from '@/types/risk';
import { DEFAULT_RISK_CONFIG } from '@/types/risk';

export default function RiskPanel() {
  const { data: config, isLoading } = useRiskConfig();
  const updateConfig = useUpdateRiskConfig();
  const resetConfig = useResetRiskConfig();

  const [localConfig, setLocalConfig] = useState<RiskConfig>(DEFAULT_RISK_CONFIG);

  useEffect(() => {
    if (config) {
      setLocalConfig(config);
    }
  }, [config]);

  const handleSave = () => {
    updateConfig.mutate(localConfig);
  };

  const handleReset = () => {
    resetConfig.mutate(undefined, {
      onSuccess: (data) => {
        setLocalConfig(data ?? DEFAULT_RISK_CONFIG);
      },
      onError: () => {
        setLocalConfig(DEFAULT_RISK_CONFIG);
      },
    });
  };

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 3 }}>
        <CircularProgress size={24} />
      </Box>
    );
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <Typography variant="h6" sx={{ fontSize: 14, fontWeight: 600 }}>
        风险管理
      </Typography>

      {/* Presets */}
      <PresetSelector />

      <Divider />

      {/* Stop Loss */}
      <StopLossConfig
        config={localConfig.stop_loss}
        onChange={(stop_loss) => setLocalConfig({ ...localConfig, stop_loss })}
      />

      <Divider />

      {/* Take Profit */}
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
          止盈配置
        </Typography>
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            止盈比例: {localConfig.take_profit.pct}%
          </Typography>
          <Slider
            value={localConfig.take_profit.pct}
            onChange={(_, v) =>
              setLocalConfig({
                ...localConfig,
                take_profit: { ...localConfig.take_profit, pct: v as number },
              })
            }
            min={5}
            max={50}
            step={1}
            size="small"
            sx={{ mt: 0.5 }}
          />
        </Box>
      </Box>

      <Divider />

      {/* Position */}
      <PositionCalculator
        config={localConfig.position}
        onChange={(position) => setLocalConfig({ ...localConfig, position })}
      />

      <Divider />

      {/* Drawdown */}
      <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Typography variant="subtitle2" sx={{ fontSize: 12, fontWeight: 500 }}>
          回撤控制
        </Typography>
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            最大回撤: {localConfig.drawdown.max_drawdown_pct}%
          </Typography>
          <Slider
            value={localConfig.drawdown.max_drawdown_pct}
            onChange={(_, v) =>
              setLocalConfig({
                ...localConfig,
                drawdown: { ...localConfig.drawdown, max_drawdown_pct: v as number },
              })
            }
            min={5}
            max={30}
            step={1}
            size="small"
            sx={{ mt: 0.5 }}
          />
        </Box>
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            连续亏损限制: {localConfig.drawdown.consecutive_loss_limit} 次
          </Typography>
          <Slider
            value={localConfig.drawdown.consecutive_loss_limit}
            onChange={(_, v) =>
              setLocalConfig({
                ...localConfig,
                drawdown: { ...localConfig.drawdown, consecutive_loss_limit: v as number },
              })
            }
            min={1}
            max={10}
            step={1}
            size="small"
            sx={{ mt: 0.5 }}
          />
        </Box>
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10 }}>
            冷却期: {localConfig.drawdown.cooldown_days} 天
          </Typography>
          <Slider
            value={localConfig.drawdown.cooldown_days}
            onChange={(_, v) =>
              setLocalConfig({
                ...localConfig,
                drawdown: { ...localConfig.drawdown, cooldown_days: v as number },
              })
            }
            min={1}
            max={14}
            step={1}
            size="small"
            sx={{ mt: 0.5 }}
          />
        </Box>
      </Box>

      <Divider />

      {/* Actions */}
      <Box sx={{ display: 'flex', gap: 1 }}>
        <Button
          variant="contained"
          size="small"
          onClick={handleSave}
          disabled={updateConfig.isPending}
          sx={{ flex: 1 }}
        >
          {updateConfig.isPending ? <CircularProgress size={16} /> : '保存配置'}
        </Button>
        <Button
          variant="outlined"
          size="small"
          onClick={handleReset}
          disabled={resetConfig.isPending}
        >
          重置
        </Button>
      </Box>

      {updateConfig.isSuccess && (
        <Typography variant="body2" sx={{ color: COLORS.colorDown, fontSize: 12, textAlign: 'center' }}>
          配置已保存
        </Typography>
      )}
    </Box>
  );
}
