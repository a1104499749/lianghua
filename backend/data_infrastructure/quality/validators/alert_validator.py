"""预警数据质量校验器。

针对预警数据（list[dict] 或 dict）进行校验，支持 3 种数据形态：
1. rules — 预警规则列表（list[dict]，含 id/code/name/conditions/logic/enabled）
2. logs — 预警日志列表（list[dict]，含 rule_id/rule_name/code/trigger_data）
3. stats — 预警统计（dict，含 rules/logs 计数）

校验层：
1. 完整性：必备字段存在
2. 格式：字段类型正确（id/code/name 等）
3. 时效性：预警时间不超过 24 小时（triggered_at 字段）
4. 异常值：预警频率异常、同一规则重复触发

边界：只校验"预警数据结构是否合理"，不校验预警规则正确性。
"""
from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from data_infrastructure.quality.engine import QualityIssue, QualityLevel

logger = logging.getLogger(__name__)


# 合法的逻辑运算符
_VALID_LOGIC = {"AND", "OR"}

# 合法的严重级别
_VALID_SEVERITIES = {"info", "warning", "critical"}

# 时效性阈值：24 小时（秒）
_TIMELINESS_THRESHOLD_SEC = 24 * 60 * 60

# 规则列表必备字段（AlertEngine.create_rule 返回的字段）
_RULE_REQUIRED_KEYS = {"id", "code", "name", "conditions", "logic", "enabled"}

# 日志必备字段
_LOG_REQUIRED_KEYS = {"rule_id", "rule_name", "code", "trigger_data"}

# stats 必备字段
_STATS_REQUIRED_KEYS = {"rules", "logs"}

# 预警频率异常阈值：单批次 logs 数量 > 此值视为频率异常
_ALERT_FREQUENCY_THRESHOLD = 100
# 同一规则重复触发阈值：同 rule_id 出现次数 > 此值视为重复触发异常
_RULE_REPEAT_THRESHOLD = 10


def _is_list_of_dict(data: Any) -> bool:
    return isinstance(data, list)


class AlertCompletenessValidator:
    """第一层：完整性校验（检查必要字段存在）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if data is None:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="完整性",
                    message="预警数据为空",
                )
            )
            return issues

        # list 形态（rules / logs）
        if isinstance(data, list):
            if len(data) == 0:
                # 空列表视为 INFO（可能 legitimately 无规则/无日志）
                issues.append(
                    QualityIssue(
                        level=QualityLevel.INFO,
                        category="完整性",
                        message="预警数据列表为空",
                    )
                )
            return issues

        # dict 形态（stats 或单条记录）
        if isinstance(data, dict):
            if len(data) == 0:
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="完整性",
                        message="预警数据 dict 为空",
                    )
                )
                return issues

            # stats 形态判断
            if "rules" in data and "logs" in data and len(data) <= 5:
                missing = _STATS_REQUIRED_KEYS - set(data.keys())
                if missing:
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.ERROR,
                            category="完整性",
                            message=f"stats 缺失字段: {missing}",
                        )
                    )
            return issues

        issues.append(
            QualityIssue(
                level=QualityLevel.ERROR,
                category="完整性",
                message=f"预警数据类型非法: {type(data).__name__}",
            )
        )
        return issues


class AlertFormatValidator:
    """第二层：格式校验（字段类型正确）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        # 判断数据形态
        if _is_list_of_dict(data):
            records = data
        elif isinstance(data, dict):
            # stats 或单条记录
            if "rules" in data and "logs" in data and len(data) <= 5:
                # stats 形态：校验计数值为非负整数
                for field_name in ("rules", "logs"):
                    val = data.get(field_name)
                    if val is not None:
                        if isinstance(val, bool) or not isinstance(val, int):
                            issues.append(
                                QualityIssue(
                                    level=QualityLevel.ERROR,
                                    category="格式",
                                    message=f"stats.{field_name} 应为 int，实际为 {type(val).__name__}",
                                    column=field_name,
                                )
                            )
                        elif val < 0:
                            issues.append(
                                QualityIssue(
                                    level=QualityLevel.ERROR,
                                    category="逻辑",
                                    message=f"stats.{field_name} 为负数: {val}",
                                    column=field_name,
                                )
                            )
                return issues
            records = [data]
        else:
            return issues

        is_rules = "rules" in asset_id or (
            len(records) > 0
            and isinstance(records[0], dict)
            and "enabled" in records[0]
            and "conditions" in records[0]
        )

        for idx, rec in enumerate(records):
            if not isinstance(rec, dict):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.ERROR,
                        category="格式",
                        message=f"records[{idx}] 非 dict: {type(rec).__name__}",
                        row_index=idx,
                    )
                )
                continue

            if is_rules:
                self._validate_rule(rec, idx, issues)
            else:
                self._validate_log(rec, idx, issues)

        return issues

    @staticmethod
    def _validate_rule(rec: dict, idx: int, issues: list[QualityIssue]) -> None:
        """校验单条规则记录的格式。"""
        # 必备字段存在性
        missing = _RULE_REQUIRED_KEYS - set(rec.keys())
        if missing:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="完整性",
                    message=f"rules[{idx}] 缺失字段: {missing}",
                    row_index=idx,
                )
            )

        # code 应为 str
        code = rec.get("code")
        if code is not None and not isinstance(code, str):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"rules[{idx}] code 非 str: {type(code).__name__}",
                    row_index=idx,
                    column="code",
                )
            )

        # name 应为 str
        name = rec.get("name")
        if name is not None and not isinstance(name, str):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"rules[{idx}] name 非 str: {type(name).__name__}",
                    row_index=idx,
                    column="name",
                )
            )

        # enabled 应为 bool
        enabled = rec.get("enabled")
        if enabled is not None and not isinstance(enabled, bool):
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"rules[{idx}] enabled 非 bool: {type(enabled).__name__}",
                    row_index=idx,
                    column="enabled",
                )
            )

        # conditions 应为 list
        conditions = rec.get("conditions")
        if conditions is not None and not isinstance(conditions, list):
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="格式",
                    message=f"rules[{idx}] conditions 非 list: {type(conditions).__name__}",
                    row_index=idx,
                    column="conditions",
                )
            )

        # logic 应为合法值
        logic = rec.get("logic")
        if logic is not None and logic not in _VALID_LOGIC:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"rules[{idx}] logic 非法: {logic}（期望 AND/OR）",
                    row_index=idx,
                    column="logic",
                )
            )

        # severity 应合法（如果存在）
        severity = rec.get("severity")
        if severity is not None and severity not in _VALID_SEVERITIES:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"rules[{idx}] severity 非法: {severity}",
                    row_index=idx,
                    column="severity",
                )
            )

    @staticmethod
    def _validate_log(rec: dict, idx: int, issues: list[QualityIssue]) -> None:
        """校验单条日志记录的格式。"""
        # 必备字段存在性
        missing = _LOG_REQUIRED_KEYS - set(rec.keys())
        if missing:
            issues.append(
                QualityIssue(
                    level=QualityLevel.ERROR,
                    category="完整性",
                    message=f"logs[{idx}] 缺失字段: {missing}",
                    row_index=idx,
                )
            )

        # rule_id 应为 int
        rule_id = rec.get("rule_id")
        if rule_id is not None:
            if isinstance(rule_id, bool) or not isinstance(rule_id, int):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="格式",
                        message=f"logs[{idx}] rule_id 非 int: {type(rule_id).__name__}",
                        row_index=idx,
                        column="rule_id",
                    )
                )

        # rule_name / code 应为 str
        for str_field in ("rule_name", "code", "message"):
            val = rec.get(str_field)
            if val is not None and not isinstance(val, str):
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="格式",
                        message=f"logs[{idx}] {str_field} 非 str: {type(val).__name__}",
                        row_index=idx,
                        column=str_field,
                    )
                )

        # severity 应合法（如果存在）
        severity = rec.get("severity")
        if severity is not None and severity not in _VALID_SEVERITIES:
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="格式",
                    message=f"logs[{idx}] severity 非法: {severity}",
                    row_index=idx,
                    column="severity",
                )
            )


class AlertTimelinessValidator:
    """第三层：时效性校验（预警时间不超过 24 小时）。"""

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        # 只对 logs 形态做时效性校验
        if not _is_list_of_dict(data):
            return issues

        # 判断是否为 logs（logs 记录包含 triggered_at 或 rule_id 字段；
        # rules 记录包含 enabled/conditions 字段，跳过时效性校验）
        if len(data) > 0 and isinstance(data[0], dict):
            if "enabled" in data[0] or "conditions" in data[0]:
                return issues

        now = datetime.now(timezone.utc)

        for idx, rec in enumerate(data):
            if not isinstance(rec, dict):
                continue

            triggered_at = rec.get("triggered_at") or rec.get("created_at")
            if triggered_at is None or triggered_at == "":
                # 没有时间字段，仅提示 INFO（部分日志可能无时间戳）
                issues.append(
                    QualityIssue(
                        level=QualityLevel.INFO,
                        category="时效性",
                        message=f"logs[{idx}] 无 triggered_at/created_at 时间戳",
                        row_index=idx,
                        column="triggered_at",
                    )
                )
                continue

            # 尝试解析 ISO 格式时间
            try:
                ts = self._parse_timestamp(triggered_at)
                if ts is None:
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.WARNING,
                            category="时效性",
                            message=f"logs[{idx}] 时间戳格式无法解析: {triggered_at}",
                            row_index=idx,
                            column="triggered_at",
                        )
                    )
                    continue

                delta = (now - ts).total_seconds()
                if delta > _TIMELINESS_THRESHOLD_SEC:
                    hours = delta / 3600
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.WARNING,
                            category="时效性",
                            message=f"logs[{idx}] 预警时间距今 {hours:.1f} 小时，超过 24 小时阈值",
                            row_index=idx,
                            column="triggered_at",
                        )
                    )
                elif delta < 0:
                    # 未来时间
                    issues.append(
                        QualityIssue(
                            level=QualityLevel.WARNING,
                            category="时效性",
                            message=f"logs[{idx}] triggered_at 为未来时间: {triggered_at}",
                            row_index=idx,
                            column="triggered_at",
                        )
                    )
            except Exception:  # noqa: BLE001
                issues.append(
                    QualityIssue(
                        level=QualityLevel.WARNING,
                        category="时效性",
                        message=f"logs[{idx}] 时间戳解析异常: {triggered_at}",
                        row_index=idx,
                        column="triggered_at",
                    )
                )

        return issues

    @staticmethod
    def _parse_timestamp(value: str) -> datetime | None:
        """解析 ISO 格式时间戳，兼容带/不带时区、带 Z 后缀等格式。"""
        if not isinstance(value, str):
            return None
        s = value.strip()
        # 替换 Z 为 +00:00
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(s)
            # 如果无时区信息，假设为 UTC
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except (ValueError, TypeError):
            return None


class AlertOutlierValidator:
    """第四层：异常值检测（预警频率异常 + 同一规则重复触发）。

    仅对 logs 形态生效（rules / stats 不做异常值检测）：
    1. 预警频率异常：单批次 logs 数量 > 阈值 → 告警（可能规则过于敏感或数据源异常）
    2. 同一规则重复触发：同 rule_id 出现次数 > 阈值 → 告警（可能规则误配置）

    所有异常仅标记告警，不丢弃日志。
    """

    def __call__(self, data: Any, asset_id: str) -> list[QualityIssue]:
        issues: list[QualityIssue] = []

        if not _is_list_of_dict(data):
            return issues

        # 判断是否为 logs（rules 形态含 enabled/conditions，跳过）
        if len(data) > 0 and isinstance(data[0], dict):
            if "enabled" in data[0] or "conditions" in data[0]:
                return issues

        # 1. 预警频率异常
        if len(data) > _ALERT_FREQUENCY_THRESHOLD:
            logger.warning(
                "[quality.alert] %s 预警频率异常: %d 条日志（阈值 %d）",
                asset_id, len(data), _ALERT_FREQUENCY_THRESHOLD,
            )
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="异常值",
                    message=(
                        "预警频率异常: %d 条日志（> %d 阈值），可能规则过于敏感，已标记告警"
                        % (len(data), _ALERT_FREQUENCY_THRESHOLD)
                    ),
                )
            )

        # 2. 同一规则重复触发
        rule_ids = []
        for rec in data:
            if isinstance(rec, dict):
                rule_id = rec.get("rule_id")
                if rule_id is not None:
                    rule_ids.append(rule_id)

        if not rule_ids:
            return issues

        rule_counts = Counter(rule_ids)
        repeated = [(rid, cnt) for rid, cnt in rule_counts.items() if cnt > _RULE_REPEAT_THRESHOLD]
        if repeated:
            repeated.sort(key=lambda x: x[1], reverse=True)
            sample = [(rid, cnt) for rid, cnt in repeated[:3]]
            logger.warning(
                "[quality.alert] %s 检测到 %d 个规则重复触发（> %d 次），示例: %s",
                asset_id, len(repeated), _RULE_REPEAT_THRESHOLD, sample,
            )
            issues.append(
                QualityIssue(
                    level=QualityLevel.WARNING,
                    category="异常值",
                    message=(
                        "检测到 %d 个规则重复触发（> %d 次），可能规则误配置，已标记告警"
                        % (len(repeated), _RULE_REPEAT_THRESHOLD)
                    ),
                    column="rule_id",
                )
            )

        return issues


def register_alert_validators(quality_engine: Any) -> None:
    """注册预警数据校验器到质量引擎。

    Args:
        quality_engine: QualityEngine 实例
    """
    quality_engine.register_validator("alert", AlertCompletenessValidator())
    quality_engine.register_validator("alert", AlertFormatValidator())
    quality_engine.register_validator("alert", AlertTimelinessValidator())
    quality_engine.register_validator("alert", AlertOutlierValidator())
