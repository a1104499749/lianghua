/**
 * Backend v2 contract status — runtime detection of which v2 endpoints exist.
 *
 * Why this exists:
 *   The backend is mid-migration. As of 2026-06-16:
 *     - 5 of 7 contexts migrated: market_data / factor / strategy / backtest / alert
 *     - 2 contexts pending: portfolio (still in core/trade_records.py) / risk (still in presentation/api/v1/risk.py)
 *   This file lets the frontend degrade gracefully: if a domain's API is not yet
 *   available, components show a "Coming soon" placeholder instead of 404 errors.
 *
 * When backend finishes migrating a context, set the corresponding `available: true`.
 * When the entire migration is done, delete this file and call APIs directly.
 */
import { apiClient, ApiError, API_ERROR_CODES } from './apiClient';

export interface DomainStatus {
  domain: string;
  endpoint: string;
  available: boolean;
  checkedAt: string;
  error?: string;
}

const STATUS_CACHE: Map<string, DomainStatus> = new Map();

const CACHE_TTL_MS = 5 * 60 * 1000;

/**
 * Probe a domain's primary endpoint. Returns status without throwing.
 * Cached for 5 minutes to avoid hammering the backend.
 */
export async function probeDomainStatus(domain: string, endpoint: string): Promise<DomainStatus> {
  const cached = STATUS_CACHE.get(domain);
  if (cached && Date.now() - new Date(cached.checkedAt).getTime() < CACHE_TTL_MS) {
    return cached;
  }
  try {
    await apiClient.get(endpoint, { timeout: 5_000 });
    const status: DomainStatus = {
      domain,
      endpoint,
      available: true,
      checkedAt: new Date().toISOString(),
    };
    STATUS_CACHE.set(domain, status);
    return status;
  } catch (e) {
    const isNotFound = e instanceof ApiError && e.code === API_ERROR_CODES.NOT_FOUND;
    const isValidation = e instanceof ApiError && e.code === API_ERROR_CODES.VALIDATION;
    const status: DomainStatus = {
      domain,
      endpoint,
      available: false,
      checkedAt: new Date().toISOString(),
      error: e instanceof Error ? e.message : String(e),
    };
    // 404/422 with empty data = "endpoint exists but no data" (route migrated)
    if (isNotFound || isValidation) {
      status.available = true;
    }
    STATUS_CACHE.set(domain, status);
    return status;
  }
}

/** v2 domain status: which contexts are migrated. Updated manually as backend progresses. */
export const V2_DOMAIN_READINESS = {
  market_data: true,   // presentation/api/v1/market.py + domains/market_data/ ✅
  factor: true,        // presentation/api/v1/factor_v2.py + domains/factor/ ✅
  strategy: true,      // domains/strategy/ migrated
  backtest: true,      // domains/backtest/ migrated
  alert: true,         // domains/alert/ migrated (presentation/api/v1/alerts.py)
  portfolio: false,    // ⚠️ still in core/trade_records.py — backend v2 in progress
  risk: false,         // ⚠️ still in presentation/api/v1/risk.py — not a domain yet
} as const;

export type V2Domain = keyof typeof V2_DOMAIN_READINESS;
