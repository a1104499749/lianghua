/**
 * PanelContainer — Manages main+sub-chart vertical layout with resizable panels.
 *
 * Renders an ordered list of panels with PanelSeparator between adjacent panels.
 * Tracks per-panel heights, enforces min constraints, and delegates rendering to children.
 *
 * Props:
 *   panels: Array of panel configs (id, type, defaultHeight, minHeight?, render)
 *
 * T02: 面板重构 — 成交量内嵌 + 面板容器 + 全局联动
 * TODO: T04 接入画线工具
 */

import React, { useState, useCallback } from 'react';
import Box from '@mui/material/Box';
import PanelSeparator from './PanelSeparator';

/** Panel configuration */
export interface PanelConfig {
  /** Unique panel identifier */
  id: string;
  /** Panel type: 'main' for primary chart, 'sub' for indicators */
  type: 'main' | 'sub';
  /** Default height in pixels */
  defaultHeight: number;
  /** Minimum height in pixels (default 60 for sub, 150 for main) */
  minHeight?: number;
  /** Render function that receives current height */
  render: (height: number) => React.ReactNode;
}

interface PanelContainerProps {
  /** Ordered list of panels to display top → bottom */
  panels: PanelConfig[];
  /** Whether to show separators between panels */
  showSeparators?: boolean;
  /** Initial height for the first (main) panel */
  initialMainHeight?: number;
}

const Container: React.FC<PanelContainerProps> = ({
  panels,
  showSeparators = true,
  initialMainHeight,
}) => {
  // Initialize panel heights
  const [heights, setHeights] = useState<Record<string, number>>(() => {
    const result: Record<string, number> = {};
    for (const panel of panels) {
      if (panel.id === 'main' && initialMainHeight) {
        result[panel.id] = initialMainHeight;
      } else {
        result[panel.id] = panel.defaultHeight;
      }
    }
    return result;
  });

  const handleHeightChange = useCallback((panelId: string, newHeight: number): void => {
    setHeights((prev) => ({ ...prev, [panelId]: newHeight }));
  }, []);

  if (panels.length === 0) return null;

  // Calculate total sub-panel height and total height
  const mainHeight = heights['main'] ?? (panels[0]?.defaultHeight ?? 300);
  const subPanels = panels.filter((p) => p.type === 'sub');

  return (
    <Box
      sx={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
        minHeight: 0,
      }}
    >
      {/* Main panel */}
      {panels.filter((p) => p.type === 'main').map((panel) => (
        <Box
          key={panel.id}
          sx={{
            flex: '0 0 auto',
            height: heights[panel.id] ?? panel.defaultHeight,
            minHeight: panel.minHeight ?? 150,
            overflow: 'hidden',
          }}
        >
          {panel.render(heights[panel.id] ?? panel.defaultHeight)}
        </Box>
      ))}

      {/* Separator between main and first sub */}
      {showSeparators && subPanels.length > 0 && panels.find((p) => p.type === 'main') && (
        <PanelSeparator
          panelId="main"
          currentHeight={heights['main'] ?? 300}
          defaultHeight={panels.find((p) => p.type === 'main')?.defaultHeight ?? 300}
          minHeight={panels.find((p) => p.type === 'main')?.minHeight ?? 150}
          onHeightChange={handleHeightChange}
        />
      )}

      {/* Sub panels */}
      <Box
        sx={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          minHeight: 0,
        }}
      >
        {subPanels.map((panel, index) => (
          <React.Fragment key={panel.id}>
            <Box
              sx={{
                flex: '0 0 auto',
                height: heights[panel.id] ?? panel.defaultHeight,
                minHeight: panel.minHeight ?? 60,
                overflow: 'hidden',
              }}
            >
              {panel.render(heights[panel.id] ?? panel.defaultHeight)}
            </Box>
            {showSeparators && index < subPanels.length - 1 && (
              <PanelSeparator
                panelId={panel.id}
                currentHeight={heights[panel.id] ?? panel.defaultHeight}
                defaultHeight={panel.defaultHeight}
                minHeight={panel.minHeight ?? 60}
                onHeightChange={handleHeightChange}
              />
            )}
          </React.Fragment>
        ))}
      </Box>
    </Box>
  );
};

export default Container;
