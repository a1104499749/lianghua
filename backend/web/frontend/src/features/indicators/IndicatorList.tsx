/**
 * IndicatorList - Renders checkboxes for all available indicators.
 * Grouped by type (overlay / independent).
 */

import React from 'react';
import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Checkbox from '@mui/material/Checkbox';
import FormControlLabel from '@mui/material/FormControlLabel';
import { indicatorRegistry } from './indicatorRegistry';
import type { IndicatorSelection } from '../../types/indicator';

interface IndicatorListProps {
  selection: IndicatorSelection;
  onSelectionChange: (selection: IndicatorSelection) => void;
}

const IndicatorList: React.FC<IndicatorListProps> = ({ selection, onSelectionChange }) => {
  const overlayIndicators = indicatorRegistry.getByType('overlay');
  const independentIndicators = indicatorRegistry.getByType('independent');

  const handleToggle = (id: string, type: 'overlay' | 'independent') => {
    const currentList = selection[type];
    const newList = currentList.includes(id)
      ? currentList.filter((i) => i !== id)
      : [...currentList, id];
    onSelectionChange({ ...selection, [type]: newList });
  };

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {/* Overlay indicators */}
      <Box>
        <Typography variant="overline" sx={{ color: 'text.disabled', fontSize: 11, display: 'block', mb: 0.5 }}>
          叠加指标
        </Typography>
        {overlayIndicators.map((ind) => (
          <FormControlLabel
            key={ind.id}
            control={
              <Checkbox
                size="small"
                checked={selection.overlay.includes(ind.id)}
                onChange={() => handleToggle(ind.id, 'overlay')}
                sx={{
                  color: 'text.disabled',
                  '&.Mui-checked': { color: 'primary.main' },
                  p: 0.5,
                }}
              />
            }
            label={ind.name}
            sx={{
              m: 0,
              '& .MuiFormControlLabel-label': { fontSize: 13, color: 'text.secondary' },
            }}
          />
        ))}
      </Box>

      {/* Independent indicators */}
      <Box>
        <Typography variant="overline" sx={{ color: 'text.disabled', fontSize: 11, display: 'block', mb: 0.5 }}>
          独立指标
        </Typography>
        {independentIndicators.map((ind) => (
          <FormControlLabel
            key={ind.id}
            control={
              <Checkbox
                size="small"
                checked={selection.independent.includes(ind.id)}
                onChange={() => handleToggle(ind.id, 'independent')}
                sx={{
                  color: 'text.disabled',
                  '&.Mui-checked': { color: 'primary.main' },
                  p: 0.5,
                }}
              />
            }
            label={ind.name}
            sx={{
              m: 0,
              '& .MuiFormControlLabel-label': { fontSize: 13, color: 'text.secondary' },
            }}
          />
        ))}
      </Box>
    </Box>
  );
};

export default IndicatorList;
