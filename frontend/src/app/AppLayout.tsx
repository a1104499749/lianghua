/**
 * AppLayout — V5 五列网格根布局（1:1 复刻 V5 HTML .app-shell）
 *
 * 依据 ui-redesign-v5/QuantTerminal Pro V5/.../QuantTerminal Pro V5.html
 *
 * 布局结构（V5 5 列 grid）：
 *   ┌──────────────────────────────────────────────────────────┐
 *   │ TopBar (h-topbar=44px, 跨所有列)                           │
 *   ├────────┬──────────┬─────────────┬─────────────┬──────────┤
 *   │ LEFT   │ DOMAIN   │ DOMAIN      │ K-LINE +    │ RIGHT    │
 *   │ SIDEBAR│ RAIL     │ PANEL      │ FEATURE     │ PANEL    │
 *   │ 220px  │ 48px     │ 300px      │ 1fr         │ 280px    │
 *   │        │          │            │             │          │
 *   │ 股票列表│ 领域导航  │ 领域信息面板 │ K线图+功能区 │ 设置/笔记  │
 *   │ +资讯  │ 8领域    │ SmartContext│ KLine+Feat  │ +血缘    │
 *   └────────┴──────────┴─────────────┴─────────────┴──────────┘
 *
 * 数据流：
 *   URL `/market-data` → useLocation → useGlobalStore.currentDomain
 *     → DomainRail 高亮
 *     → DomainPanel 切换 SmartContext
 *     → CenterPanel 切换 FeatureContent
 */

import { useDataLoadingSync } from '@shared/hooks/useDataLoading';
import { useWsQuerySync } from '@shared/hooks/useWsQuerySync';
import { useFactorCalcWs } from '@shared/hooks/useFactorCalcWs';
import { useKlineFetchWs } from '@shared/hooks/useKlineFetchWs';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import type { DomainType } from '@shared/types/common';
import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { CenterPanel } from './components/CenterPanel';
import { DomainPanel } from './components/DomainPanel';
import { DomainRail } from './components/DomainRail';
import { LeftSidebar } from './components/LeftSidebar';
import { RightPanel } from './components/RightPanel';
import { TopBar } from './layout/TopBar';

/**
 * 从 URL 路径解析当前领域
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

  useWsQuerySync();
  useDataLoadingSync();
  // WS 进度监听：因子计算 + K线拉取
  useFactorCalcWs();
  useKlineFetchWs();

  useEffect(() => {
    const domain = parseDomainFromPath(location.pathname);
    setCurrentDomain(domain);
  }, [location.pathname, setCurrentDomain]);

  return (
    <div
      className="grid h-screen min-w-[920px] overflow-hidden bg-background text-foreground"
      style={{
        gridTemplateColumns: '220px 48px 300px 1fr 280px',
        gridTemplateRows: '44px 1fr',
      }}
    >
      {/* TopBar 跨所有列 */}
      <div style={{ gridColumn: '1 / -1', gridRow: '1' }}>
        <TopBar />
      </div>

      {/* 第 1 列：左侧栏（股票列表 + 资讯） */}
      <div style={{ gridColumn: '1', gridRow: '2' }} className="overflow-hidden">
        <LeftSidebar />
      </div>

      {/* 第 2 列：领域导航条（48px 垂直） */}
      <div style={{ gridColumn: '2', gridRow: '2' }}>
        <DomainRail />
      </div>

      {/* 第 3 列：领域面板（300px SmartContext） */}
      <div style={{ gridColumn: '3', gridRow: '2' }} className="overflow-hidden">
        <DomainPanel />
      </div>

      {/* 第 4 列：K线图 + 功能区（1fr） */}
      <div style={{ gridColumn: '4', gridRow: '2' }} className="overflow-hidden">
        <CenterPanel />
      </div>

      {/* 第 5 列：右侧栏（设置 + 笔记 + 血缘） */}
      <div style={{ gridColumn: '5', gridRow: '2' }} className="overflow-hidden">
        <RightPanel />
      </div>
    </div>
  );
}

export default AppLayout;
