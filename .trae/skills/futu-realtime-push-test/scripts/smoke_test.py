#!/usr/bin/env python3
"""
富途实时订阅开盘前全栈冒烟测试（v2.2.1）

用法：
    python .trae/skills/futu-realtime-push-test/scripts/smoke_test.py

前置条件：
- 后端已启动（默认 http://127.0.0.1:8000）
- OpenD 已登录
- .env 中 REALTIME_ENABLED=true
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urljoin

BASE_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
TEST_CODE = os.getenv("TEST_CODE", "HK.00700")
TEST_SUBTYPE = os.getenv("TEST_SUBTYPE", "QUOTE")
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "10"))


def _api(method: str, path: str, params: dict | None = None, json_body: dict | None = None):
    url = urljoin(BASE_URL, path)
    if params:
        url += "?" + urlencode(params)
    data = None
    headers = {}
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {}
        return {"code": body.get("code", -1), "message": body.get("message", str(e)), "data": None}
    except urllib.error.URLError as e:
        return {"code": -1, "message": str(e.reason), "data": None}


def check_env() -> tuple[bool, str]:
    env_file = Path(".env")
    if env_file.exists():
        content = env_file.read_text(encoding="utf-8")
    else:
        content = ""
    enabled = "REALTIME_ENABLED=true" in content or os.getenv("REALTIME_ENABLED", "false").lower() == "true"
    if not enabled:
        return False, "REALTIME_ENABLED 未设置为 true，请在 .env 中显式开启"
    return True, "REALTIME_ENABLED=true"


def check_subscription_status() -> tuple[bool, str]:
    r = _api("GET", "/api/v1/market-data/realtime/subscription")
    if r.get("code") != 0:
        return False, f"查询订阅状态失败: {r.get('message')}"
    data = r.get("data", {})
    if data.get("connected"):
        return True, f"已连接 OpenD, own_used={data.get('own_used')}, remain={data.get('remain')}"
    return False, f"未连接 OpenD: {data}"


def subscribe() -> tuple[bool, str]:
    r = _api("POST", "/api/v1/market-data/realtime/subscribe", json_body={"code": TEST_CODE, "subtypes": [TEST_SUBTYPE]})
    if r.get("code") != 0:
        return False, f"订阅失败: {r.get('message')}"
    opend_result = r.get("data", {}).get("opend_result", {})
    if opend_result.get("ret") != 0:
        return False, f"OpenD 订阅返回非 0: ret={opend_result.get('ret')} data={opend_result.get('data')}"
    # 订阅成功后立即查额度，确认额度被占用
    time.sleep(0.5)
    sr = _api("GET", "/api/v1/market-data/realtime/subscription")
    if sr.get("code") == 0:
        own_used = sr.get("data", {}).get("own_used", 0)
        if own_used == 0:
            return False, f"订阅成功但额度仍为 0，OpenD 可能未实际生效: {sr.get('data')}"
        return True, f"已订阅 {TEST_CODE} / {TEST_SUBTYPE}，额度 own_used={own_used}"
    return True, f"已订阅 {TEST_CODE} / {TEST_SUBTYPE} (额度查询失败: {sr.get('message')})"


def wait_for_ticks() -> tuple[bool, str]:
    deadline = time.time() + POLL_SECONDS
    while time.time() < deadline:
        r = _api("GET", "/api/v1/market-data/realtime/ticks", params={"code": TEST_CODE, "limit": "5"})
        if r.get("code") == 0 and r.get("data", {}).get("count", 0) > 0:
            rows = r["data"]["rows"]
            last = rows[0]
            return True, f"收到 {len(rows)} 条 tick，最新价 {last.get('last_price')}"
        time.sleep(1)
    return False, f"{POLL_SECONDS}s 内未收到任何 tick"


def check_realtime_kline() -> tuple[bool, str]:
    r = _api("GET", f"/api/v1/market-data/realtime/kline/{TEST_CODE}/K_1M")
    if r.get("code") != 0:
        return False, f"查询实时 K 线失败: {r.get('message')}"
    data = r.get("data", {})
    return True, f"实时 K_1M open={data.get('open')} close={data.get('close')} volume={data.get('volume')}"


def unsubscribe() -> tuple[bool, str]:
    r = _api("POST", "/api/v1/market-data/realtime/unsubscribe", json_body={"code": TEST_CODE, "subtypes": [TEST_SUBTYPE]})
    if r.get("code") == 0:
        return True, f"已反订阅 {TEST_CODE} / {TEST_SUBTYPE}"
    return False, f"反订阅失败: {r.get('message')}"


def main():
    checks = [
        ("环境配置", check_env),
        ("OpenD 连接/额度", check_subscription_status),
        ("订阅股票", subscribe),
        ("等待推送", wait_for_ticks),
        ("实时 K 线聚合", check_realtime_kline),
        ("反订阅", unsubscribe),
    ]

    results = []
    for name, fn in checks:
        ok, msg = fn()
        status = "PASS" if ok else "FAIL"
        results.append((name, ok, msg))
        print(f"[{status}] {name}: {msg}")
        if not ok:
            break

    print("\n========== 汇总 ==========")
    all_pass = all(ok for _, ok, _ in results)
    for name, ok, msg in results:
        print(f"{'[PASS]' if ok else '[FAIL]'} {name}")
    print(f"\n结果: {'全部通过' if all_pass else '存在失败'}")
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
