/**
 * SkeletonWrapper — 骨架屏容器
 *
 * loading 状态下显示骨架，ready 状态下显示真实内容。
 * 两者之间有淡入过渡，避免生硬切换。
 *
 * 用法：
 *   <SkeletonWrapper isLoading={isLoading} skeleton={<CardSkeleton />}>
 *     <RealContent />
 *   </SkeletonWrapper>
 */

import { FadeIn } from './fade-in';
import type React from 'react';

export interface SkeletonWrapperProps {
  /** 是否处于加载状态 */
  isLoading: boolean;
  /** 骨架屏内容 */
  skeleton: React.ReactNode;
  /** 真实内容 */
  children: React.ReactNode;
}

export const SkeletonWrapper: React.FC<SkeletonWrapperProps> = ({
  isLoading,
  skeleton,
  children,
}) => {
  if (isLoading) {
    return <FadeIn>{skeleton}</FadeIn>;
  }
  return <FadeIn>{children}</FadeIn>;
};

export default SkeletonWrapper;
