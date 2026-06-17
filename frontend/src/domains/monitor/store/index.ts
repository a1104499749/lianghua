/**
 * 监控（告警）领域 Zustand store 桶出口
 *
 * 依据 docs/API架构升级/前端DDD架构与各领域设计-v2.md §6
 * 业务状态落 domains/{x}/store/（不放 useGlobalStore）
 */

export { useMonitorStore } from './useMonitorStore';
