/**
 * TabPanel - Reusable tab panel with lazy content loading.
 */

import React from 'react';
import Box from '@mui/material/Box';
import Tabs from '@mui/material/Tabs';
import Tab from '@mui/material/Tab';

interface TabPanelItem {
  id: string;
  label: string;
  icon?: React.ReactElement;
  content: React.ReactNode;
  disabled?: boolean;
}

interface TabPanelProps {
  tabs: TabPanelItem[];
  activeTab: string;
  onTabChange: (tabId: string) => void;
  sx?: object;
}

const TabPanel: React.FC<TabPanelProps> = ({ tabs, activeTab, onTabChange, sx = {} }) => {
  const activeIndex = tabs.findIndex((t) => t.id === activeTab);

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', ...sx }}>
      <Tabs
        value={activeIndex >= 0 ? activeIndex : 0}
        onChange={(_, newIndex) => {
          const tab = tabs[newIndex];
          if (tab && !tab.disabled) {
            onTabChange(tab.id);
          }
        }}
        variant="scrollable"
        scrollButtons="auto"
        sx={{
          borderBottom: 1,
          borderColor: 'divider',
          minHeight: 36,
          '& .MuiTab-root': { minHeight: 36 },
        }}
      >
        {tabs.map((tab) => (
          <Tab
            key={tab.id}
            label={tab.label}
            icon={tab.icon}
            iconPosition="start"
            disabled={tab.disabled}
          />
        ))}
      </Tabs>
      <Box sx={{ flex: 1, overflow: 'auto' }}>
        {tabs.map(
          (tab) =>
            tab.id === activeTab && (
              <Box key={tab.id} sx={{ height: '100%' }}>
                {tab.content}
              </Box>
            ),
        )}
      </Box>
    </Box>
  );
};

export default TabPanel;
