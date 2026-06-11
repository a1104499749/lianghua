/**
 * Drawing tool types (P2 Phase 1: horizontal_line + trend_line).
 *
 * Defines the data model for drawing objects rendered as SVG overlays
 * on top of the K-line chart. Drawings are persisted to localStorage
 * via DrawingManager.
 *
 * T01: 基础架构 — 类型定义
 * TODO: T04 画线工具实现后接入
 */

/** Supported drawing tool types (Phase 1) */
export type DrawingToolType = 'cursor' | 'horizontal_line' | 'trend_line';

/** A single point on the drawing canvas */
export interface DrawingPoint {
  /** Canvas x coordinate (pixels) */
  x: number;
  /** Canvas y coordinate (pixels) */
  y: number;
  /** Corresponding time value from the chart */
  time: string;
  /** Corresponding price value from the chart */
  price: number;
}

/** A persisted drawing object */
export interface DrawingObject {
  /** Unique ID (UUID or crypto.randomUUID) */
  id: string;
  /** Drawing type */
  type: DrawingToolType;
  /** Stock code this drawing belongs to */
  stockCode: string;
  /** Anchor points */
  points: DrawingPoint[];
  /** Line/stroke color */
  color: string;
  /** Line width in pixels */
  lineWidth: number;
  /** Line style */
  lineStyle: 'solid' | 'dashed' | 'dotted';
  /** Whether the drawing is locked (non-editable) */
  locked: boolean;
  /** Whether the drawing is visible */
  visible: boolean;
  /** Creation timestamp (ISO 8601) */
  createdAt: string;
  /** Optional user label */
  label?: string;
}

/** Runtime state for the active drawing tool */
export interface DrawingToolState {
  /** Currently active tool */
  activeTool: DrawingToolType;
  /** All drawings for current stock */
  drawings: DrawingObject[];
  /** Whether user is actively drawing (between first and second click) */
  isDrawing: boolean;
  /** Currently selected drawing ID (for editing/deletion) */
  selectedDrawingId: string | null;
}
