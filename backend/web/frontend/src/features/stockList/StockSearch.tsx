/**
 * StockSearch - Search input with dropdown results.
 * Supports searching by stock code or name.
 *
 * Keyboard navigation:
 *   ArrowDown / ArrowUp : cycle through results
 *   Enter               : confirm selection
 *   Escape              : close dropdown
 */

import { useState, useRef, useEffect, useCallback } from 'react';
import Box from '@mui/material/Box';
import TextField from '@mui/material/TextField';
import Typography from '@mui/material/Typography';
import CircularProgress from '@mui/material/CircularProgress';
import InputAdornment from '@mui/material/InputAdornment';
import SearchIcon from '@mui/icons-material/Search';
import { COLORS } from '@/config/constants';
import { getMarketColor, getMarketBgColor } from '@/theme/palette';
import type { StockInfo } from '@/types/stock';

interface StockSearchProps {
  searchQuery: string;
  onSearchChange: (query: string) => void;
  searchResults: StockInfo[];
  isSearching: boolean;
  onSelect: (stock: StockInfo) => void;
}

const StockSearch: React.FC<StockSearchProps> = ({
  searchQuery,
  onSearchChange,
  searchResults,
  isSearching,
  onSelect,
}) => {
  const [showDropdown, setShowDropdown] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState<number>(-1);
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const blurTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Reset selectedIndex when results change
  useEffect(() => {
    setSelectedIndex(-1);
  }, [searchResults]);

  // Clean up blur timeout on unmount
  useEffect(() => {
    const current = blurTimeoutRef.current;
    return () => {
      if (current) clearTimeout(current);
    };
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
        setIsOpen(false);
        setSelectedIndex(-1);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const closeDropdown = useCallback(() => {
    setShowDropdown(false);
    setIsOpen(false);
    setSelectedIndex(-1);
  }, []);

  const handleSelect = (stock: StockInfo) => {
    onSelect(stock);
    onSearchChange('');
    closeDropdown();
  };

  /** Handle keyboard navigation within the search dropdown. */
  const handleKeyDown = (e: React.KeyboardEvent) => {
    const results = searchResults;
    const hasResults = isOpen && results.length > 0;

    if (!hasResults) {
      // Allow Escape to close even without results
      if (e.key === 'Escape') {
        e.preventDefault();
        closeDropdown();
      }
      return;
    }

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setSelectedIndex((prev) => (prev + 1) % results.length);
        break;
      case 'ArrowUp':
        e.preventDefault();
        setSelectedIndex(
          (prev) => (prev - 1 + results.length) % results.length,
        );
        break;
      case 'Enter':
        e.preventDefault();
        if (selectedIndex >= 0 && selectedIndex < results.length) {
          handleSelect(results[selectedIndex]);
        }
        break;
      case 'Escape':
        e.preventDefault();
        closeDropdown();
        break;
      default:
        break;
    }
  };

  return (
    <Box
      ref={wrapperRef}
      sx={{
        position: 'relative',
        px: 2,
        py: 1.5,
        borderBottom: `1px solid ${COLORS.borderColor}`,
      }}
    >
      <TextField
        fullWidth
        size="small"
        placeholder="输入代码或名称搜索..."
        value={searchQuery}
        onChange={(e) => {
          onSearchChange(e.target.value);
          setShowDropdown(true);
          setIsOpen(true);
        }}
        onFocus={() => {
          setIsOpen(true);
          if (searchResults.length > 0) setShowDropdown(true);
        }}
        onBlur={() => {
          // Delay closing so click events on dropdown items can fire
          if (blurTimeoutRef.current) clearTimeout(blurTimeoutRef.current);
          blurTimeoutRef.current = setTimeout(() => {
            setShowDropdown(false);
            setIsOpen(false);
          }, 200);
        }}
        onKeyDown={handleKeyDown}
        InputProps={{
          startAdornment: (
            <InputAdornment position="start">
              <SearchIcon sx={{ color: COLORS.textMuted, fontSize: 18 }} />
            </InputAdornment>
          ),
          endAdornment: isSearching ? (
            <InputAdornment position="end">
              <CircularProgress size={16} sx={{ color: COLORS.textMuted }} />
            </InputAdornment>
          ) : null,
        }}
        sx={{
          '& .MuiOutlinedInput-root': {
            fontSize: 13,
            bgcolor: COLORS.bgPrimary,
          },
        }}
      />

      {/* Search dropdown */}
      {showDropdown && searchQuery.length >= 2 && (
        <Box
          sx={{
            position: 'absolute',
            top: '100%',
            left: 16,
            right: 16,
            bgcolor: COLORS.bgSecondary,
            border: `1px solid ${COLORS.borderColor}`,
            borderTop: 'none',
            borderRadius: '0 0 6px 6px',
            maxHeight: 320,
            overflowY: 'auto',
            zIndex: 100,
            boxShadow: '0 4px 12px rgba(0, 0, 0, 0.3)',
          }}
        >
          {searchResults.length === 0 && !isSearching ? (
            <Box sx={{ p: 2, textAlign: 'center', color: COLORS.textMuted, fontSize: 13 }}>
              未找到匹配的股票
            </Box>
          ) : (
            searchResults.map((stock, index) => {
              const isSelected = index === selectedIndex;
              return (
                <Box
                  key={stock.code}
                  onClick={() => handleSelect(stock)}
                  sx={{
                    display: 'flex',
                    alignItems: 'center',
                    px: 1.5,
                    py: 1.25,
                    cursor: 'pointer',
                    borderBottom: `1px solid ${COLORS.borderColor}`,
                    transition: 'background 0.15s',
                    bgcolor: isSelected ? 'rgba(59, 130, 246, 0.15)' : 'transparent',
                    '&:hover': { bgcolor: '#292e36' },
                    '&:last-child': { borderBottom: 'none' },
                  }}
                >
                  <Typography
                    sx={{ flex: 1, fontSize: 13, color: COLORS.textPrimary }}
                  >
                    {stock.name}
                  </Typography>
                  <Typography
                    sx={{
                      fontSize: 12,
                      color: COLORS.textMuted,
                      fontFamily: 'monospace',
                      ml: 1,
                    }}
                  >
                    {stock.code}
                  </Typography>
                  <Box
                    sx={{
                      ml: 1,
                      px: 0.75,
                      py: 0.25,
                      borderRadius: 0.5,
                      fontSize: 11,
                      fontWeight: 500,
                      color: getMarketColor(stock.market),
                      bgcolor: getMarketBgColor(stock.market),
                    }}
                  >
                    {stock.market}
                  </Box>
                </Box>
              );
            })
          )}
        </Box>
      )}
    </Box>
  );
};

export default StockSearch;
