/**
 * useDraggable - 轻量级拖拽 hook
 *
 * 特性：
 * - 拖拽时实时同步 transform
 * - 视口边界检测（不能拖出可视区域）
 * - 松开时回调最新位置（用于持久化）
 * - 支持 ESC 取消拖拽
 *
 * 返回值：
 * - position: 当前 {x, y} 偏移
 * - dragHandleProps: 绑定到拖拽手柄的 props（onMouseDown 等）
 * - isDragging: 是否正在拖拽
 * - reset: 重置到初始位置
 */

import { useCallback, useEffect, useRef, useState, type MouseEvent as RM } from 'react';

export interface Position {
  x: number;
  y: number;
}

interface UseDraggableOptions {
  /** 初始位置（默认右上） */
  initial?: Position;
  /** 拖拽持久化回调（松开时触发） */
  onPersist?: (pos: Position) => void;
  /** 边界安全内边距（距离视口边缘最小值，px） */
  edgePadding?: number;
}

export function useDraggable(options: UseDraggableOptions = {}) {
  const { initial = { x: 0, y: 0 }, onPersist, edgePadding = 8 } = options;

  const [position, setPosition] = useState<Position>(initial);
  const [isDragging, setIsDragging] = useState(false);
  const dragStartRef = useRef<{ mouseX: number; mouseY: number; posX: number; posY: number } | null>(null);

  // 边界约束：保持元素在视口内
  const clamp = useCallback(
    (x: number, y: number): Position => {
      if (typeof window === 'undefined') return { x, y };
      const maxX = Math.max(0, window.innerWidth - edgePadding);
      const maxY = Math.max(0, window.innerHeight - edgePadding);
      return {
        x: Math.min(Math.max(x, 0), maxX),
        y: Math.min(Math.max(y, 0), maxY),
      };
    },
    [edgePadding],
  );

  const handleMouseDown = useCallback(
    (e: RM<HTMLElement>) => {
      // 忽略非左键
      if (e.button !== 0) return;
      e.preventDefault();
      dragStartRef.current = {
        mouseX: e.clientX,
        mouseY: e.clientY,
        posX: position.x,
        posY: position.y,
      };
      setIsDragging(true);
    },
    [position.x, position.y],
  );

  // 全局移动/抬起监听
  useEffect(() => {
    if (!isDragging) return undefined;

    const onMove = (e: MouseEvent) => {
      if (!dragStartRef.current) return;
      const dx = e.clientX - dragStartRef.current.mouseX;
      const dy = e.clientY - dragStartRef.current.mouseY;
      setPosition(clamp(dragStartRef.current.posX + dx, dragStartRef.current.posY + dy));
    };

    const onUp = () => {
      setIsDragging(false);
      if (dragStartRef.current) {
        setPosition((cur) => {
          onPersist?.(cur);
          return cur;
        });
        dragStartRef.current = null;
      }
    };

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && dragStartRef.current) {
        // 取消：恢复拖拽前位置
        setPosition({ x: dragStartRef.current.posX, y: dragStartRef.current.posY });
        setIsDragging(false);
        dragStartRef.current = null;
      }
    };

    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      window.removeEventListener('keydown', onKey);
    };
  }, [isDragging, clamp, onPersist]);

  const reset = useCallback((to: Position = { x: 0, y: 0 }) => {
    setPosition(clamp(to.x, to.y));
    onPersist?.(position);
  }, [clamp, onPersist, position]);

  return {
    position,
    isDragging,
    dragHandleProps: {
      onMouseDown: handleMouseDown,
      style: { cursor: isDragging ? 'grabbing' : 'grab' } as const,
    },
    reset,
  };
}
