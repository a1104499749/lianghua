/**
 * IndicatorPresetManager — Preset scheme persistence via localStorage.
 *
 * Manages both built-in presets (immutable) and user custom presets.
 * Built-in presets cannot be deleted, only custom ones.
 *
 * T03: 指标交互增强 — Popover + 预设方案
 * TODO: T05 集成测试
 */

import {
  INDICATOR_PARAM_PRESETS,
  type IndicatorPreset,
} from './INDICATOR_PARAM_PRESETS';

const STORAGE_KEY = 'indicator_presets';

/**
 * Load custom presets from localStorage.
 * Returns empty array on parse error or missing data.
 */
function loadCustomPresets(): IndicatorPreset[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed as IndicatorPreset[];
  } catch {
    console.warn('[IndicatorPresetManager] localStorage data corrupted, resetting');
    localStorage.removeItem(STORAGE_KEY);
    return [];
  }
}

/** Persist custom presets to localStorage */
function saveCustomPresets(presets: IndicatorPreset[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(presets));
  } catch {
    console.warn('[IndicatorPresetManager] Failed to save presets to localStorage');
  }
}

let customPresets = loadCustomPresets();

export const IndicatorPresetManager = {
  /**
   * Get all presets (built-in + custom).
   */
  getPresets(): IndicatorPreset[] {
    return [...INDICATOR_PARAM_PRESETS, ...customPresets];
  },

  /**
   * Save a new custom preset.
   */
  savePreset(name: string, indicators: Record<string, Record<string, number>>): IndicatorPreset {
    const id = `custom_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const preset: IndicatorPreset = {
      id,
      name,
      builtin: false,
      indicators,
    };
    customPresets = [...customPresets, preset];
    saveCustomPresets(customPresets);
    return preset;
  },

  /**
   * Delete a custom preset. Built-in presets cannot be deleted.
   */
  deletePreset(id: string): boolean {
    const target = customPresets.find((p) => p.id === id);
    if (!target || target.builtin) return false;
    customPresets = customPresets.filter((p) => p.id !== id);
    saveCustomPresets(customPresets);
    return true;
  },

  /**
   * Apply a preset by ID, returning its indicators config.
   * Returns null if preset not found.
   */
  applyPreset(presetId: string): Record<string, Record<string, number>> | null {
    const all = this.getPresets();
    const preset = all.find((p) => p.id === presetId);
    if (!preset) return null;
    // Deep clone to prevent mutation
    return JSON.parse(JSON.stringify(preset.indicators));
  },
};

export default IndicatorPresetManager;
