/**
 * MarketRegistry - Singleton registry for market configurations.
 * Resolves a stock code to its MarketConfig by prefix matching. Falls back to AShareConfig.
 */

import { AShareConfig } from './AShareConfig';
import { HKStockConfig } from './HKStockConfig';
import type { MarketConfig } from './types';
import { USStockConfig } from './USStockConfig';

class MarketRegistryClass {
  private _configs = new Map<string, MarketConfig>();

  constructor() {
    this.register(AShareConfig);
    this.register(HKStockConfig);
    this.register(USStockConfig);
  }

  register(config: MarketConfig): void {
    this._configs.set(config.id, config);
  }

  resolve(stockCode: string): MarketConfig {
    const upper = stockCode.toUpperCase();
    for (const config of this._configs.values()) {
      for (const prefix of config.prefixes) {
        if (upper.startsWith(prefix.toUpperCase())) {
          return config;
        }
      }
    }
    return this.getDefault();
  }

  getDefault(): MarketConfig {
    return this._configs.get('ashare') ?? AShareConfig;
  }

  getAll(): MarketConfig[] {
    return Array.from(this._configs.values());
  }
}

export const MarketRegistry = new MarketRegistryClass();
