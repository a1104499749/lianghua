/**
 * V2 backend domain readiness — static table.
 *
 * Reflects the actual state of `I:\Project\lianghua` backend v2 DDD migration.
 * Frontend pages use `useDomainReady('portfolio')` to show a "Coming Soon"
 * placeholder when the corresponding backend domain isn't ready yet.
 *
 * Update this file as backend migration progresses. CI doesn't enforce it
 * (it's a UX signal, not a hard gate), but the frontend_probe.py CI check
 * scans for placeholder text in the codebase as a sanity check.
 */

export type V2Domain =
  | 'market_data'
  | 'factor'
  | 'strategy'
  | 'backtest'
  | 'portfolio'
  | 'alert'
  | 'risk'
  | 'report';

export const V2_DOMAIN_READINESS: Record<V2Domain, boolean> = {
  market_data: false,
  factor: false,
  strategy: false,
  backtest: false,
  portfolio: false,
  alert: false,
  risk: false,
  report: false,
};
