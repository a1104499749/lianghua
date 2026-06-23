/**
 * PaneManager — LWC v5 原生多 Pane 管理
 *
 * 依据 docs/K线中枢.md §3.4
 *
 * 职责：
 *   - 管理 chart 的所有 pane（主图 + 副图）
 *   - addPane / removePane / removeAllSubPanes
 *   - setPaneHeight / setStretchFactor
 *   - 内部索引维护，删除后自动 _reindexPanes
 *
 * 不含业务逻辑，纯 LWC API 封装。
 * Pane 0 永远是主图，不可删除。
 */
import type { IChartApi, IPaneApi, Time } from 'lightweight-charts';

export interface PaneOptions {
  /** 固定高度（px），设置后 stretchFactor 失效 */
  height?: number;
  /** 拉伸因子（相对比例），默认 1 */
  stretchFactor?: number;
  /** 是否保留空 pane（无 series 时也不自动折叠） */
  preserveEmptyPane?: boolean;
}

export class PaneManager {
  private _chart: IChartApi | null = null;
  /** 索引 -> pane 映射，索引 0 为主图 */
  private _panes: Map<number, IPaneApi<Time>> = new Map();

  // ── 生命周期 ────────────────────────────────────────────────

  attach(chart: IChartApi): void {
    this._chart = chart;
    this._panes.clear();

    // 读取现有 panes（chart 创建后至少有 pane 0）
    const panes = chart.panes();
    for (let i = 0; i < panes.length; i++) {
      this._panes.set(i, panes[i]!);
    }
  }

  detach(): void {
    // 不销毁主图 pane 0（由 ChartCore 管理 chart 整体销毁）
    // 只清理引用
    this._panes.clear();
    this._chart = null;
  }

  /** 别名，兼容旧调用 */
  destroy(): void {
    this.detach();
  }

  // ── 增删 ────────────────────────────────────────────────────

  /**
   * 添加 pane。
   * @param index - 插入位置（0 = 主图之后第一个位置）。
   *                实际 pane 索引 = index + 1（因为 0 是主图）。
   *                传入 -1 或超出范围则追加到末尾。
   * @param options - pane 配置
   * @returns 新 pane 的 IPaneApi
   */
  addPane(index: number, options: PaneOptions = {}): IPaneApi<Time> {
    if (!this._chart) {
      throw new Error('PaneManager: chart not attached');
    }

    // LWC addPane 总是追加到末尾
    const pane = this._chart.addPane(options.preserveEmptyPane ?? true);

    // 获取当前所有 panes（包含新添加的）
    const allPanes = this._chart.panes();
    const newPaneIndex = allPanes.length - 1;

    // 应用选项
    if (options.height !== undefined) {
      pane.setHeight(options.height);
    }
    if (options.stretchFactor !== undefined) {
      pane.setStretchFactor(options.stretchFactor);
    }

    // 如果指定了插入位置且不是末尾，则移动
    const targetIndex = index < 0 || index >= allPanes.length - 1
      ? newPaneIndex
      : index + 1; // +1 因为主图占了 0 号

    if (targetIndex !== newPaneIndex) {
      pane.moveTo(targetIndex);
    }

    this._reindexPanes();
    return pane;
  }

  /**
   * 移除指定索引的 pane。
   * 主图 pane 0 不可移除，调用会被忽略。
   */
  removePane(index: number): void {
    if (!this._chart) return;
    if (index <= 0) return; // 主图不可删

    const paneCount = this._panes.size;
    if (index >= paneCount) return;

    this._chart.removePane(index);
    this._reindexPanes();
  }

  /** 移除所有子图 pane（保留主图 pane 0） */
  removeAllSubPanes(): void {
    if (!this._chart) return;

    // 从后往前删，避免索引错位
    const paneCount = this._chart.panes().length;
    for (let i = paneCount - 1; i >= 1; i--) {
      this._chart.removePane(i);
    }

    this._reindexPanes();
  }

  // ── 属性读写 ────────────────────────────────────────────────

  /** 设置 pane 高度 */
  setPaneHeight(index: number, height: number): void {
    const pane = this._panes.get(index);
    if (pane) {
      pane.setHeight(height);
    }
  }

  /** 设置 pane 拉伸因子 */
  setStretchFactor(index: number, factor: number): void {
    const pane = this._panes.get(index);
    if (pane) {
      pane.setStretchFactor(factor);
    }
  }

  /** 获取 pane API */
  getPane(index: number): IPaneApi<Time> | undefined {
    return this._panes.get(index);
  }

  /** 获取所有 pane 索引（升序排列） */
  getPaneIndices(): number[] {
    return Array.from(this._panes.keys()).sort((a, b) => a - b);
  }

  /** 获取 pane 总数（含主图） */
  getPaneCount(): number {
    return this._panes.size;
  }

  // ── 内部方法 ────────────────────────────────────────────────

  /**
   * 重新索引：从 chart.panes() 读取最新状态，重建内部 map。
   * 在 addPane / removePane 后自动调用，确保内部索引与 LWC 同步。
   */
  private _reindexPanes(): void {
    if (!this._chart) return;

    const panes = this._chart.panes();
    this._panes.clear();
    for (let i = 0; i < panes.length; i++) {
      this._panes.set(i, panes[i]!);
    }
  }
}
