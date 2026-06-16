/**
 * ChartTypeRegistry - Singleton registry for chart type adapters.
 * Adapters self-register in their constructors via register().
 */

import type { MarketConfig } from '../markets/types';
import type { ChartTypeVariant } from '../types';
import type { ChartTypeAdapter } from './ChartTypeAdapter';

class ChartTypeRegistryClass {
  private _adapters = new Map<ChartTypeVariant, ChartTypeAdapter>();

  register(adapter: ChartTypeAdapter): void {
    this._adapters.set(adapter.id, adapter);
  }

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

  getAll(): ChartTypeAdapter[] {
    return Array.from(this._adapters.values());
  }

  getAvailableTypes(marketConfig: MarketConfig): ChartTypeVariant[] {
    return Array.from(this._adapters.keys()).filter((variant) => {
      if (variant === 'timeshare' && !marketConfig.supportsTimeShare) {
        return false;
      }
      return true;
    });
  }
}

export const ChartTypeRegistry = new ChartTypeRegistryClass();
