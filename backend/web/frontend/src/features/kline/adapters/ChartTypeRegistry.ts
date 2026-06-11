/**
 * ChartTypeRegistry — Singleton registry for chart type adapters.
 *
 * Adapters self-register in their constructors via register().
 * Consumers query via get() / getAll() / getAvailableTypes().
 *
 * T01: 基础架构 — Adapter 注册表 + MarketConfig + 类型扩展
 * TODO: T02 面板重构后接入渲染层
 */

import type { ChartTypeAdapter } from './ChartTypeAdapter';
import type { ChartTypeVariant } from '@/types/common';
import type { MarketConfig } from '../markets/types';

class ChartTypeRegistryClass {
  private _adapters = new Map<ChartTypeVariant, ChartTypeAdapter>();

  /**
   * Register an adapter. Call in each adapter's constructor.
   * Overwrites if an adapter with the same id already exists.
   */
  register(adapter: ChartTypeAdapter): void {
    this._adapters.set(adapter.id, adapter);
  }

  /**
   * Get an adapter by chart type variant.
   * Throws if the adapter is not registered.
   */
  get(variant: ChartTypeVariant): ChartTypeAdapter {
    const adapter = this._adapters.get(variant);
    if (!adapter) {
      throw new Error(
        `[ChartTypeRegistry] No adapter registered for chart type "${variant}". ` +
        `Registered types: [${Array.from(this._adapters.keys()).join(', ')}]`,
      );
    }
    return adapter;
  }

  /**
   * Get all registered adapters as an array.
   */
  getAll(): ChartTypeAdapter[] {
    return Array.from(this._adapters.values());
  }

  /**
   * Get available chart type variants for a given market config.
   * Filters out types not supported by the market (e.g. timeshare for US).
   */
  getAvailableTypes(marketConfig: MarketConfig): ChartTypeVariant[] {
    return Array.from(this._adapters.keys()).filter((variant) => {
      // TimeShare only available if market supports it
      if (variant === 'timeshare' && !marketConfig.supportsTimeShare) {
        return false;
      }
      return true;
    });
  }
}

/** Singleton instance */
export const ChartTypeRegistry = new ChartTypeRegistryClass();
