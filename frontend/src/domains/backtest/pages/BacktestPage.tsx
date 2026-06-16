/**
 * BacktestPage — 领域④"回测"占位
 * 后续 Phase 5 末端到端实现
 */
import { DomainPageShell } from '@app/DomainPageShell';

export default function BacktestPage() {
  return (
    <DomainPageShell
      domainId="backtest"
      phase="Phase 5 末"
      extraNote="回测任务、参数优化、Equity 曲线、夏普/回撤指标、多维度性能分析。"
    />
  );
}
