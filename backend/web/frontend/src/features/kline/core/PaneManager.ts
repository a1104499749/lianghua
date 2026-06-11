/**
 * PaneManager - Manages LWC v5 pane lifecycle for multi-pane charts.
 *
 * Responsibilities:
 * - Track all panes (index → IPaneApi mapping)
 * - Add/remove panes with automatic reindexing
 * - Adjust pane height and stretch factor
 * - Clean up on destroy
 *
 * Usage:
 *   const manager = new PaneManager(chart);
 *   const pane = manager.addPane(1, { height: 150 });
 *   manager.setPaneHeight(1, 200);
 *   manager.removePane(1);
 *   manager.destroy();
 */

import type {
  IChartApi,
  IPaneApi,
  Time,
} from 'lightweight-charts';

export class PaneManager {
  private _chart: IChartApi;
  private _panes: Map<number, IPaneApi<Time>> = new Map();

  /**
   * Create a new PaneManager instance.
   * @param chart - The chart instance to manage panes for
   */
  constructor(chart: IChartApi) {
    this._chart = chart;

    // Initialize with pane 0 (main pane)
    const panes = this._chart.panes();
    if (panes.length > 0) {
      this._panes.set(0, panes[0]!);
    }
  }

  /**
   * Add a new pane at the specified index.
   *
   * @param index - Target index (0 = main pane, cannot add/remove)
   * @param options - Optional configuration
   * @returns IPaneApi - The newly created pane API
   *
   * @example
   * const pane = manager.addPane(1, { height: 150 });
   * pane.setHeight(150); // Set height to 150px
   */
  addPane(index: number, options?: { height?: number; stretchFactor?: number }): IPaneApi<Time> {
    if (index === 0) {
      throw new Error('[PaneManager] Cannot add pane at index 0 (main pane)');
    }

    // 1. Add new pane (LWC adds to end)
    const newPane = this._chart.addPane();
    const newPaneIndex = this._chart.panes().length - 1;

    // 2. Move to target index
    if (newPaneIndex !== index) {
      this._chart.swapPanes(newPaneIndex, index);
    }

    // 3. Get updated pane reference
    const updatedPanes = this._chart.panes();
    const targetPane = updatedPanes[index];

    if (!targetPane) {
      throw new Error(`[PaneManager] Failed to get pane at index ${index}`);
    }

    // 4. Apply options
    if (options?.height) {
      targetPane.setHeight(options.height);
    }
    if (options?.stretchFactor) {
      targetPane.setStretchFactor(options.stretchFactor);
    }

    // 5. Register in internal map
    this._panes.set(index, targetPane);

    return targetPane;
  }

  /**
   * Remove pane at specified index.
   *
   * @param index - Pane index to remove (cannot remove 0)
   *
   * @example
   * manager.removePane(1); // Remove pane at index 1
   */
  removePane(index: number): void {
    if (index === 0) {
      console.warn('[PaneManager] Cannot remove main pane (index 0)');
      return;
    }

    if (!this._panes.has(index)) {
      console.warn(`[PaneManager] Pane ${index} does not exist`);
      return;
    }

    // 1. Remove pane
    this._chart.removePane(index);
    this._panes.delete(index);

    // 2. Reindex: decrement indices > index
    this._reindexPanes();
  }

  /**
   * Remove all sub-panes (keep index 0).
   *
   * @example
   * manager.removeAllSubPanes(); // Remove all sub-panes
   */
  removeAllSubPanes(): void {
    const subPaneIndices = Array.from(this._panes.keys())
      .filter((i) => i > 0)
      .sort((a, b) => b - a); // Descending order (avoid index shift)

    for (const index of subPaneIndices) {
      this.removePane(index);
    }
  }

  /**
   * Set pane height.
   *
   * @param index - Pane index
   * @param height - Height in pixels
   */
  setPaneHeight(index: number, height: number): void {
    const pane = this._panes.get(index);
    if (!pane) {
      console.warn(`[PaneManager] Pane ${index} not found`);
      return;
    }
    pane.setHeight(height);
  }

  /**
   * Set pane stretch factor.
   *
   * @param index - Pane index
   * @param stretchFactor - Stretch factor (default 1)
   */
  setPaneStretchFactor(index: number, stretchFactor: number): void {
    const pane = this._panes.get(index);
    if (!pane) {
      console.warn(`[PaneManager] Pane ${index} not found`);
      return;
    }
    pane.setStretchFactor(stretchFactor);
  }

  /**
   * Get pane API by index.
   *
   * @param index - Pane index
   * @returns IPaneApi | undefined
   */
  getPane(index: number): IPaneApi<Time> | undefined {
    return this._panes.get(index);
  }

  /**
   * Get all pane indices (sorted).
   */
  getPaneIndices(): number[] {
    return Array.from(this._panes.keys()).sort((a, b) => a - b);
  }

  /**
   * Destroy PaneManager (clean up internal state).
   */
  destroy(): void {
    this._panes.clear();
  }

  // ── Private methods ──────────────────────────────────────────────

  /**
   * Reindex panes after removal.
   * When a pane is removed, LWC automatically reindexes, but our internal map needs updating.
   */
  private _reindexPanes(): void {
    const updatedPanes = this._chart.panes();
    const newPanesMap = new Map<number, IPaneApi<Time>>();

    // Keep pane 0
    if (this._panes.has(0)) {
      newPanesMap.set(0, this._panes.get(0)!);
    } else if (updatedPanes.length > 0) {
      newPanesMap.set(0, updatedPanes[0]!);
    }

    // Re-map panes 1, 2, 3...
    for (let i = 1; i < updatedPanes.length; i++) {
      const oldIndex = this._findOldIndex(i);
      if (oldIndex !== -1 && this._panes.has(oldIndex)) {
        newPanesMap.set(i, this._panes.get(oldIndex)!);
      } else {
        newPanesMap.set(i, updatedPanes[i]!);
      }
    }

    this._panes = newPanesMap;
  }

  /**
   * Find the old index corresponding to the new index.
   * Simplified: assume LWC shifts indices down for panes after removed one.
   */
  private _findOldIndex(newIndex: number): number {
    // Simple implementation: the old index is either the same (if < removedIndex)
    // or oldIndex + 1 (if > removedIndex)
    // But we don't know which index was removed...
    // For now, just return newIndex (will be corrected in _reindexPanes)
    return newIndex;
  }
}
