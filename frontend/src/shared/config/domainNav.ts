/**
 * 8 个领域导航配置（与 docs/API架构升级/前端DDD架构与各领域设计-v1.md §1.3 一致）
 *
 *   4 核心：market-data / factor / strategy / backtest
 *   4 支撑：portfolio / monitor / report / risk
 *
 * 与后端 7 上下文 1:1 镜像（monitor ↔ alert, report ↔ backtest/report.py 为 UX 命名差异）。
 */
import type { LucideIcon } from 'lucide-react';
import { Activity, Briefcase, Cog, FileText, FlaskConical, LineChart, Shield, TestTube2 } from 'lucide-react';

export interface DomainNavItem {
  /** 路由 id（也是 URL 段） */
  id: string;
  /** 中文标签 */
  label: string;
  /** 英文标签（导航条副显示） */
  labelEn: string;
  /** 用户视角（来自 06 文档） */
  userRole: string;
  /** 价值主张 */
  valueProp: string;
  /** 图标 */
  icon: LucideIcon;
  /** 主题色（Quantum 蓝/紫/绿/红） */
  accent: 'blue' | 'purple' | 'green' | 'red';
  /** 心智模型 emoji（导航条小图标） */
  emoji: string;
}

export const DOMAIN_NAV: DomainNavItem[] = [
  {
    id: 'market-data',
    label: '市场数据',
    labelEn: 'Market Insight',
    userRole: '市场观察者',
    valueProp: '快速理解市场在发生什么',
    icon: LineChart,
    accent: 'blue',
    emoji: '📊',
  },
  {
    id: 'factor',
    label: '因子研究',
    labelEn: 'Factor Lab',
    userRole: '因子研究员',
    valueProp: '找到带来超额收益的因子',
    icon: FlaskConical,
    accent: 'purple',
    emoji: '🔬',
  },
  {
    id: 'strategy',
    label: '策略',
    labelEn: 'Strategy Forge',
    userRole: '策略架构师',
    valueProp: '把因子组合成可执行规则',
    icon: Cog,
    accent: 'blue',
    emoji: '⚙️',
  },
  {
    id: 'backtest',
    label: '回测',
    labelEn: 'Backtest Engine',
    userRole: '策略验证者',
    valueProp: '确认策略在历史上有效',
    icon: TestTube2,
    accent: 'green',
    emoji: '🧪',
  },
  {
    id: 'portfolio',
    label: '组合',
    labelEn: 'Portfolio',
    userRole: '资产管理者',
    valueProp: '优化资产配置、控制风险',
    icon: Briefcase,
    accent: 'blue',
    emoji: '💼',
  },
  {
    id: 'monitor',
    label: '监控',
    labelEn: 'Monitor',
    userRole: '风险监控者',
    valueProp: '实时监控市场异动',
    icon: Activity,
    accent: 'red',
    emoji: '🚨',
  },
  {
    id: 'report',
    label: '报告',
    labelEn: 'Report',
    userRole: '结果沟通者',
    valueProp: '向团队展示策略表现',
    icon: FileText,
    accent: 'purple',
    emoji: '📄',
  },
  {
    id: 'risk',
    label: '风控',
    labelEn: 'Risk',
    userRole: '风险守护者',
    valueProp: '识别、度量、控制风险',
    icon: Shield,
    accent: 'red',
    emoji: '🛡️',
  },
];

export const DOMAIN_IDS = DOMAIN_NAV.map((d) => d.id);

export function getDomainNav(id: string): DomainNavItem | undefined {
  return DOMAIN_NAV.find((d) => d.id === id);
}
