/**
 * KLineSettingsPanel — K 线面板设置弹窗
 *
 * 包含：指标参数、周期切换、图表类型、显示样式
 *
 * 性能优化（v3.1）：
 *   - 按需订阅 store（selector 模式），避免无关状态变化触发重渲染
 *   - 参数输入防抖（150ms），避免输入过程中连续触发指标重算
 *   - 子组件 memo 化，减少不必要的重渲染
 */
import { Button } from '@shared/components/ui/Button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@shared/components/ui/Dialog';
import { Input } from '@shared/components/ui/Input';
import { Label } from '@shared/components/ui/Label';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@shared/components/ui/Tabs';
import { cn } from '@shared/utils/cn';
import type React from 'react';
import { memo, useCallback, useEffect, useRef, useState } from 'react';

import {
  type AdjustmentType,
  INDICATOR_TYPES,
  type IndicatorConfig,
  useKLineDataStore,
} from '../store/useKLineDataStore';
import { ALL_KLINE_PERIODS } from '../types/KLinePeriod';
import { ChartTypeSelector } from './ChartTypeSelector';
import { useGlobalStore } from '@shared/store/useGlobalStore';

export interface KLineSettingsPanelProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const PARAM_LABELS: Record<IndicatorConfig['type'], string[]> = {
  // ── 主图叠加指标 ──
  MA: ['MA5', 'MA10', 'MA20', 'MA60'],
  EMA: ['EMA1', 'EMA2'],
  BOLL: ['周期', '标准差'],
  VWAP: [],
  ENE: ['短周期', '长周期', 'K值'],
  EXPMA: ['EXPMA1', 'EXPMA2'],
  SAR: ['起始步长', '增量步长', '最大步长'],
  // ── 独立副图指标 ──
  MACD: ['快线', '慢线', '信号'],
  RSI: ['周期'],
  KDJ: ['K 周期', 'D 平滑', 'J 平滑'],
  ATR: ['周期'],
  OBV: [],
  WR: ['周期'],
  CCI: ['周期'],
  DMI: ['周期', '平滑'],
  BIAS: ['BIAS1', 'BIAS2', 'BIAS3'],
  TRIX: ['周期', '信号'],
  DMA: ['短周期', '长周期', '信号'],
  ROC: ['周期', '信号'],
};

/**
 * 单个指标参数行（memo 化 + 细粒度订阅）
 * 仅通过 type prop 标识自己，配置数据直接从 store 订阅，
 * 避免父组件 indicators 数组引用变化导致的级联重渲染。
 * toggle 一个指标时，只有对应的那一行重渲染。
 */
const IndicatorParamRow: React.FC<{ type: IndicatorConfig['type'] }> = memo(
  function IndicatorParamRow({ type }) {
    // 细粒度订阅：只订阅该指标的完整配置
    const indicator = useKLineDataStore((s) =>
      s.indicators.find((i) => i.type === type),
    ) as IndicatorConfig;
    const toggleIndicator = useKLineDataStore((s) => s.toggleIndicator);
    const updateIndicatorParams = useKLineDataStore((s) => s.updateIndicatorParams);

    // 本地防抖状态
    const [localParams, setLocalParams] = useState<number[]>(indicator.params);
    const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

    // 外部参数变化时同步本地状态（比如从 toolbar 切换指标再回来）
    useEffect(() => {
      setLocalParams(indicator.params);
    }, [indicator.params]);

    const handleParamChange = useCallback(
      (idx: number, value: string) => {
        const next = [...localParams];
        next[idx] = Number(value);
        setLocalParams(next);

        // 防抖 150ms 后提交
        if (timerRef.current) {
          clearTimeout(timerRef.current);
        }
        timerRef.current = setTimeout(() => {
          updateIndicatorParams(type, next);
        }, 150);
      },
      [localParams, type, updateIndicatorParams],
    );

    // 清理防抖定时器
    useEffect(() => {
      return () => {
        if (timerRef.current) {
          clearTimeout(timerRef.current);
        }
      };
    }, []);

    const labels = PARAM_LABELS[type];

    return (
      <div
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
            {type}
          </span>
          <button
            type="button"
            onClick={() => toggleIndicator(type)}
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
              {indicator.params.map((_, idx) => (
                <div key={idx} className="flex items-center gap-1">
                  <Label className="text-[10px] text-text-secondary">
                    {labels[idx] ?? `参数${idx + 1}`}
                  </Label>
                  <Input
                    type="number"
                    step="any"
                    value={localParams[idx]}
                    onChange={(e) => handleParamChange(idx, e.target.value)}
                    className="h-7 w-20 text-[10px]"
                  />
                </div>
              ))}
            </div>
          ))}
      </div>
    );
  },
);

export const KLineSettingsPanel: React.FC<KLineSettingsPanelProps> = ({
  open,
  onOpenChange,
}) => {
  // 按需订阅：只订阅需要的字段，避免无关状态变化触发重渲染
  // 注意：indicators 不再在这里订阅，改为 IndicatorParamRow 内部细粒度订阅
  const currentPeriod = useKLineDataStore((s) => s.currentPeriod);
  const setCurrentPeriod = useKLineDataStore((s) => s.setCurrentPeriod);
  const chartType = useKLineDataStore((s) => s.chartType);
  const setChartType = useKLineDataStore((s) => s.setChartType);
  const crosshairMagnet = useKLineDataStore((s) => s.crosshairMagnet);
  const setCrosshairMagnet = useKLineDataStore((s) => s.setCrosshairMagnet);
  const showGrid = useKLineDataStore((s) => s.showGrid);
  const setShowGrid = useKLineDataStore((s) => s.setShowGrid);
  const showVolume = useKLineDataStore((s) => s.showVolume);
  const setShowVolume = useKLineDataStore((s) => s.setShowVolume);
  const adjustment = useKLineDataStore((s) => s.adjustment);
  const setAdjustment = useKLineDataStore((s) => s.setAdjustment);
  const count = useKLineDataStore((s) => s.count);
  const setCount = useKLineDataStore((s) => s.setCount);
  const mainPaneHeight = useKLineDataStore((s) => s.mainPaneHeight);
  const setMainPaneHeight = useKLineDataStore((s) => s.setMainPaneHeight);
  const subPaneHeight = useKLineDataStore((s) => s.subPaneHeight);
  const setSubPaneHeight = useKLineDataStore((s) => s.setSubPaneHeight);
  const klineLeftRightRatio = useGlobalStore((s) => s.klineLeftRightRatio);
  const setKlineLeftRightRatio = useGlobalStore((s) => s.setKlineLeftRightRatio);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>K 线设置</DialogTitle>
          <DialogDescription>
            调整指标参数、周期、图表类型与显示样式
          </DialogDescription>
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
              {INDICATOR_TYPES.map((type) => (
                <IndicatorParamRow key={type} type={type} />
              ))}
            </div>
          </TabsContent>

          <TabsContent value="period">
            <div className="grid grid-cols-4 gap-1.5">
              {ALL_KLINE_PERIODS.map((p) => {
                const active = currentPeriod === p.value;
                return (
                  <button
                    key={p.value}
                    type="button"
                    onClick={() => setCurrentPeriod(p.value)}
                    className={cn(
                      'rounded border px-2 py-1 font-mono text-[10px] transition-all',
                      active
                        ? 'border-quantum-blue bg-quantum-blue/20 text-quantum-blue-light'
                        : 'border-border bg-deep-space/40 text-text-secondary hover:bg-white/5 hover:text-text-primary',
                    )}
                  >
                    {p.label}
                  </button>
                );
              })}
            </div>
          </TabsContent>

          <TabsContent value="chart" className="space-y-3">
            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-2 block text-[10px] text-text-secondary">
                主图类型
              </Label>
              <ChartTypeSelector value={chartType} onChange={setChartType} />
            </div>
          </TabsContent>

          <TabsContent value="display" className="space-y-3">
            {/* 布局设置 */}
            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-3 block text-[10px] font-semibold text-text-secondary">
                布局设置
              </Label>
              <div className="space-y-3">
                <SliderRow
                  label="主图高度"
                  value={mainPaneHeight}
                  min={200}
                  max={800}
                  step={10}
                  unit="px"
                  onChange={setMainPaneHeight}
                />
                <SliderRow
                  label="副图高度"
                  value={subPaneHeight}
                  min={60}
                  max={300}
                  step={10}
                  unit="px"
                  onChange={setSubPaneHeight}
                />
                <SliderRow
                  label="左侧宽度"
                  value={Math.round(klineLeftRightRatio * 100)}
                  min={25}
                  max={60}
                  step={1}
                  unit="%"
                  onChange={(v) => setKlineLeftRightRatio(v / 100)}
                />
              </div>
            </div>

            {/* 显示开关 */}
            <div className="grid grid-cols-1 gap-2">
              <ToggleRow
                label="十字光标 Magnet"
                enabled={crosshairMagnet}
                onToggle={setCrosshairMagnet}
              />
              <ToggleRow label="显示网格" enabled={showGrid} onToggle={setShowGrid} />
              <ToggleRow
                label="显示成交量"
                enabled={showVolume}
                onToggle={setShowVolume}
              />
            </div>

            <div className="rounded border border-border bg-deep-space/40 p-3">
              <Label className="mb-2 block text-[10px] text-text-secondary">
                复权类型
              </Label>
              <div className="flex gap-1.5">
                {(['NONE', 'QFQ', 'HFQ'] as AdjustmentType[]).map((adj) => (
                  <button
                    key={adj}
                    type="button"
                    onClick={() => setAdjustment(adj)}
                    className={cn(
                      'rounded border px-2 py-1 font-mono text-[10px] transition-all',
                      adjustment === adj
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
              <Label className="mb-2 block text-[10px] text-text-secondary">
                返回条数
              </Label>
              <Input
                type="number"
                min={50}
                max={2000}
                value={count}
                onChange={(e) => setCount(Number(e.target.value))}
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
}> = memo(function ToggleRow({ label, enabled, onToggle }) {
  return (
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
});

const SliderRow: React.FC<{
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange: (value: number) => void;
}> = memo(function SliderRow({ label, value, min, max, step, unit, onChange }) {
  return (
    <div className="flex items-center gap-3">
      <span className="w-20 shrink-0 text-[10px] text-text-secondary">{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1 flex-1 cursor-pointer accent-quantum-blue"
      />
      <span className="w-12 shrink-0 text-right font-mono text-[10px] text-text-primary">
        {value}{unit}
      </span>
    </div>
  );
});

export default KLineSettingsPanel;
