import React, { createContext, useContext, useState, ReactNode } from 'react'

export type DomainType = 
  | 'market-data' 
  | 'factor' 
  | 'strategy' 
  | 'backtest' 
  | 'portfolio'
  | 'monitor'
  | 'report'
  | 'risk'

interface AppContextType {
  activeDomain: DomainType
  setActiveDomain: (domain: DomainType) => void
}

const AppContext = createContext<AppContextType | undefined>(undefined)

export const AppProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [activeDomain, setActiveDomain] = useState<DomainType>('market-data')

  return (
    <AppContext.Provider value={{ activeDomain, setActiveDomain }}>
      {children}
    </AppContext.Provider>
  )
}

export const useAppContext = () => {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useAppContext must be used within AppProvider')
  }
  return context
}
