/**
 * PortfolioPage — 领域⑤"组合"占位
 * 后续 Phase 6 端到端实现（依赖后端 portfolio contexts）
 */
import { DomainPageShell } from '@app/DomainPageShell';

export default function PortfolioPage() {
  return (
    <DomainPageShell
      domainId="portfolio"
      phase="Phase 6"
      extraNote="模拟下单、订单管理、持仓、资金曲线、资产配置优化。"
    />
  );
}
