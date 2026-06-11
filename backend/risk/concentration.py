"""
集中度控制模块
实现单股仓位限制、行业集中度控制、相关性控制等
"""

import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Tuple, Set
from dataclasses import dataclass


@dataclass
class Position:
    """持仓信息"""
    code: str
    name: str
    value: float
    sector: str = ""
    weight: float = 0.0


class ConcentrationController:
    """集中度控制器"""

    def __init__(self, max_single_position: float = 0.3,
                 max_sector_exposure: float = 0.5,
                 max_correlation: float = 0.8,
                 max_positions: int = 10):
        """
        Args:
            max_single_position: 单股最大仓位比例
            max_sector_exposure: 单行业最大敞口
            max_correlation: 最大相关性阈值
            max_positions: 最大持仓数量
        """
        self.max_single_position = max_single_position
        self.max_sector_exposure = max_sector_exposure
        self.max_correlation = max_correlation
        self.max_positions = max_positions

        # 行业映射（简化版）
        self.sector_map: Dict[str, str] = {}

    def set_sector_map(self, sector_map: Dict[str, str]):
        """
        设置股票行业映射

        Args:
            sector_map: {股票代码: 行业} 映射
        """
        self.sector_map = sector_map

    def check_position(self, code: str, position_value: float,
                      total_value: float,
                      positions: Dict[str, 'PositionInfo']) -> Tuple[bool, str]:
        """
        检查是否允许添加仓位

        Args:
            code: 股票代码
            position_value: 仓位价值
            total_value: 总资产
            positions: 当前持仓

        Returns:
            (是否允许, 原因)
        """
        # 1. 检查持仓数量
        if len(positions) >= self.max_positions:
            return False, f"持仓数量已达上限 {self.max_positions}"

        # 2. 检查单股仓位
        if code in positions:
            existing_value = positions[code].cost
            new_total = existing_value + position_value
        else:
            new_total = position_value

        if total_value > 0:
            position_pct = new_total / total_value
            if position_pct > self.max_single_position:
                return False, f"单股仓位 {position_pct*100:.1f}% 超过限制 {self.max_single_position*100:.1f}%"

        # 3. 检查行业集中度
        sector = self.sector_map.get(code, "")
        if sector:
            sector_value = sum(
                pos.cost for pos in positions.values()
                if self.sector_map.get(pos.code, "") == sector
            )
            sector_value += position_value

            if total_value > 0:
                sector_pct = sector_value / total_value
                if sector_pct > self.max_sector_exposure:
                    return False, f"行业 {sector} 仓位 {sector_pct*100:.1f}% 超过限制 {self.max_sector_exposure*100:.1f}%"

        return True, "通过"

    def calculate_max_position(self, code: str, total_value: float,
                              positions: Dict[str, 'PositionInfo']) -> float:
        """
        计算最大可加仓位

        Args:
            code: 股票代码
            total_value: 总资产
            positions: 当前持仓

        Returns:
            最大仓位价值
        """
        if total_value <= 0:
            return 0

        # 单股限制
        max_by_single = total_value * self.max_single_position

        # 已有仓位
        existing = positions.get(code)
        if existing:
            max_by_single -= existing.cost

        # 行业限制
        sector = self.sector_map.get(code, "")
        if sector:
            sector_value = sum(
                pos.cost for pos in positions.values()
                if self.sector_map.get(pos.code, "") == sector
            )
            max_by_sector = total_value * self.max_sector_exposure - sector_value
        else:
            max_by_sector = float('inf')

        return max(0, min(max_by_single, max_by_sector))

    def get_concentration_metrics(self, positions: Dict[str, 'PositionInfo'],
                                 total_value: float) -> Dict:
        """
        计算集中度指标

        Args:
            positions: 当前持仓
            total_value: 总资产

        Returns:
            集中度指标
        """
        if total_value <= 0 or not positions:
            return {
                'position_count': 0,
                'top_position_pct': 0,
                'top3_position_pct': 0,
                'hhi': 0,
                'sector_exposure': {}
            }

        # 计算各股权重
        weights = []
        for pos in positions.values():
            weight = pos.cost / total_value
            weights.append(weight)

        weights.sort(reverse=True)

        # HHI指数（赫芬达尔指数）
        hhi = sum(w**2 for w in weights)

        # 行业敞口
        sector_exposure: Dict[str, float] = {}
        for pos in positions.values():
            sector = self.sector_map.get(pos.code, "未知")
            if sector not in sector_exposure:
                sector_exposure[sector] = 0
            sector_exposure[sector] += pos.cost / total_value

        return {
            'position_count': len(positions),
            'top_position_pct': weights[0] if weights else 0,
            'top3_position_pct': sum(weights[:3]) if len(weights) >= 3 else sum(weights),
            'hhi': hhi,
            'sector_exposure': sector_exposure
        }

    def check_correlation(self, returns_matrix: pd.DataFrame,
                         new_code: str) -> Tuple[bool, str]:
        """
        检查新股票与现有持仓的相关性

        Args:
            returns_matrix: 收益率矩阵
            new_code: 新股票代码

        Returns:
            (是否允许, 原因)
        """
        if new_code not in returns_matrix.columns:
            return True, "无历史数据"

        new_returns = returns_matrix[new_code]

        for code in returns_matrix.columns:
            if code == new_code:
                continue

            existing_returns = returns_matrix[code]

            # 计算相关系数
            correlation = new_returns.corr(existing_returns)

            if abs(correlation) > self.max_correlation:
                return False, f"与 {code} 相关性 {correlation:.2f} 超过阈值 {self.max_correlation}"

        return True, "通过"

    def suggest_rebalance(self, positions: Dict[str, 'PositionInfo'],
                         total_value: float) -> List[Dict]:
        """
        建议再平衡操作

        Args:
            positions: 当前持仓
            total_value: 总资产

        Returns:
            建议操作列表
        """
        suggestions = []

        if total_value <= 0:
            return suggestions

        # 检查超配股票
        for code, pos in positions.items():
            weight = pos.cost / total_value

            if weight > self.max_single_position:
                excess_value = (weight - self.max_single_position) * total_value
                suggestions.append({
                    'action': 'reduce',
                    'code': code,
                    'reason': f'超配 {weight*100:.1f}% > {self.max_single_position*100:.1f}%',
                    'value': excess_value
                })

        # 检查行业集中度
        sector_values: Dict[str, float] = {}
        for pos in positions.values():
            sector = self.sector_map.get(pos.code, "未知")
            if sector not in sector_values:
                sector_values[sector] = 0
            sector_values[sector] += pos.cost

        for sector, value in sector_values.items():
            weight = value / total_value
            if weight > self.max_sector_exposure:
                excess_value = (weight - self.max_sector_exposure) * total_value
                suggestions.append({
                    'action': 'reduce_sector',
                    'sector': sector,
                    'reason': f'行业 {sector} 超配 {weight*100:.1f}% > {self.max_sector_exposure*100:.1f}%',
                    'value': excess_value
                })

        return suggestions
