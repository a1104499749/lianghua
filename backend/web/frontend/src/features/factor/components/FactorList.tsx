/**
 * FactorList - List of available factors with selection.
 */

import Box from '@mui/material/Box';
import Typography from '@mui/material/Typography';
import Chip from '@mui/material/Chip';
import CircularProgress from '@mui/material/CircularProgress';
import { COLORS } from '@/config/constants';
import { useFactors } from '../hooks/useFactor';
import type { FactorInfo } from '@/types/factor';

interface FactorListProps {
  selectedFactor?: string;
  onSelect: (factorId: string) => void;
}

export default function FactorList({ selectedFactor, onSelect }: FactorListProps) {
  const { data: factors, isLoading } = useFactors();

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 2 }}>
        <CircularProgress size={20} />
      </Box>
    );
  }

  if (!factors || factors.length === 0) {
    return (
      <Typography variant="body2" sx={{ color: COLORS.textMuted, textAlign: 'center', py: 2 }}>
        暂无可用因子
      </Typography>
    );
  }

  const technical = factors.filter((f) => f.category === 'technical');
  const fundamental = factors.filter((f) => f.category === 'fundamental');

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      {technical.length > 0 && (
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5, display: 'block' }}>
            技术因子
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
            {technical.map((f) => (
              <FactorChip
                key={f.id}
                factor={f}
                selected={selectedFactor === f.id}
                onClick={() => onSelect(f.id)}
              />
            ))}
          </Box>
        </Box>
      )}

      {fundamental.length > 0 && (
        <Box>
          <Typography variant="caption" sx={{ color: COLORS.textMuted, fontSize: 10, mb: 0.5, display: 'block' }}>
            基本面因子
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5 }}>
            {fundamental.map((f) => (
              <FactorChip
                key={f.id}
                factor={f}
                selected={selectedFactor === f.id}
                onClick={() => onSelect(f.id)}
              />
            ))}
          </Box>
        </Box>
      )}
    </Box>
  );
}

function FactorChip({
  factor,
  selected,
  onClick,
}: {
  factor: FactorInfo;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <Chip
      label={factor.name}
      size="small"
      onClick={onClick}
      sx={{
        height: 24,
        fontSize: 11,
        bgcolor: selected ? `${COLORS.accentPrimary}33` : COLORS.bgCard,
        color: selected ? COLORS.accentPrimary : COLORS.textSecondary,
        border: selected ? `1px solid ${COLORS.accentPrimary}` : '1px solid transparent',
        '&:hover': {
          bgcolor: selected ? `${COLORS.accentPrimary}44` : `${COLORS.bgCard}cc`,
        },
      }}
    />
  );
}
