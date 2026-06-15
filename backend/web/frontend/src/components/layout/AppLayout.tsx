/**
 * AppLayout - Main three-column layout container.
 * Structure: Header + (LeftPanel | CenterPanel | RightPanel) + GlobalTaskProgress + StatusBar
 *
 * v1.1: RightPanel → RightPanelContent (智能上下文，6 态状态机)
 */

import Box from '@mui/material/Box';
import Header from './Header';
import LeftPanel from './LeftPanel';
import CenterPanel from './CenterPanel';
import RightPanelContent from './RightPanelContent';
import StatusBar from './StatusBar';
import GlobalTaskProgress from './GlobalTaskProgress';

export default function AppLayout() {
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        minHeight: '100vh',
        bgcolor: 'background.default',
      }}
    >
      <Header />
      <Box
        sx={{
          display: 'flex',
          flex: 1,
        }}
      >
        <LeftPanel />
        <CenterPanel />
        <RightPanelContent />
      </Box>
      <GlobalTaskProgress />
      <StatusBar />
    </Box>
  );
}
