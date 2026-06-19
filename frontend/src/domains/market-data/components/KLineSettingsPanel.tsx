/**
 * KLineSettingsPanel — K 线面板设置弹窗
 *
 * 包含：指标参数、周期切换、图表类型、显示样式
 */
import { Button } from '@shared/components/ui/Button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@shared/components/ui/Dialog';
import { Input } from '@shared/components/ui/Input';
import { Label } from '@shared/components/ui/Label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@shared/components/ui/Tabs';
import { cn } from '@shared/utils/cn';
import type React from 'react';

import { useKLineDataStore, type IndicatorConfig, type AdjustmentType } from '../store/useKLineDataStore';
import { ALL_KLINE_PERIODS } from '../types/KLinePeriod';
import { ChartTypeSelector } from './ChartTypeSelector';

export interface KLineSettingsPanelProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const PARAM_LABELS: Record<IndicatorConfig['type'], string[]> = {
  MA: ['MA5', 'MA10', 'MA20', 'MA60'],
  MACD: ['快线', '慢线', '信号'],
  RSI: ['周期'],
  KDJ: ['K 周期', 'D 平滑', 'J 平滑'],
  BOLL: ['周期', '标准差'],
  SAR: ['起始步长', '增量步长', '最大步长'],
  VWAP: [],
  ATR: ['周期'],
};

export const KLineSettingsPanel: React.FC<KLineSettingsPanelProps> = ({ open, onOpenChange }) => {
  const store = useKLineDataStore();

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>K 线设置</DialogTitle>
          <DialogDescription>调整指标参数、周期、图表类型与显示样式</DialogDescription>
        </DialogHeader>

        <Tabs defaultValue="indicators" className="mt-2">
          <TabsList className="grid w-full grid-cols-4">
            <TabsTrigger value="indicators">指标参数</TabsTrigger>
            <TabsTrigger value="period">周期切换</TabsTrigger>
            <TabsTrigger value="chart">图表类型</TabsTrigger>
            <TabsTrigger value="display">显示样式</TabsTrigger>
          </TabsList>

          <TabsContent value="indicators" className="space-y-3">
            <div className="grid max-h-[360px] grid-cols-1 gap-3 overflow-y-auto pr-1">
              {store.indicators.map((indicator) => (
                <div
                  key={indicator.type}
                  className={cn(
                    'rounded border p-2 transition-colors',
                    indicator.enabled
                      ? 'border-border bg-deep-space/40'
                      : 'border-border/40 bg-deep-space/20',
                  )}
                >
                  <div className="mb-1.5 flex items-center justify-between">
                    <span
                      className={cn(
                        'text-xs font-semibold',
                        indicator.enabled ? 'text-text-primary' : 'text-text-secondary',
                      )}
                    >
                      {indicator.type}
                    </span>
                    <button
                      type="button"
                      onClick={() => store.toggleIndicator(indicator.type)}
                      className={cn(
                        'rounded px-1.5 py-0.5 text-[9px] transition-colors',
                        indicator.enabled
                          ? 'bg-quantum-blue/20 text-quantum-blue-light'
                          : 'bg-white/5 text-text-secondary hover:bg-white/10',
                      )}
                    >
                      {indicator.enabled ? '已启用' : '已禁用'}
                    </button>
                  </div>
                  {indicator.enabled &&
                    (indicator.params.length === 0 ? (
                      <span className="text-[10px] text-text-secondary">无参数</span>
                    ) : (
                      <div className="flex flex-wrap items-center gap-2">
                        {indicator.params.map((param, idx) => (
                          <div key={idx} className="flex items-center gap-1">
                            <Label className="text-[10px] text-text-secondary">
                              {PARAM_LABELS[indicator.type][idx] ?? `参数${idx + 1}`}
                            </Label>
                            <Input
                              type="number"
                              step="any"
                              value={param}
                              onChange={(e) => {
                                const next = [...indicator.params];
                                next[idx] = Number(e.target.value);
                                store.updateIndicatorParams(indicator.type, next);
                              }}
                              className="h-7 w-20 text-[10px]"
                            />
                          </div>
                        ))}
                      </div>
                    ))}
                </div>
              ))}
            </div>
          </TabsContent>

          <TabsContent value="period">
            <div className="grid grid-cols-4 gap-1.5">
              {ALL_KLINE_PERIODS.map((p) => (
                <button
                  key={p.value}
                  type="button"
                  onClick={() => store.setCurrentPeriod(p.value)}
                  className={cn(
                    'rounded border px-2 py-1 font-mono text-[10px] transition-all',
                    store.currentPeriod === p.value
                      ? 'border-quantum-blue bg-quantum-blue/20 text-quantum-blue-light'
                      : 'border-border bg-deep-space/40 text-text-secondary hover:bg-white/5 hover:text-text-primary',
                  )}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </TabsContent>

          <TabsContent value="chart" className="space-y-3">
            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-2 block text-[10px] text-text-secondary">主图类型</Label>
              <ChartTypeSelector value={store.chartType} onChange={store.setChartType} />
            </div>
          </TabsContent>

          <TabsContent value="display" className="space-y-3">
            <div className="grid grid-cols-1 gap-2">
              <ToggleRow
                label="十字光标 Magnet"
                enabled={store.crosshairMagnet}
                onToggle={store.setCrosshairMagnet}
              />
              <ToggleRow
                label="显示网格"
                enabled={store.showGrid}
                onToggle={store.setShowGrid}
              />
              <ToggleRow
                label="显示成交量"
                enabled={store.showVolume}
                onToggle={store.setShowVolume}
              />
            </div>

            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-2 block text-[10px] text-text-secondary">复权类型</Label>
              <div className="flex gap-1.5">
                {(['NONE', 'QFQ', 'HFQ'] as AdjustmentType[]).map((adj) => (
                  <button
                    key={adj}
                    type="button"
                    onClick={() => store.setAdjustment(adj)}
                    className={cn(
                      'rounded border px-2 py-1 font-mono text-[10px] transition-all',
                      store.adjustment === adj
                        ? 'border-quantum-blue bg-quantum-blue/20 text-quantum-blue-light'
                        : 'border-border bg-deep-space/40 text-text-secondary hover:bg-white/5 hover:text-text-primary',
                    )}
                  >
                    {adj === 'NONE' ? '不复权' : adj === 'QFQ' ? '前复权' : '后复权'}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-2 block text-[10px] text-text-secondary">返回条数</Label>
              <Input
                type="number"
                min={50}
                max={2000}
                value={store.count}
                onChange={(e) => store.setCount(Number(e.target.value))}
                className="h-7 w-24 text-[10px]"
              />
            </div>
          </TabsContent>
        </Tabs>

        <div className="mt-2 flex justify-end">
          <Button size="sm" onClick={() => onOpenChange(false)}>
            完成
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

const ToggleRow: React.FC<{
  label: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
}> = ({ label, enabled, onToggle }) => (
  <button
    type="button"
    onClick={() => onToggle(!enabled)}
    className="flex items-center justify-between rounded border border-border bg-deep-space/40 px-3 py-2 transition-colors hover:bg-white/5"
  >
    <span className="text-xs text-text-primary">{label}</span>
    <span
      className={cn(
        'h-4 w-8 rounded-full px-0.5 transition-colors',
        enabled ? 'bg-quantum-blue' : 'bg-muted',
      )}
    >
      <span
        className={cn(
          'block h-3 w-3 rounded-full bg-white transition-transform',
          enabled ? 'translate-x-4' : 'translate-x-0',
        )}
      />
    </span>
  </button>
);

export default KLineSettingsPanel;
