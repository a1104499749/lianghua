/**
 * FeatureContent — 因子领域（预留）
 *
 * 当前因子面板已迁移至 SmartContextPanel.tsx（DomainPanel 第3列渲染）
 * 此文件保留用于后期开发"个股关联资料"功能
 *
 * @TODO: 个股关联资料面板（参考截图：资讯/公告/研报/财务数据等）
 */

import type { FeatureContentProps } from '@shared/config/featureContentRegistry';

export const FeatureContent: React.FC<FeatureContentProps> = ({ symbol }) => (
  <div className="flex h-full w-full items-center justify-center text-text-tertiary text-xs">
    个股关联资料（开发中）— {symbol}
  </div>
);

export default FeatureContent;
