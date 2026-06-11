/**
 * useRisk - Hook for risk management operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { riskService } from '@/services/riskService';
import type { RiskConfig, RiskPreset } from '@/types/risk';
import { STALE_TIMES } from '@/config/constants';

/** Get current risk configuration */
export function useRiskConfig() {
  return useApiQuery<RiskConfig>(
    ['risk', 'config'],
    () => riskService.getConfig(),
    { staleTime: STALE_TIMES.risk }
  );
}

/** Get available risk presets */
export function useRiskPresets() {
  return useApiQuery<Record<RiskPreset, RiskConfig>>(
    ['risk', 'presets'],
    () => riskService.getPresets(),
    { staleTime: STALE_TIMES.risk }
  );
}

/** Update risk configuration mutation */
export function useUpdateRiskConfig() {
  return useApiMutation(
    (config: Partial<RiskConfig>) => riskService.updateConfig(config),
    {
      invalidateKeys: [['risk', 'config']],
    }
  );
}

/** Reset risk configuration mutation */
export function useResetRiskConfig() {
  return useApiMutation(
    () => riskService.resetConfig(),
    {
      invalidateKeys: [['risk', 'config']],
    }
  );
}

/** Apply risk preset mutation */
export function useApplyRiskPreset() {
  return useApiMutation(
    (preset: RiskPreset) => riskService.applyPreset(preset),
    {
      invalidateKeys: [['risk', 'config']],
    }
  );
}
