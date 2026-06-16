/**
 * MonitorPage — 领域⑥"监控"占位（↔ 后端 alert contexts）
 * 后续 Phase 6 中端到端实现
 */
import { DomainPageShell } from '@app/DomainPageShell';

export default function MonitorPage() {
  return (
    <DomainPageShell
      domainId="monitor"
      phase="Phase 6 中"
      extraNote="实时预警列表、预警规则编辑器、通知订阅（WS 推送）。镜像后端 alert contexts。"
    />
  );
}
