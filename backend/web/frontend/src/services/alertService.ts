/**
 * Alert API service.
 */

import apiClient from './apiClient';
import type {
  AlertRule,
  AlertHistoryRecord,
  CreateAlertRequest,
} from '../types/alert';

export const alertService = {
  /** Get all alert rules */
  getRules: (): Promise<AlertRule[]> =>
    apiClient.get<AlertRule[]>('/api/alert/rules'),

  /** Create a new alert rule */
  createRule: (rule: CreateAlertRequest): Promise<AlertRule> =>
    apiClient.post('/api/alert/rule', rule),

  /** Delete an alert rule */
  deleteRule: (id: string): Promise<{ message: string }> =>
    apiClient.delete(`/api/alert/rule/${id}`),

  /** Toggle alert rule enabled/disabled */
  toggleRule: (id: string): Promise<AlertRule> =>
    apiClient.put(`/api/alert/rule/${id}/toggle`),

  /** Get alert history */
  getHistory: (): Promise<AlertHistoryRecord[]> =>
    apiClient.get<AlertHistoryRecord[]>('/api/alert/history'),
};
