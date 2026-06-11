/**
 * AppLayout - Main three-column layout container.
 * Structure: Header + (LeftPanel | CenterPanel | RightPanel) + StatusBar
 */

import Box from '@mui/material/Box';
import Header from './Header';
import LeftPanel from './LeftPanel';
import CenterPanel from './CenterPanel';
import RightPanel from './RightPanel';
import StatusBar from './StatusBar';
import { LAYOUT, COLORS } from '@/config/constants';

export default function AppLayout() {
  return (
    <Box
      sx={{
        display: 'flex',
        flexDirection: 'column',
        height: '100vh',
        bgcolor: 'background.default',
        overflow: 'hidden',
      }}
    >
      <Header />
      <Box
        sx={{
          display: 'flex',
          flex: 1,
          overflow: 'hidden',
        }}
      >
        <LeftPanel />
        <CenterPanel />
        <RightPanel />
      </Box>
      <StatusBar />
    </Box>
  );
}
