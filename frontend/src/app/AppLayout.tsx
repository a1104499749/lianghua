/**
 * AppLayout — V3 三栏三段式根布局
 *
 * 依据 docs/ui/10_渲染架构设计_SmartWorkspace_v3.md §4.1
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §2
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §2
 *
 * 布局结构（自适应尺寸）：
 *   ┌─────────────────────────────────────────────┐
 *   │ TopBar (h:auto, py:12px)                     │
 *   ├──────────┬──────────────────────┬────────────┤
 *   │ LeftBar  │    CenterPanel       │ RightPanel │
 *   │ (w:auto) │    (flex:1)          │ (w:auto)   │
 *   ├──────────┴──────────────────────┴────────────┤
 *   │ StatusBar (h:auto, py:6px)                   │
 *   └─────────────────────────────────────────────┘
 *
 * V3 架构（无向后兼容）：
 *   - 三栏内容（LeftSidebar/CenterPanel/RightPanel）由本组件直接渲染
 *   - URL 路由 → currentDomain 同步通过 useLocation 实现（单一数据源）
 *   - 不使用 Outlet（布局完全由 AppLayout 接管）
 *   - 各领域 Page 组件已移除（V3 不需要页面级组件）
 *
 * 数据流：
 *   URL `/market-data` → useLocation 解析 → useGlobalStore.currentDomain = 'market-data'
 *     → CenterPanel 的 FeatureContent 注册表切换
 *     → RightPanel 的 SmartContext 注册表切换
 *     → LeftSidebar 的导航高亮切换
 */

import { useDataLoadingSync } from '@shared/hooks/useDataLoading';
import { useWsQuerySync } from '@shared/hooks/useWsQuerySync';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import type { DomainType } from '@shared/types/common';
import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { CenterPanel } from './components/CenterPanel';
import { LeftSidebar } from './components/LeftSidebar';
import { RightPanel } from './components/RightPanel';
import { StatusBar } from './layout/StatusBar';
import { TopBar } from './layout/TopBar';

/**
 * 从 URL 路径解析当前领域
 * 路径格式：/market-data, /factor, /strategy, ...
 */
function parseDomainFromPath(pathname: string): DomainType {
  const segments = pathname.split('/').filter(Boolean);
  const first = segments[0];
  const VALID_DOMAINS: DomainType[] = [
    'market-data',
    'factor',
    'strategy',
    'backtest',
    'portfolio',
    'monitor',
    'report',
    'risk',
  ];
  if (first && VALID_DOMAINS.includes(first as DomainType)) {
    return first as DomainType;
  }
  return 'market-data';
}

export function AppLayout() {
  const location = useLocation();
  const setCurrentDomain = useGlobalStore((s) => s.setCurrentDomain);

  // WebSocket push → React Query 缓存自动刷新（V3 §6.2）
  useWsQuerySync();

  // 数据基础设施层事件 → 加载状态总线 → 骨架屏驱动
  useDataLoadingSync();

  // URL 路由 → currentDomain 同步（单一数据源：URL）
  useEffect(() => {
    const domain = parseDomainFromPath(location.pathname);
    setCurrentDomain(domain);
  }, [location.pathname, setCurrentDomain]);

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <TopBar />
      <div className="flex flex-1 items-start gap-0">
        <LeftSidebar />
        <CenterPanel />
        <RightPanel />
      </div>
      <StatusBar />
    </div>
  );
}

export default AppLayout;
