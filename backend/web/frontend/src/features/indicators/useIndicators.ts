/**
 * useIndicators hook - Indicator selection and parameter management.
 */

import { useState, useCallback, useMemo } from 'react';
import { indicatorRegistry } from './indicatorRegistry';
import type {
  IndicatorSelection,
  IndicatorParams,
  IndicatorCalcResult,
  KLineCalcInput,
} from '../../types/indicator';
import {
  DEFAULT_INDICATOR_PARAMS,
  DEFAULT_INDICATOR_SELECTION,
} from '../../types/indicator';

interface UseIndicatorsReturn {
  /** Currently selected indicators */
  selection: IndicatorSelection;
  /** Update indicator selection */
  setSelection: (sel: IndicatorSelection) => void;
  /** Current parameter values */
  params: IndicatorParams;
  /** Update parameter values */
  setParams: (p: IndicatorParams) => void;
  /** All enabled indicator IDs (combined) */
  enabledIds: string[];
  /** Calculate all enabled indicators on given data */
  calculateAll: (data: KLineCalcInput[]) => Map<string, IndicatorCalcResult>;
  /** Toggle an indicator on/off */
  toggle: (id: string) => void;
}

/**
 * Hook for managing technical indicator selection and calculations.
 */
export function useIndicators(): UseIndicatorsReturn {
  const [selection, setSelection] = useState<IndicatorSelection>(DEFAULT_INDICATOR_SELECTION);
  const [params, setParams] = useState<IndicatorParams>(DEFAULT_INDICATOR_PARAMS);

  const enabledIds = useMemo(
    () => [...selection.overlay, ...selection.independent],
    [selection],
  );

  const toggle = useCallback(
    (id: string) => {
      const def = indicatorRegistry.get(id);
      if (!def) return;

      const type = def.type;
      const current = selection[type];
      const updated = current.includes(id)
        ? current.filter((i) => i !== id)
        : [...current, id];
      setSelection({ ...selection, [type]: updated });
    },
    [selection],
  );

  const calculateAll = useCallback(
    (data: KLineCalcInput[]): Map<string, IndicatorCalcResult> => {
      const results = new Map<string, IndicatorCalcResult>();
      for (const id of enabledIds) {
        const indicatorParams = params[id] || {};
        // Map named params to defaults from registry
        const def = indicatorRegistry.get(id);
        if (!def) continue;
        const mergedParams: Record<string, number> = {};
        for (const p of def.params) {
          mergedParams[p.name] = indicatorParams[p.name] ?? p.default;
        }
        const result = indicatorRegistry.calculate(id, data, mergedParams);
        if (result) {
          results.set(id, result);
        }
      }
      return results;
    },
    [enabledIds, params],
  );

  return {
    selection,
    setSelection,
    params,
    setParams,
    enabledIds,
    calculateAll,
    toggle,
  };
}
