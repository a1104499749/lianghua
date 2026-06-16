/**
 * AppLayout — 三栏布局（TopBar + MainContent + StatusBar）
 *
 * 依据 docs/ui/06_UI设计方案_Quant_Terminal_Pro.md §4.1 + docs/ui/07_渲染架构设计 §2
 *
 *  - TopBar:  56px  Logo + 8 领域导航 + WS 状态 + 通知
 *  - MainContent: 子路由 Outlet
 *  - StatusBar:  32px  市场状态 + 时间 + 滚动通知
 *
 * Quantum Background 全局背景，由 main.tsx 注入（不在 AppLayout 内避免重复渲染）。
 */
import { Outlet } from 'react-router-dom';
import { StatusBar } from './layout/StatusBar';
import { TopBar } from './layout/TopBar';

export function AppLayout() {
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background text-foreground">
      <TopBar />
      <main className="flex-1 overflow-auto scrollbar-thin">
        <Outlet />
      </main>
      <StatusBar />
    </div>
  );
}

export default AppLayout;
