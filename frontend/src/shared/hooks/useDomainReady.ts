/**
 * useDomainReady - React hook that returns whether a backend v2 domain is ready.
 *
 * Usage:
 *   const { ready, loading } = useDomainReady('portfolio');
 *   if (!ready) return <ComingSoon domain="portfolio" />;
 *
 * Returns the static V2_DOMAIN_READINESS value (no probe request).
 * For real-time probing use probeDomainStatus() directly.
 */
import { useMemo } from 'react';
import { V2_DOMAIN_READINESS, type V2Domain } from './backendReadiness';

export function useDomainReady(domain: V2Domain): { ready: boolean; loading: false } {
  return useMemo(() => ({ ready: V2_DOMAIN_READINESS[domain], loading: false as const }), [domain]);
}
