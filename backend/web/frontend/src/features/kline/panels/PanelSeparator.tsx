/**
 * PanelSeparator — Standalone draggable divider between chart panels.
 *
 * Extracted from SubChart.tsx for reuse in PanelContainer.
 * Supports drag-to-resize and double-click-to-reset.
 *
 * T02: 面板重构 — 成交量内嵌 + 面板容器 + 全局联动
 * TODO: T04 接入画线工具
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import Box from '@mui/material/Box';
import { COLORS } from '@/config/constants';

interface PanelSeparatorProps {
  /** ID of the panel above this separator (for callbacks) */
  panelId: string;
  /** Current height of the panel above (px) */
  currentHeight: number;
  /** Default height for double-click reset (px) */
  defaultHeight: number;
  /** Min allowed height */
  minHeight?: number;
  /** Max allowed height */
  maxHeight?: number;
  /** Height change callback */
  onHeightChange: (panelId: string, newHeight: number) => void;
}

const PanelSeparator: React.FC<PanelSeparatorProps> = ({
  panelId,
  currentHeight,
  defaultHeight,
  minHeight = 60,
  maxHeight = 500,
  onHeightChange,
}) => {
  const [isHovered, setIsHovered] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const dragStartYRef = useRef<number>(0);
  const dragStartHeightRef = useRef<number>(0);

  const handleMouseDown = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      setIsDragging(true);
      dragStartYRef.current = e.clientY;
      dragStartHeightRef.current = currentHeight;
    },
    [currentHeight],
  );

  const handleDoubleClick = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      onHeightChange(panelId, defaultHeight);
    },
    [panelId, defaultHeight, onHeightChange],
  );

  useEffect(() => {
    if (!isDragging) return;

    const handleMouseMove = (e: MouseEvent): void => {
      const deltaY = e.clientY - dragStartYRef.current;
      const newHeight = Math.min(maxHeight, Math.max(minHeight, dragStartHeightRef.current + deltaY));
      onHeightChange(panelId, newHeight);
    };

    const handleMouseUp = (): void => {
      setIsDragging(false);
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);

    // Prevent text selection during drag
    document.body.style.userSelect = 'none';
    const restore = () => { document.body.style.userSelect = ''; };
    window.addEventListener('mouseup', restore, { once: true });

    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
      window.removeEventListener('mouseup', restore);
      document.body.style.userSelect = '';
    };
  }, [isDragging, panelId, onHeightChange, minHeight, maxHeight]);

  return (
    <Box
      onMouseDown={handleMouseDown}
      onDoubleClick={handleDoubleClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      sx={{
        height: 4,
        width: '100%',
        cursor: 'row-resize',
        bgcolor: isHovered || isDragging ? COLORS.accentPrimary : COLORS.borderColor,
        transition: 'background-color 0.15s ease',
        flexShrink: 0,
        zIndex: 5,
        position: 'relative',
        '&:hover': {
          bgcolor: COLORS.accentPrimary,
        },
      }}
    />
  );
};

export default PanelSeparator;
