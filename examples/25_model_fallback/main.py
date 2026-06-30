from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional

from dotenv import load_dotenv

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
MODEL_PRIMARY = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
MODEL_FALLBACK = "deepseek-reasoner"
API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# Lazy import with fallback exception classes for mock mode
try:
    from openai import OpenAI, RateLimitError, APITimeoutError, APIError

    _live_client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    HAS_LIVE = bool(API_KEY)
except Exception:
    _live_client = None  # type: ignore[assignment]
    HAS_LIVE = False

    # Fallback exception classes for mock mode
    class RateLimitError(Exception):  # type: ignore[no-redef]
        pass

    class APITimeoutError(Exception):  # type: ignore[no-redef]
        pass

MOCK_MODE = os.getenv("MOCK_MODE", str(not HAS_LIVE)).lower() in ("1", "true", "yes")


# ═══════════════════════════════════════════════════════════════════
# 健康状态 / 退避
# ═══════════════════════════════════════════════════════════════════
class Health(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"     # 有错误但仍在尝试
    UNHEALTHY = "unhealthy"   # 熔断


@dataclass
class CircuitBreaker:
    """简单熔断器：连续失败 N 次后熔断，冷却后尝试半开。"""
    failure_threshold: int = 3
    recovery_timeout: float = 30.0
    half_open_max: int = 2

    failures: int = 0
    successes: int = 0
    last_failure: float = 0.0
    state: Health = Health.HEALTHY
    half_open_attempts: int = 0

    def record_success(self) -> None:
        if self.state == Health.HEALTHY:
            self.failures = 0
            self.successes += 1
        elif self.state == Health.UNHEALTHY:
            # 半开试探成功 → 恢复
            self.half_open_attempts += 1
            if self.half_open_attempts >= self.half_open_max:
                self.state = Health.HEALTHY
                self.failures = 0
                self.half_open_attempts = 0

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure = time.monotonic()
        if self.failures >= self.failure_threshold:
            self.state = Health.UNHEALTHY
            self.half_open_attempts = 0

    def allow_request(self) -> bool:
        if self.state == Health.HEALTHY:
            return True
        if self.state == Health.UNHEALTHY:
            if time.monotonic() - self.last_failure > self.recovery_timeout:
                self.state = Health.HEALTHY  # 半开
                self.failures = 0
                return True
            return False
        return True


# ═══════════════════════════════════════════════════════════════════
# 模型 Fallback 引擎
# ═══════════════════════════════════════════════════════════════════
@dataclass
class ModelEndpoint:
    name: str
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    total_calls: int = 0
    total_failures: int = 0
    total_latency: float = 0.0

    @property
    def avg_latency(self) -> float:
        return self.total_latency / max(self.total_calls, 1)

    @property
    def failure_rate(self) -> float:
        return self.total_failures / max(self.total_calls, 1)


class ModelFallback:
    """主模型→备用模型 fallback 链，带熔断和统计。"""

    def __init__(self, endpoints: list[str]) -> None:
        self.endpoints: dict[str, ModelEndpoint] = {
            name: ModelEndpoint(name=name) for name in endpoints
        }
        self.order = list(endpoints)
        self.fallback_count: dict[str, int] = {}  # 记录 fallback 触发次数

    def _try_model(self, ep: ModelEndpoint, messages: list[dict],
                   tools: list[dict] | None = None) -> tuple[Any | None, str | None]:
        """尝试调用一个模型端点，返回 (response, error)。"""
        if not ep.breaker.allow_request():
            return None, f"熔断: {ep.name}"

        ep.total_calls += 1
        start = time.monotonic()

        try:
            if MOCK_MODE:
                response = self._mock_call(ep.name, messages)
            elif _live_client is not None:
                kwargs: dict[str, Any] = {
                    "model": ep.name,
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": 512,
                }
                if tools:
                    kwargs["tools"] = tools
                response = _live_client.chat.completions.create(**kwargs)
            else:
                return None, "无可用的 API 客户端"

            elapsed = time.monotonic() - start
            ep.total_latency += elapsed
            ep.breaker.record_success()
            return response, None

        except RateLimitError:
            ep.breaker.record_failure()
            ep.total_failures += 1
            return None, "429 限流"
        except APITimeoutError:
            ep.breaker.record_failure()
            ep.total_failures += 1
            return None, "请求超时"
        except Exception as e:
            ep.breaker.record_failure()
            ep.total_failures += 1
            return None, f"错误: {e}"

    def call(self, messages: list[dict], tools: list[dict] | None = None) -> dict[str, Any]:
        """通过 fallback 链调用模型。返回统一结果。"""
        errors: list[str] = []

        for i, name in enumerate(self.order):
            ep = self.endpoints[name]
            response, error = self._try_model(ep, messages, tools)

            if response is not None:
                used_fallback = i > 0
                if used_fallback:
                    fallback_from = self.order[0]
                    self.fallback_count[fallback_from] = \
                        self.fallback_count.get(fallback_from, 0) + 1

                content = response.choices[0].message.content if not MOCK_MODE else response
                return {
                    "ok": True,
                    "model_used": name,
                    "fallback_used": used_fallback,
                    "content": content,
                    "usage": getattr(response, "usage", None),
                }
            errors.append(f"[{name}] {error}")

        return {
            "ok": False,
            "model_used": None,
            "fallback_used": False,
            "content": None,
            "errors": errors,
        }

    @staticmethod
    def _mock_call(model: str, messages: list[dict]) -> str:
        """模拟 API 调用（用于演示）。"""
        last_user = next((m["content"] for m in reversed(messages)
                         if m["role"] == "user"), "")
        time.sleep(0.3)

        # 模拟主模型超时/429
        if "timeout" in last_user.lower() and model == MODEL_PRIMARY:
            raise APITimeoutError("模拟超时")
        if "429" in last_user.lower() and model == MODEL_PRIMARY:
            raise RateLimitError("模拟 429", response=None, body=None)

        return f"[{model}] 收到: {last_user[:60]}..."

    def stats(self) -> str:
        """输出各端点统计信息。"""
        lines = ["\n── Fallback 统计 ──"]
        for name in self.order:
            ep = self.endpoints[name]
            lines.append(
                f"  {name}: calls={ep.total_calls} "
                f"failures={ep.total_failures} "
                f"avg_lat={ep.avg_latency:.2f}s "
                f"state={ep.breaker.state.value}"
            )
        if self.fallback_count:
            for src, count in self.fallback_count.items():
                lines.append(f"  Fallback 触发: {src} → {self.order[1]} ({count}次)")
        return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════
# 演示
# ═══════════════════════════════════════════════════════════════════
def main() -> None:
    print("=" * 60)
    print("模型 Fallback 演示")
    mode_str = "Mock 模式 (输入 'timeout' / '429' 触发切换)" if MOCK_MODE else "真实 API"
    print(f"模式: {mode_str}")
    print(f"主模型: {MODEL_PRIMARY}  →  备用: {MODEL_FALLBACK}")
    print("=" * 60)

    fb = ModelFallback([MODEL_PRIMARY, MODEL_FALLBACK])

    test_cases = [
        ("北京的首都是什么？", "正常请求 → 主模型"),
        ("timeout 测试", "模拟超时 → 自动切换备用"),
        ("429 测试", "模拟 429 → 自动切换备用"),
        ("上海今天天气如何？", "恢复正常 → 主模型"),
    ]

    for query, desc in test_cases:
        print(f"\n── {desc} ──")
        print(f"   查询: {query}")

        messages = [
            {"role": "system", "content": "你是一个有用的助手，请简洁回答。"},
            {"role": "user", "content": query},
        ]

        result = fb.call(messages)

        if result["ok"]:
            tag = "🔄 已切换" if result["fallback_used"] else "✅ 正常"
            print(f"   {tag} 模型: {result['model_used']}")
            print(f"   回复: {str(result['content'])[:80]}")
        else:
            print(f"   ❌ 所有模型失败: {result['errors']}")

    print(fb.stats())


if __name__ == "__main__":
    main()
