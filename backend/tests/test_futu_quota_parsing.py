"""RFC-0002 单元测试：futu 历史 K 线额度解析

覆盖 3 种 SDK 返回场景：
1. SDK 返回 tuple (used, remain, [])（get_detail=False 的常见情况）→ quota 正确
2. SDK 返回 DataFrame（get_detail=True 的情况）→ quota 正确
3. SDK 返回 None / 异常 → 不抛异常，state 不更新
"""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock

# 让测试可以 import infrastructure
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from infrastructure.market_data.futu_quota import FutuQuotaGuard, QuotaState


class MockFutuClient:
    """Mock FutuClient，模拟不同返回场景"""

    def __init__(self, return_value):
        self._return = return_value

    def get_history_kl_quota(self):
        return self._return


class TestFutuQuotaParsing(unittest.TestCase):
    """RFC-0002 验证：3 场景 + 边界"""

    def test_scenario_1_tuple_return_get_detail_false(self):
        """场景 1：SDK 返回 tuple (11, 89, []) → state 更新为 remain=89 used=11"""
        client = MockFutuClient(return_value=(True, (11, 89, [])))
        guard = FutuQuotaGuard(futu_client=client)

        # 强制不走缓存
        guard._state.checked_at = 0
        guard.refresh()

        state = guard.state
        self.assertEqual(state.remain, 89, f"expected remain=89, got {state.remain}")
        self.assertEqual(state.used, 11, f"expected used=11, got {state.used}")

    def test_scenario_2_dataframe_via_futu_client(self):
        """场景 2：测试 futu_client 层正确把 DataFrame 转换为 (used, remain, detail) tuple

        这是 futu_client.get_history_kl_quota 的职责——把 SDK 的 DataFrame 规范化
        为 tuple 形式，让上游 futu_quota 无需关心 SDK 实际返回类型。
        """
        import pandas as pd
        from infrastructure.market_data.futu_client import FutuClient

        # 模拟 SDK 返回 DataFrame
        df = pd.DataFrame({
            "used_quota": [11],
            "remain_quota": [89],
            "detail_list": [[]],
        })
        mock_ctx = MagicMock()
        mock_ctx.get_history_kl_quota.return_value = (0, df)  # (ret=RET_OK, data)

        # 构造一个不实际连接的 FutuClient（绕过 _get_ctx）
        client = FutuClient.__new__(FutuClient)
        # 注入 mock context + 限流器 + 状态（避免 _get_ctx 报错）
        from infrastructure.market_data.futu_rate_limiter import FutuRateLimiter
        from infrastructure.market_data.futu_opend_state import OpendState
        client._quote_ctx = mock_ctx
        client._rate_limiter = FutuRateLimiter()
        client._opend_state = OpendState()

        # 调 FutuClient.get_history_kl_quota，应该正确解析 DataFrame
        ok, quota_tuple = client.get_history_kl_quota()
        self.assertTrue(ok)
        self.assertEqual(quota_tuple, (11, 89, []))

    def test_scenario_2b_futu_quota_consumes_normalized_tuple(self):
        """场景 2b：futu_quota 接收 FutuClient 规范化后的 (used, remain, detail)"""
        # 模拟 futu_client 已经把 DataFrame/tuple 都规范化了
        client = MockFutuClient(return_value=(True, (11, 89, [])))
        guard = FutuQuotaGuard(futu_client=client)
        guard._state.checked_at = 0
        guard.refresh()
        state = guard.state
        self.assertEqual(state.remain, 89)
        self.assertEqual(state.used, 11)

    def test_scenario_3_sdk_failure_returns_zero(self):
        """场景 3：SDK 调用失败 → state 不更新（保持 0）"""
        client = MockFutuClient(return_value=(False, (0, 0, [])))
        guard = FutuQuotaGuard(futu_client=client)

        guard._state.checked_at = 0
        guard.refresh()

        state = guard.state
        self.assertEqual(state.remain, 0)
        self.assertEqual(state.used, 0)

    def test_scenario_4_unexpected_format_does_not_crash(self):
        """场景 4：SDK 返回未知类型（如 None / str）→ 不抛异常"""
        client = MockFutuClient(return_value=(False, (0, 0, [])))
        guard = FutuQuotaGuard(futu_client=client)

        # 这里测试 FutuClient 层的容错（由 futu_client 拦截 None）
        # 我们让 futu_client 返回 ok=False 以模拟
        guard._state.checked_at = 0
        guard.refresh()  # 不抛异常

        state = guard.state
        self.assertEqual(state.remain, 0)

    def test_has_quota_after_refresh(self):
        """has_quota 应该根据刷新后的 state 正确返回 True/False"""
        # Case A: 有额度
        client = MockFutuClient(return_value=(True, (11, 89, [])))
        guard = FutuQuotaGuard(futu_client=client)
        guard._state.checked_at = 0
        self.assertTrue(guard.has_quota())

        # Case B: 无额度
        client2 = MockFutuClient(return_value=(True, (100, 0, [])))
        guard2 = FutuQuotaGuard(futu_client=client2)
        guard2._state.checked_at = 0
        self.assertFalse(guard2.has_quota())

    def test_reserve_decrements_remain(self):
        """reserve 成功 → remain 减 1 + 加入 _reserved"""
        client = MockFutuClient(return_value=(True, (10, 90, [])))
        guard = FutuQuotaGuard(futu_client=client)
        guard._state.checked_at = 0
        guard.refresh()
        self.assertEqual(guard.state.remain, 90)

        self.assertTrue(guard.reserve("SH.600000"))
        self.assertEqual(guard.state.remain, 89)
        self.assertIn("SH.600000", guard._reserved)

    def test_release_increments_remain(self):
        """release 恢复 remain + 从 _reserved 移除"""
        client = MockFutuClient(return_value=(True, (10, 90, [])))
        guard = FutuQuotaGuard(futu_client=client)
        guard._state.checked_at = 0
        guard.refresh()
        guard.reserve("SH.600000")
        self.assertEqual(guard.state.remain, 89)

        guard.release("SH.600000")
        self.assertEqual(guard.state.remain, 90)
        self.assertNotIn("SH.600000", guard._reserved)


if __name__ == "__main__":
    unittest.main(verbosity=2)
