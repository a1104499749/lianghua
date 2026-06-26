import React from 'react'
import TopBar from './layout/TopBar'
import LeftSidebar from './layout/LeftSidebar'
import DomainNav from './layout/DomainNav'
import DomainPanel from './layout/DomainPanel'
import CenterPanel from './layout/CenterPanel'
import RightPanel from './layout/RightPanel'
import { AppProvider } from './AppContext'
import './App.css'

const App: React.FC = () => {
  return (
    <AppProvider>
      <div className="app-shell">
        <TopBar />
        <aside className="sidebar">
          <LeftSidebar />
        </aside>
        <nav className="domain-nav-strip">
          <DomainNav />
        </nav>
        <DomainPanel />
        <main className="kline-main">
          <CenterPanel />
        </main>
        <aside className="right-panel">
          <RightPanel />
        </aside>
      </div>
    </AppProvider>
  )
}

export default App
