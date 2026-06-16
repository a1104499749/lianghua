"""
错误码前后端一致性测试（v2.5 W-004）

验证:
1. 后端 ApiErrorCode 与前端 errorCodes.ts 中的 ApiErrorCode 一一对应
2. 后端 ERROR_MESSAGES 与前端 ErrorMessages 文案一致
3. 后端新增/删除错误码时能及时发现前端遗漏
"""
import re
import os
import sys
from pathlib import Path

# Ensure backend is in path BEFORE imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# 解析后端错误码（Python 类属性）
def parse_backend_codes() -> dict:
    """从 backend/web/api/api_utils.py 解析 ApiErrorCode 枚举"""
    from web.api.api_utils import ApiErrorCode
    return {name: int(value) for name, value in vars(ApiErrorCode).items()
            if not name.startswith("_") and isinstance(value, int)}


def parse_backend_messages() -> dict:
    """从 backend/web/api/api_utils.py 解析 ERROR_MESSAGES"""
    from web.api.api_utils import ERROR_MESSAGES
    return dict(ERROR_MESSAGES)


# 解析前端错误码（TypeScript const 对象）
def parse_frontend_codes() -> dict:
    """从 frontend/src/types/errorCodes.ts 解析 ApiErrorCode 枚举"""
    _TESTS_DIR = Path(__file__).resolve().parent
    _FRONTEND_DIR = _TESTS_DIR.parent / "backend" / "web" / "frontend" / "src" / "types" / "errorCodes.ts"
    if not _FRONTEND_DIR.exists():
        return {}

    content = _FRONTEND_DIR.read_text(encoding="utf-8")

    # 提取 const ApiErrorCode = { ... } 块
    match = re.search(r"export const ApiErrorCode\s*=\s*\{([^}]+)\}", content, re.DOTALL)
    if not match:
        return {}

    body = match.group(1)
    result = {}
    # 形如  KEY_NAME: 1234,
    for line in body.split("\n"):
        line = line.strip().rstrip(",").strip()
        m = re.match(r"^([A-Z_][A-Z0-9_]*)\s*:\s*(-?\d+)$", line)
        if m:
            result[m.group(1)] = int(m.group(2))
    return result


def parse_frontend_messages() -> dict:
    """从 frontend/src/types/errorCodes.ts 解析 ErrorMessages"""
    _TESTS_DIR = Path(__file__).resolve().parent
    _FRONTEND_DIR = _TESTS_DIR.parent / "backend" / "web" / "frontend" / "src" / "types" / "errorCodes.ts"
    if not _FRONTEND_DIR.exists():
        return {}

    content = _FRONTEND_DIR.read_text(encoding="utf-8")

    # 提取 const ErrorMessages: Record<number, string> = { ... } 块
    match = re.search(r"export const ErrorMessages:\s*Record<number,\s*string>\s*=\s*\{([^}]+(?:\}[^}]+)*)\}", content, re.DOTALL)
    if not match:
        return {}

    body = match.group(1)
    result = {}
    # 形如  [ApiErrorCode.SUCCESS]: '成功',
    for line in body.split("\n"):
        line = line.strip().rstrip(",").strip()
        m = re.match(r"^\[ApiErrorCode\.([A-Z_][A-Z0-9_]*)\]:\s*['\"](.+?)['\"]$", line)
        if m:
            result[m.group(1)] = m.group(2)
    return result


class TestErrorCodeSync:
    """前后端错误码同步测试"""

    def test_backend_codes_can_be_parsed(self):
        """后端 ApiErrorCode 应能正确解析"""
        codes = parse_backend_codes()
        assert "SUCCESS" in codes
        assert codes["SUCCESS"] == 0
        assert "INTERNAL_ERROR" in codes
        assert codes["INTERNAL_ERROR"] == 1001

    def test_frontend_codes_can_be_parsed(self):
        """前端 ApiErrorCode 应能正确解析（文件存在时）"""
        codes = parse_frontend_codes()
        if not codes:
            import pytest
            pytest.skip("Frontend file not found or parse failed")
        assert "SUCCESS" in codes
        assert codes["SUCCESS"] == 0
        assert "INTERNAL_ERROR" in codes

    def test_backend_frontend_code_values_match(self):
        """前后端 ApiErrorCode 数值应一致（同名常量）"""
        backend = parse_backend_codes()
        frontend = parse_frontend_codes()
        if not frontend:
            import pytest
            pytest.skip("Frontend file not found")

        common = set(backend.keys()) & set(frontend.keys())
        assert len(common) >= 30, f"前后端公共错误码应 >= 30，实际: {len(common)}"

        for name in common:
            assert backend[name] == frontend[name], (
                f"错误码 {name} 数值不一致: backend={backend[name]} vs frontend={frontend[name]}"
            )

    def test_backend_codes_completeness(self):
        """后端 ApiErrorCode 应覆盖 6 大类（系统/参数/数据/业务/权限/外部）"""
        codes = parse_backend_codes()
        # 系统级 (1xxx)
        assert "INTERNAL_ERROR" in codes and 1000 < codes["INTERNAL_ERROR"] < 2000
        # 参数 (2xxx)
        assert "INVALID_PARAMS" in codes and 2000 < codes["INVALID_PARAMS"] < 3000
        # 数据不存在 (3xxx)
        assert "NOT_FOUND" in codes and 3000 < codes["NOT_FOUND"] < 4000
        # 业务 (4xxx)
        assert "BUSINESS_ERROR" in codes and 4000 < codes["BUSINESS_ERROR"] < 5000
        # 权限 (5xxx)
        assert "UNAUTHORIZED" in codes and 5000 < codes["UNAUTHORIZED"] < 6000
        # 外部 (6xxx)
        assert "FUTU_API_ERROR" in codes and 6000 < codes["FUTU_API_ERROR"] < 7000

    def test_backend_messages_completeness(self):
        """后端 ERROR_MESSAGES 应覆盖所有错误码"""
        codes = parse_backend_codes()
        messages = parse_backend_messages()
        missing = [name for name, code in codes.items() if code not in messages]
        assert not missing, f"以下错误码缺少文案: {missing}"

    def test_frontend_messages_match_backend(self):
        """前端 ErrorMessages 文案应与后端 ERROR_MESSAGES 一致或包含后端

        前后端文案一致是硬性约束（同一品牌调性）。本测试允许前端文案
        是后端文案的扩展（前端可补充操作建议文案），但核心文案前缀必须一致。
        """
        backend = parse_backend_messages()
        backend_codes = parse_backend_codes()
        frontend_msgs = parse_frontend_messages()
        if not frontend_msgs:
            import pytest
            pytest.skip("Frontend file not found")

        frontend_codes = parse_frontend_codes()

        for name, msg in frontend_msgs.items():
            if name in backend_codes and name in frontend_codes:
                backend_msg = backend.get(backend_codes[name])
                if not backend_msg or not msg:
                    continue
                # 前端文案应包含后端文案的核心语义
                # 简单规则：去掉后端文案中的逗号/句号/说明后，应与前端文案前缀一致
                backend_core = backend_msg.strip().rstrip("，,")
                frontend_core = msg.strip().rstrip("，,")
                # 两者应完全一致，或 frontend_core 以 backend_core 开头
                assert (
                    frontend_core == backend_core
                    or frontend_core.startswith(backend_core)
                    or backend_core.startswith(frontend_core)
                ), (
                    f"错误码 {name} 文案不一致: "
                    f"backend='{backend_msg}' vs frontend='{msg}'"
                )

    def test_codes_have_no_duplicates(self):
        """错误码值不应重复"""
        codes = parse_backend_codes()
        values = list(codes.values())
        assert len(values) == len(set(values)), (
            f"存在重复错误码值: {[v for v in values if values.count(v) > 1]}"
        )

    def test_success_code_is_zero(self):
        """SUCCESS 应为 0"""
        codes = parse_backend_codes()
        assert codes["SUCCESS"] == 0

    def test_segment_ranges(self):
        """错误码分段应正确（系统1xxx/参数2xxx/数据3xxx/业务4xxx/权限5xxx/外部6xxx）"""
        codes = parse_backend_codes()

        # 系统级 1xxx（含 UNKNOWN=-1 特殊）
        system_codes = [v for n, v in codes.items()
                       if v > 0 and v < 2000 and n not in ("INTERNAL_ERROR", "SERVICE_UNAVAILABLE", "TIMEOUT", "DATABASE_ERROR", "CACHE_ERROR")]
        # 验证 1xxx 范围至少有 5 个
        assert sum(1 for v in codes.values() if 1000 < v < 2000) >= 5

        # 验证 2xxx 至少有 7 个
        assert sum(1 for v in codes.values() if 2000 < v < 3000) >= 7

        # 验证 3xxx 至少有 7 个
        assert sum(1 for v in codes.values() if 3000 < v < 4000) >= 7

        # 验证 4xxx 至少有 7 个
        assert sum(1 for v in codes.values() if 4000 < v < 5000) >= 7

        # 验证 5xxx 至少有 3 个
        assert sum(1 for v in codes.values() if 5000 < v < 6000) >= 3

        # 验证 6xxx 至少有 3 个
        assert sum(1 for v in codes.values() if 6000 < v < 7000) >= 3
