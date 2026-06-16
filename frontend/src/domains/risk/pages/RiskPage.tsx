/**
 * RiskPage — 领域⑧"风控"占位（v2 独立）
 * 后续 Phase 6 末端到端实现
 */
import { DomainPageShell } from '@app/DomainPageShell';

export default function RiskPage() {
  return (
    <DomainPageShell
      domainId="risk"
      phase="Phase 6 末"
      extraNote="止损/止盈、集中度、回撤、夏普等风险指标。v2 后端 risk 独立后前端镜像对齐。"
    />
  );
}
