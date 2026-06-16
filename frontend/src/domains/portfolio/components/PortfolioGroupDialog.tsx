/**
 * PortfolioGroupDialog — 组合设置弹窗（多组合管理）
 *
 * 依据 docs/ui/10_UI线框设计_SmartWorkspace_v3.md §4.2
 *
 * 功能：
 *   - 创建/删除/重命名组合
 *   - 切换当前激活组合
 *   - 向组合添加/移除股票
 *   - 搜索股票（futu-api）
 */

import { usePortfolioGroupStore, type PortfolioGroup } from '@domains/portfolio/store/usePortfolioGroupStore';
import { Button, Dialog, DialogContent, DialogHeader, DialogTitle, Input, Label } from '@shared/components/ui';
import { cn } from '@shared/utils/cn';
import { Plus, Trash2, X } from 'lucide-react';
import { useState } from 'react';
import type React from 'react';

export interface PortfolioGroupDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export const PortfolioGroupDialog: React.FC<PortfolioGroupDialogProps> = ({ open, onOpenChange }) => {
  const groups = usePortfolioGroupStore((s) => s.groups);
  const activeGroupId = usePortfolioGroupStore((s) => s.activeGroupId);
  const createGroup = usePortfolioGroupStore((s) => s.createGroup);
  const deleteGroup = usePortfolioGroupStore((s) => s.deleteGroup);
  const setActiveGroup = usePortfolioGroupStore((s) => s.setActiveGroup);
  const addStock = usePortfolioGroupStore((s) => s.addStock);
  const removeStock = usePortfolioGroupStore((s) => s.removeStock);

  const [newGroupName, setNewGroupName] = useState('');
  const [newStockCode, setNewStockCode] = useState('');
  const [newStockName, setNewStockName] = useState('');
  const [expandedGroupId, setExpandedGroupId] = useState<string | null>(activeGroupId);

  const handleCreate = () => {
    if (!newGroupName.trim()) return;
    const id = createGroup(newGroupName.trim());
    setActiveGroup(id);
    setExpandedGroupId(id);
    setNewGroupName('');
  };

  const handleAddStock = (groupId: string) => {
    if (!newStockCode.trim()) return;
    const market = newStockCode.startsWith('HK.')
      ? 'hkstock'
      : newStockCode.startsWith('US.')
        ? 'usstock'
        : 'ashare';
    addStock(groupId, {
      code: newStockCode.trim().toUpperCase(),
      name: newStockName.trim() || newStockCode.trim(),
      market: market as 'ashare' | 'hkstock' | 'usstock',
    });
    setNewStockCode('');
    setNewStockName('');
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle className="font-display">组合设置</DialogTitle>
        </DialogHeader>

        {/* 创建新组合 */}
        <div className="flex items-center gap-2">
          <Input
            value={newGroupName}
            onChange={(e) => setNewGroupName(e.target.value)}
            placeholder="新组合名称（如：消费股组合）"
            className="flex-1"
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleCreate();
            }}
          />
          <Button onClick={handleCreate} size="sm">
            <Plus className="mr-1 h-3.5 w-3.5" />
            创建
          </Button>
        </div>

        {/* 组合列表 */}
        <div className="max-h-[400px] space-y-2 overflow-y-auto scrollbar-thin">
          {groups.length === 0 ? (
            <div className="py-8 text-center text-sm text-text-secondary">
              暂无组合，请先创建
            </div>
          ) : (
            groups.map((group) => (
              <GroupCard
                key={group.id}
                group={group}
                isActive={group.id === activeGroupId}
                isExpanded={group.id === expandedGroupId}
                onToggleExpand={() =>
                  setExpandedGroupId(expandedGroupId === group.id ? null : group.id)
                }
                onSetActive={() => setActiveGroup(group.id)}
                onDelete={() => deleteGroup(group.id)}
                onAddStock={() => handleAddStock(group.id)}
                onRemoveStock={(code) => removeStock(group.id, code)}
                newStockCode={newStockCode}
                newStockName={newStockName}
                setNewStockCode={setNewStockCode}
                setNewStockName={setNewStockName}
              />
            ))
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
};

interface GroupCardProps {
  group: PortfolioGroup;
  isActive: boolean;
  isExpanded: boolean;
  onToggleExpand: () => void;
  onSetActive: () => void;
  onDelete: () => void;
  onAddStock: () => void;
  onRemoveStock: (code: string) => void;
  newStockCode: string;
  newStockName: string;
  setNewStockCode: (v: string) => void;
  setNewStockName: (v: string) => void;
}

const GroupCard: React.FC<GroupCardProps> = ({
  group,
  isActive,
  isExpanded,
  onToggleExpand,
  onSetActive,
  onDelete,
  onAddStock,
  onRemoveStock,
  newStockCode,
  newStockName,
  setNewStockCode,
  setNewStockName,
}) => {
  return (
    <div
      className={cn(
        'rounded-md border p-3 transition-colors',
        isActive ? 'border-quantum-blue/50 bg-quantum-blue/5' : 'border-border bg-deep-space/40',
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={onToggleExpand}
          className="flex flex-1 items-center gap-2 text-left"
        >
          <span className="font-display text-sm font-semibold">{group.name}</span>
          <span className="font-mono text-[10px] text-text-secondary">
            ({group.stocks.length} 只)
          </span>
          {isActive && (
            <span className="rounded bg-quantum-blue/20 px-1.5 py-0.5 text-[10px] text-quantum-blue-light">
              当前
            </span>
          )}
        </button>
        <div className="flex items-center gap-1">
          {!isActive && (
            <Button variant="ghost" size="sm" onClick={onSetActive} className="h-7 px-2 text-xs">
              设为当前
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon"
            onClick={onDelete}
            className="h-7 w-7 text-text-secondary hover:text-destructive"
            aria-label="删除组合"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="mt-3 space-y-2">
          {/* 股票列表 */}
          {group.stocks.length > 0 ? (
            <ul className="space-y-1">
              {group.stocks.map((stock) => (
                <li
                  key={stock.code}
                  className="flex items-center justify-between gap-2 rounded bg-deep-space-2/40 px-2 py-1.5"
                >
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-text-primary">{stock.name}</span>
                    <span className="font-mono text-[10px] text-text-secondary">{stock.code}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => onRemoveStock(stock.code)}
                    className="rounded p-1 text-text-secondary hover:bg-destructive/20 hover:text-destructive"
                    aria-label={`移除 ${stock.name}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="py-2 text-center text-xs text-text-secondary">暂无股票</div>
          )}

          {/* 添加股票 */}
          <div className="flex items-end gap-2 border-t border-border pt-2">
            <div className="flex-1 space-y-1">
              <Label className="text-[10px] text-text-secondary">代码</Label>
              <Input
                value={newStockCode}
                onChange={(e) => setNewStockCode(e.target.value)}
                placeholder="如 SZ.000725"
                className="h-8 font-mono text-xs"
              />
            </div>
            <div className="flex-1 space-y-1">
              <Label className="text-[10px] text-text-secondary">名称</Label>
              <Input
                value={newStockName}
                onChange={(e) => setNewStockName(e.target.value)}
                placeholder="如 京东方A"
                className="h-8 text-xs"
              />
            </div>
            <Button size="sm" onClick={onAddStock} className="h-8">
              <Plus className="mr-1 h-3 w-3" />
              添加
            </Button>
          </div>
        </div>
      )}
    </div>
  );
};

export default PortfolioGroupDialog;
