/**
 * DeleteStockDialog - Confirmation dialog for deleting a stock.
 *
 * Displays the stock code/name, optional deletion stats (K-line count, trade count,
 * date range), and a warning that deletion is irreversible.
 *
 * Controlled by the `open` prop; fires `onConfirm` or `onCancel` on button clicks.
 */

import Dialog from '@mui/material/Dialog';
import DialogTitle from '@mui/material/DialogTitle';
import DialogContent from '@mui/material/DialogContent';
import DialogActions from '@mui/material/DialogActions';
import Button from '@mui/material/Button';
import Typography from '@mui/material/Typography';
import Box from '@mui/material/Box';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import { COLORS } from '@/config/constants';

interface DeleteStockStats {
  /** Number of K-line data points stored for this stock */
  klineCount: number;
  /** Number of trade records associated with this stock */
  tradeCount: number;
  /** Human-readable data date range (e.g. "2024-01-15 ~ 2025-03-20") */
  dateRange: string;
}

interface DeleteStockDialogProps {
  /** Whether the dialog is currently open */
  open: boolean;
  /** Stock code (e.g. "SH.600000") */
  code: string;
  /** Stock display name (e.g. "浦发银行") */
  name: string;
  /** Optional deletion statistics to inform the user */
  stats?: DeleteStockStats;
  /** Called when the user confirms deletion */
  onConfirm: () => void;
  /** Called when the user cancels or closes the dialog */
  onCancel: () => void;
}

/** Format a number with locale-aware grouping. */
function formatCount(n: number): string {
  return n.toLocaleString('zh-CN');
}

const DeleteStockDialog: React.FC<DeleteStockDialogProps> = ({
  open,
  code,
  name,
  stats,
  onConfirm,
  onCancel,
}) => {
  return (
    <Dialog
      open={open}
      onClose={onCancel}
      maxWidth="xs"
      fullWidth
      PaperProps={{
        sx: {
          bgcolor: COLORS.bgSecondary,
          border: `1px solid ${COLORS.borderColor}`,
          borderRadius: 2,
        },
      }}
    >
      {/* Title with red warning icon */}
      <DialogTitle
        sx={{
          display: 'flex',
          alignItems: 'center',
          gap: 1.5,
          pb: 0,
        }}
      >
        <WarningAmberIcon sx={{ color: COLORS.colorUp, fontSize: 28 }} />
        <Typography sx={{ fontSize: 17, fontWeight: 600, color: COLORS.textPrimary }}>
          确认删除股票
        </Typography>
      </DialogTitle>

      <DialogContent sx={{ pt: 2.5 }}>
        {/* Stock identity */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'baseline',
            gap: 1,
            mb: stats ? 2 : 1.5,
          }}
        >
          <Typography
            sx={{
              fontSize: 15,
              fontWeight: 600,
              color: COLORS.textPrimary,
            }}
          >
            {name}
          </Typography>
          <Typography
            sx={{
              fontSize: 13,
              color: COLORS.textMuted,
              fontFamily: 'monospace',
            }}
          >
            {code}
          </Typography>
        </Box>

        {/* Stats summary (if provided) */}
        {stats && (
          <Box
            sx={{
              bgcolor: COLORS.bgPrimary,
              borderRadius: 1,
              p: 1.5,
              mb: 2,
              display: 'flex',
              flexDirection: 'column',
              gap: 0.75,
            }}
          >
            <StatRow
              label="K线数据量"
              value={`${formatCount(stats.klineCount)} 条`}
            />
            <StatRow
              label="交易记录"
              value={`${formatCount(stats.tradeCount)} 条`}
            />
            <StatRow label="数据时间范围" value={stats.dateRange} />
          </Box>
        )}

        {/* Irreversible warning */}
        <Box
          sx={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: 1,
            p: 1.5,
            bgcolor: 'rgba(248, 81, 73, 0.08)',
            borderRadius: 1,
            border: '1px solid rgba(248, 81, 73, 0.2)',
          }}
        >
          <WarningAmberIcon
            sx={{ color: COLORS.colorUp, fontSize: 18, mt: 0.125, flexShrink: 0 }}
          />
          <Typography
            sx={{
              fontSize: 12.5,
              color: COLORS.colorUp,
              lineHeight: 1.5,
            }}
          >
            此操作不可撤销，所有相关数据将被永久删除
          </Typography>
        </Box>
      </DialogContent>

      <DialogActions sx={{ px: 3, pb: 2.5, gap: 1 }}>
        <Button
          onClick={onCancel}
          variant="outlined"
          size="medium"
          sx={{
            color: COLORS.textSecondary,
            borderColor: COLORS.borderColor,
            textTransform: 'none',
            fontSize: 13,
            '&:hover': {
              borderColor: COLORS.textMuted,
              bgcolor: 'rgba(255,255,255,0.04)',
            },
          }}
        >
          取消
        </Button>
        <Button
          onClick={onConfirm}
          variant="contained"
          size="medium"
          color="error"
          sx={{
            textTransform: 'none',
            fontSize: 13,
            fontWeight: 600,
            bgcolor: COLORS.colorUp,
            '&:hover': {
              bgcolor: '#e04040',
            },
          }}
        >
          确认删除
        </Button>
      </DialogActions>
    </Dialog>
  );
};

/** Small helper for rendering a single stat row. */
function StatRow({ label, value }: { label: string; value: string }): React.ReactElement {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
      <Typography sx={{ fontSize: 12, color: COLORS.textMuted }}>
        {label}
      </Typography>
      <Typography
        sx={{
          fontSize: 12,
          color: COLORS.textPrimary,
          fontFamily: 'monospace',
          fontWeight: 500,
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

export type { DeleteStockDialogProps, DeleteStockStats };
export default DeleteStockDialog;
