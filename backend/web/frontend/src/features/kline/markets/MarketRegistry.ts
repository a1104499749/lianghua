/**
 * MarketRegistry — Singleton registry for market configurations.
 *
 * Resolves a stock code to its MarketConfig by prefix matching.
 * Falls back to AShareConfig as default.
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import type { MarketConfig } from './types';
import { AShareConfig } from './AShareConfig';
import { HKStockConfig } from './HKStockConfig';
import { USStockConfig } from './USStockConfig';

class MarketRegistryClass {
  private _configs = new Map<string, MarketConfig>();

  constructor() {
    // Register built-in market configs
    this.register(AShareConfig);
    this.register(HKStockConfig);
    this.register(USStockConfig);
  }

  /**
   * Register a market config. Overwrites if same id already exists.
   */
  register(config: MarketConfig): void {
    this._configs.set(config.id, config);
  }

  /**
   * Resolve a stock code to its MarketConfig by prefix matching.
   * Falls back to AShareConfig when no prefix matches.
   */
  resolve(stockCode: string): MarketConfig {
    const upper = stockCode.toUpperCase();

    for (const config of this._configs.values()) {
      for (const prefix of config.prefixes) {
        if (upper.startsWith(prefix.toUpperCase())) {
          return config;
        }
      }
    }

    // Fallback to A-share
    return this.getDefault();
  }

  /**
   * Get the default market config (A-share).
   */
  getDefault(): MarketConfig {
    return this._configs.get('ashare') ?? AShareConfig;
  }

  /**
   * Get all registered market configs.
   */
  getAll(): MarketConfig[] {
    return Array.from(this._configs.values());
  }
}

export const MarketRegistry = new MarketRegistryClass();
