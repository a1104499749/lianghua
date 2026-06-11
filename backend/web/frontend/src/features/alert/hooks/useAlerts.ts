/**
 * useAlerts - Hook for alert rule operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { alertService } from '@/services/alertService';
import type { CreateAlertRequest } from '@/types/alert';
import { STALE_TIMES } from '@/config/constants';

/** Get all alert rules */
export function useAlertRules() {
  return useApiQuery(
    ['alerts', 'rules'],
    () => alertService.getRules(),
    { staleTime: STALE_TIMES.alerts }
  );
}

/** Get alert history */
export function useAlertHistory() {
  return useApiQuery(
    ['alerts', 'history'],
    () => alertService.getHistory(),
    { staleTime: STALE_TIMES.alerts }
  );
}

/** Create alert rule mutation */
export function useCreateAlert() {
  return useApiMutation(
    (rule: CreateAlertRequest) => alertService.createRule(rule),
    {
      invalidateKeys: [['alerts', 'rules']],
    }
  );
}

/** Delete alert rule mutation */
export function useDeleteAlert() {
  return useApiMutation(
    (id: string) => alertService.deleteRule(id),
    {
      invalidateKeys: [['alerts', 'rules']],
    }
  );
}

/** Toggle alert rule mutation */
export function useToggleAlert() {
  return useApiMutation(
    (id: string) => alertService.toggleRule(id),
    {
      invalidateKeys: [['alerts', 'rules']],
    }
  );
}
