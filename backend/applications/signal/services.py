"""
信号应用服务（v3.0 DDD applications/signal/services.py）

编排：因子计算 → 信号扫描 → 信号持久化 → 因子评分。
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Dict, List, Optional

import pandas as pd

from domains.factor.services import FactorCalculator
from domains.factor.scoring import FactorScoringService, FactorScore, FactorScoreConfig
from domains.factor.correlation import FactorCorrelationAnalyzer
from domains.strategy.signal_combination import (
    BUILTIN_TEMPLATES,
    SignalCombinationEngine,
    SignalResult,
    SignalRule,
    SignalRuleRepository,
)

logger = logging.getLogger(__name__)


class SignalApplicationService:
    """信号应用服务（编排层）"""

    def __init__(
        self,
        factor_calculator: Optional[FactorCalculator] = None,
        scoring_service: Optional[FactorScoringService] = None,
        signal_engine: Optional[SignalCombinationEngine] = None,
        correlation_analyzer: Optional[FactorCorrelationAnalyzer] = None,
        signal_rule_repo: Optional[SignalRuleRepository] = None,
        signal_log_repo: Any = None,
        market_data_repo: Any = None,
    ):
        self.calculator = factor_calculator or FactorCalculator()
        self.scoring = scoring_service or FactorScoringService(self.calculator)
        self.signal_engine = signal_engine or SignalCombinationEngine(self.calculator)
        self.correlation = correlation_analyzer or FactorCorrelationAnalyzer(self.calculator)
        self.signal_rule_repo = signal_rule_repo
        self.signal_log_repo = signal_log_repo
        self.market_data_repo = market_data_repo

    # ────────── 因子评分 ──────────

    def get_factor_score(
        self,
        code: str,
        kline_type: str = "K_DAY",
        config: Optional[FactorScoreConfig] = None,
        last_n: int = 60,
    ) -> Dict[str, Any]:
        """
        获取因子评分（v3.3 窗口模式 + SQL 层截断 + 实时计算回退）

        关键优化（v3.3）：
        - K 线 df 在 SQL 层截断到 tail(last_n + 80)（80 = max_period warmup buffer）
        - `_get_kline` 传 count=last_n+80 给 repository，SQL 层 LIMIT 拦截
          （K_1M 9W 行不再拉到 Python，节省 9W 行 SELECT + DataFrame 构造开销）
        - cached_panel 走 `load_factor_panel(..., limit=last_n)`，SQL DESC+LIMIT 取最近 N
        - scoring 显式传 `window=last_n` 仅生成 last_n 条分数
        - v3.3 关键：移除 background_tasks.add_task（解耦），K线/score 走实时计算

        v3.2 缓存策略：
        - 优先从 factor_results 表读取已算好的因子
        - 不阻塞：后台异步补算缺失因子（POST /api/v1/factor/calc-async）

        Returns:
            {code, kline_type, latest_score, score_history, source: 'cache' | 'fresh' | 'partial', last_n: int}
        """
        if last_n <= 0:
            raise ValueError("last_n must be positive")

        # v3.3: 因子最大回看周期 = 60（ema60 / momentum_60 / rsi_14 等）
        # 留 80 行 buffer 覆盖所有 warmup 场景，避免截断导致 NaN
        FACTOR_WARMUP_BUFFER = 80
        compute_window = last_n + FACTOR_WARMUP_BUFFER

        # v3.3: _get_kline 传 count=compute_window，SQL 层 LIMIT 提前拦截
        # 避免 K_1M 9W 行 K线被拉满 Python 内存（9W 行 DataFrame 构造 1-2s）
        df = self._get_kline(code, kline_type, count=compute_window)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        # v3.3: 进一步 Python 层截断（兜底；SQL 层已截断过一次）
        df_window = df.tail(compute_window).reset_index(drop=True)

        # 1. 尝试从结果表读取（毫秒级，optional）
        # v3.3 关键：factor_results.db 5.2GB 场景下，即使有 (code, kline_type, factor_name) 索引，
        # 仍可能在 WAL checkpoint / page cache miss 时抖动到 1-10s。
        # 140 行 × 20 因子实时计算 = 50-100ms，比读 5.2GB 表稳态还快，
        # 因此把"读 factor_results"作为可选快路径，结果集 < 5 因子时直接走实时计算。
        cached_panel: Optional[pd.DataFrame] = None
        cached_factors: List[str] = []
        if hasattr(self, "result_repo") and self.result_repo is not None:
            try:
                cached_factors = self.result_repo.list_computed_factors(code, kline_type)
                # v3.3: 因子数 < 5（结果表数据稀薄）直接走实时计算，避免低质量 cached_panel
                if len(cached_factors) >= 5:
                    cached_panel = self.result_repo.load_factor_panel(
                        code=code, kline_type=kline_type,
                        factor_names=cached_factors, limit=last_n,
                    )
            except Exception as e:
                logger.debug("read factor_results failed, fallback to fresh: %s", e)
                cached_factors = []
                cached_panel = None

        # 2. 走结果表 vs 实时计算
        source = "fresh"
        if cached_panel is not None and not cached_panel.empty and len(cached_factors) >= 5:
            # 用结果表组装临时 K线 + 因子 DataFrame
            try:
                # 把缓存的因子值合并到 df 上（按 time_key 对齐）
                df_indexed = df_window.set_index("time_key") if "time_key" in df_window.columns else df_window
                merged = df_indexed.join(cached_panel, how="left")
                # v3.3: 显式传 window=last_n 限制只算 last_n 根分数
                scores = self.scoring.calculate_score(merged, code, config, window=last_n)
                source = "cache"
            except Exception as e:
                logger.warning("cached factor panel 走分失败，回退实时: %s", e)
                scores = self.scoring.calculate_score(df_window, code, config, window=last_n)
                source = "partial" if cached_panel is not None else "fresh"
        else:
            # 3. 回退实时计算（首次 / 缓存不足 / 5.2GB 垃圾数据时）
            scores = self.scoring.calculate_score(df_window, code, config, window=last_n)
            source = "partial" if cached_panel is not None else "fresh"

        if not scores:
            return {"code": code, "error": "评分计算失败"}

        # 补充 time_key 和 code（scores 已被 scoring window 截断到 last_n 条）
        for i, s in enumerate(scores):
            s.code = code
            if i < len(df_window):
                s.time_key = str(df_window.iloc[i].get("time_key", ""))

        # v3.3: scoring 已经按 window 截断到 last_n 条，无需再次 [-60:]
        score_history_window = scores
        latest = scores[-1]
        return {
            "code": code,
            "kline_type": kline_type,
            "source": source,
            "last_n": last_n,  # v3.3: 客户端可知实际窗口大小
            "cached_factors": cached_factors,
            "latest_score": {
                "time_key": latest.time_key,
                "score": latest.score,
                "direction": latest.direction,
                "factor_count": latest.factor_count,
                "positive_count": latest.positive_count,
                "negative_count": latest.negative_count,
            },
            "score_history": [
                {
                    "time_key": s.time_key,
                    "score": s.score,
                    "direction": s.direction,
                }
                for s in score_history_window
            ],
        }

    def batch_factor_score(
        self,
        codes: List[str],
        kline_type: str = "K_DAY",
        config: Optional[FactorScoreConfig] = None,
    ) -> List[Dict[str, Any]]:
        """批量获取因子评分"""
        results = []
        for code in codes:
            try:
                result = self.get_factor_score(code, kline_type, config)
                results.append(result)
            except Exception as e:
                logger.warning("因子评分失败 %s: %s", code, e)
                results.append({"code": code, "error": str(e)})
        return results

    # ────────── 信号扫描 ──────────

    def scan_signals(
        self,
        code: str,
        kline_type: str = "K_DAY",
        rule_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        扫描信号（拉 K 线 → 计算因子 → 评估规则 → 持久化）

        Returns:
            {code, kline_type, signals}
        """
        df = self._get_kline(code, kline_type)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        # 确定规则
        rules = self._resolve_rules(rule_ids)

        # 扫描信号
        signals = self.signal_engine.scan(df, code, kline_type, rules)

        # 持久化信号日志
        if self.signal_log_repo:
            for sig in signals:
                try:
                    self.signal_log_repo.save_signal(sig)
                except Exception as e:
                    logger.warning("信号日志保存失败: %s", e)

        return {
            "code": code,
            "kline_type": kline_type,
            "signals": [
                {
                    "rule_id": s.rule_id,
                    "rule_name": s.rule_name,
                    "time_key": s.time_key,
                    "trigger_price": s.trigger_price,
                    "direction": s.direction.value,
                    "factor_values": s.factor_values,
                }
                for s in signals
            ],
            "signal_count": len(signals),
        }

    # ────────── 信号规则管理 ──────────

    def list_rules(self) -> List[Dict[str, Any]]:
        """列出所有信号规则"""
        if self.signal_rule_repo is None:
            # 无仓储时返回内置模板
            return [self._rule_to_dict(r) for r in BUILTIN_TEMPLATES]

        rules = self.signal_rule_repo.list_rules()
        return [self._rule_to_dict(r) for r in rules]

    def get_rule(self, rule_id: str) -> Optional[Dict[str, Any]]:
        if self.signal_rule_repo is None:
            for r in BUILTIN_TEMPLATES:
                if r.id == rule_id:
                    return self._rule_to_dict(r)
            return None
        rule = self.signal_rule_repo.get_rule(rule_id)
        return self._rule_to_dict(rule) if rule else None

    def save_rule(self, rule_data: Dict[str, Any]) -> Dict[str, Any]:
        """保存自定义规则"""
        from domains.strategy.signal_combination import (
            FactorCondition,
            SignalDirection,
            SignalRule,
            SignalTemplate,
        )

        conditions = [
            FactorCondition(
                factor_id=c["factor_id"],
                operator=c["operator"],
                value=c["value"],
                params=c.get("params", {}),
            )
            for c in rule_data.get("conditions", [])
        ]

        rule = SignalRule(
            id=rule_data["id"],
            name=rule_data["name"],
            template=SignalTemplate(rule_data.get("template", "custom")),
            conditions=conditions,
            direction=SignalDirection(rule_data["direction"]),
            cooldown_days=rule_data.get("cooldown_days", 3),
            enabled=rule_data.get("enabled", True),
            is_builtin=False,
        )

        if self.signal_rule_repo:
            self.signal_rule_repo.save_rule(rule)

        return self._rule_to_dict(rule)

    def delete_rule(self, rule_id: str) -> bool:
        if self.signal_rule_repo is None:
            return False
        self.signal_rule_repo.delete_rule(rule_id)
        return True

    def list_templates(self) -> List[Dict[str, Any]]:
        """列出内置信号模板"""
        return [self._rule_to_dict(r) for r in BUILTIN_TEMPLATES]

    # ────────── 信号历史 ──────────

    def get_signal_history(
        self,
        code: Optional[str] = None,
        rule_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict]:
        """查询历史信号"""
        if self.signal_log_repo is None:
            return []
        return self.signal_log_repo.list_signals(code=code, rule_id=rule_id, limit=limit)

    def get_signal_stats(self) -> Dict:
        """信号统计"""
        if self.signal_log_repo is None:
            return {}
        return self.signal_log_repo.get_stats()

    # ────────── 因子相关性 ──────────

    def analyze_correlation(
        self,
        code: str,
        kline_type: str = "K_DAY",
        factor_names: Optional[List[str]] = None,
        threshold: float = 0.5,
    ) -> Dict[str, Any]:
        """因子相关性分析"""
        df = self._get_kline(code, kline_type)
        if df is None or df.empty:
            return {"code": code, "error": f"无K线数据: {code}"}

        result = self.correlation.analyze(df, factor_names, threshold)
        # 构建矩阵二维数组（前端热力图需要）
        import numpy as np
        matrix_list = []
        if len(result.factors) > 0 and not result.correlation_matrix.empty:
            matrix = result.correlation_matrix
            for i in range(len(result.factors)):
                row = []
                for j in range(len(result.factors)):
                    val = float(matrix.iloc[i, j]) if i < len(matrix.index) and j < len(matrix.columns) and not np.isnan(matrix.iloc[i, j]) else 0.0
                    row.append(val)
                matrix_list.append(row)
        return {
            "code": code,
            "factors": result.factors,
            "correlation_matrix": matrix_list,
            "high_correlation_pairs": result.high_correlation_pairs[:20],
            "groups": result.groups,
            "total_pairs": len(result.factor_pairs),
            "high_corr_count": len(result.high_correlation_pairs),
        }

    # ────────── 内部方法 ──────────

    def _get_kline(self, code: str, kline_type: str, count: int = 0) -> Optional[pd.DataFrame]:
        """获取 K 线数据（v3.3：支持 SQL 层 LIMIT 拦截）

        Args:
            code: 股票代码
            kline_type: K线周期
            count: 返回最近 N 条（0 = 不限）。
                    v3.3 新增，传 > 0 时让 SQL 层 LIMIT 拦截，
                    避免 K_1M 9W 行拉到 Python。
        """
        if self.market_data_repo is None:
            return None
        try:
            df = self.market_data_repo.get_kline(
                code=code, kline_type=kline_type, count=count,
            )
            return df if not df.empty else None
        except Exception as e:
            logger.warning("获取K线失败 %s: %s", code, e)
            return None

    def _resolve_rules(self, rule_ids: Optional[List[str]]) -> List[SignalRule]:
        """解析规则列表"""
        if rule_ids is None:
            # 默认使用所有可用规则
            if self.signal_rule_repo:
                return [r for r in self.signal_rule_repo.list_rules() if r.enabled]
            return [r for r in BUILTIN_TEMPLATES if r.enabled]

        rules = []
        for rid in rule_ids:
            if self.signal_rule_repo:
                rule = self.signal_rule_repo.get_rule(rid)
                if rule and rule.enabled:
                    rules.append(rule)
            else:
                for r in BUILTIN_TEMPLATES:
                    if r.id == rid and r.enabled:
                        rules.append(r)
                        break
        return rules

    def _rule_to_dict(self, rule: SignalRule) -> Dict[str, Any]:
        """规则序列化"""
        return {
            "id": rule.id,
            "name": rule.name,
            "template": rule.template.value if hasattr(rule.template, "value") else str(rule.template),
            "conditions": [
                {
                    "factor_id": c.factor_id,
                    "operator": c.operator,
                    "value": c.value,
                    "params": c.params,
                }
                for c in rule.conditions
            ],
            "direction": rule.direction.value if hasattr(rule.direction, "value") else str(rule.direction),
            "cooldown_days": rule.cooldown_days,
            "enabled": rule.enabled,
            "is_builtin": rule.is_builtin,
        }
