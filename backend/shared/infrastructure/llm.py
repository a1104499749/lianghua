"""
LLM 客户端抽象（v2 DDD shared/infrastructure/llm.py）

v2 plan §2.6 + ADR-007: 本地 LLM 路线（Ollama / Qwen 2.5）。
Phase 7 实施，本文件为接口预留 + HTTP 客户端骨架。

不引入 ollama-python 包，直接用 stdlib urllib 或 httpx（已在 requirements.txt）。
"""
from __future__ import annotations

import json
import logging
from typing import Optional, Dict, Any, List

import httpx

logger = logging.getLogger(__name__)


class LLMClient:
    """LLM 客户端（Ollama HTTP API）

    Ollama API 文档：https://github.com/ollama/ollama/blob/main/docs/api.md
    """

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "qwen2.5:7b",
        timeout: float = 60.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def is_available(self) -> bool:
        """检查 Ollama 服务是否可用"""
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """对话接口（同步）

        Args:
            messages: [{"role": "system"/"user"/"assistant", "content": "..."}]
            temperature: 0.0-1.0
            max_tokens: 最大输出 token 数

        Returns:
            模型回复文本
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")

    def generate(
        self,
        prompt: str,
        system: str = "",
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """单轮生成接口

        Args:
            prompt: 用户提示词
            system: 系统提示词（可选）
            temperature: 0.0-1.0
            max_tokens: 最大输出 token 数

        Returns:
            模型生成文本
        """
        messages: List[Dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat(messages, temperature=temperature, max_tokens=max_tokens)

    def name_factor(self, factor_formula: str, factor_values: str = "") -> str:
        """因子命名（Phase 7 用例：输入因子公式 → 输出可读名称）"""
        system = (
            "你是一位量化金融专家。根据因子公式，给出简洁的中文因子名称（不超过 10 字）。"
            "只返回名称，不要解释。"
        )
        prompt = f"因子公式：{factor_formula}"
        if factor_values:
            prompt += f"\n近期取值示例：{factor_values}"
        return self.generate(prompt, system=system, temperature=0.3, max_tokens=32).strip()


# 单例
_default_llm: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    global _default_llm
    if _default_llm is None:
        try:
            from config.settings import settings
            base_url = getattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434")
            model = getattr(settings, "OLLAMA_MODEL", "qwen2.5:7b")
        except Exception:
            base_url, model = "http://127.0.0.1:11434", "qwen2.5:7b"
        _default_llm = LLMClient(base_url=base_url, model=model)
    return _default_llm
