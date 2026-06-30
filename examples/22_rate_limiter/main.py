from __future__ import annotations

import time
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable


# ═══════════════════════════════════════════════════════════════════
# TokenBucket 限流器
# ═══════════════════════════════════════════════════════════════════
@dataclass
class TokenBucket:
    """令牌桶限流器（纯 Python 实现）。

    原理：桶以固定速率填充令牌，最多存 capacity 个。
    每次请求消耗 tokens 个令牌，不足时拒绝。
    """

    capacity: int = 10          # 桶最大容量
    refill_rate: float = 2.0    # 每秒填充令牌数
    tokens_per_request: int = 1  # 每次请求消耗令牌数

    _tokens: float = field(init=False)
    _last_refill: float = field(init=False, default_factory=time.monotonic)
    _lock: threading.Lock = field(init=False, default_factory=threading.Lock)

    def __post_init__(self) -> None:
        self._tokens = float(self.capacity)

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_rate)
        self._last_refill = now

    def consume(self, tokens: int = 1) -> bool:
        """尝试消耗令牌，成功返回 True，否则 False。"""
        with self._lock:
            self._refill()
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def wait_and_consume(self, tokens: int = 1, timeout: float = 30.0) -> bool:
        """等待直到令牌可用，超时返回 False。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.consume(tokens):
                return True
            time.sleep(0.05)
        return False

    @property
    def available(self) -> float:
        with self._lock:
            self._refill()
            return self._tokens


# ═══════════════════════════════════════════════════════════════════
# SlidingWindow 限流器
# ═══════════════════════════════════════════════════════════════════
@dataclass
class SlidingWindow:
    """滑动窗口限流器（纯 Python 实现）。

    原理：记录每次请求的时间戳，窗口内超过 max_requests 则拒绝。
    """

    max_requests: int = 10       # 窗口内最大请求数
    window_seconds: float = 1.0  # 窗口时长（秒）

    _timestamps: deque[float] = field(init=False, default_factory=deque)
    _lock: threading.Lock = field(init=False, default_factory=threading.Lock)

    def _trim(self, now: float) -> None:
        """移除窗口外的旧时间戳。"""
        cutoff = now - self.window_seconds
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

    def allow(self) -> bool:
        """检查请求是否允许通过。"""
        now = time.monotonic()
        with self._lock:
            self._trim(now)
            if len(self._timestamps) < self.max_requests:
                self._timestamps.append(now)
                return True
            return False

    def wait_until_available(self, timeout: float = 30.0) -> bool:
        """等待直到窗口有空位，超时返回 False。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.allow():
                return True
            time.sleep(0.05)
        return False

    @property
    def current_count(self) -> int:
        now = time.monotonic()
        with self._lock:
            self._trim(now)
            return len(self._timestamps)


# ═══════════════════════════════════════════════════════════════════
# RateLimitedAgent — 包装限流到 Agent 调用
# ═══════════════════════════════════════════════════════════════════
@dataclass
class RateLimitedAgent:
    """在 Agent 调用前后集成限流检查。

    调用前：检查令牌桶 + 滑动窗口
    模拟 429 后：等待并重试
    """

    name: str
    bucket: TokenBucket = field(default_factory=lambda: TokenBucket(capacity=5, refill_rate=2.0))
    window: SlidingWindow = field(default_factory=lambda: SlidingWindow(max_requests=5, window_seconds=1.0))
    max_retries: int = 3
    _stats: dict[str, int] = field(default_factory=lambda: {"calls": 0, "rejected": 0, "retried": 0})

    def call(self, func: Callable[[], str]) -> str | None:
        """执行 Agent 调用，含限流前检查 + 429 重试。"""
        self._stats["calls"] += 1

        # 预检查：令牌桶
        if not self.bucket.consume():
            print(f"  [{self.name}] ✗ 令牌不足，请求被拒绝")
            self._stats["rejected"] += 1
            return None

        # 预检查：滑动窗口
        if not self.window.allow():
            print(f"  [{self.name}] ✗ 窗口已满，请求被拒绝")
            self._stats["rejected"] += 1
            # 归还令牌
            self.bucket._tokens = min(self.bucket.capacity, self.bucket._tokens + 1)
            return None

        # 执行 + 429 重试
        for attempt in range(1, self.max_retries + 1):
            try:
                result = func()
                print(f"  [{self.name}] ✓ 调用成功")
                return result
            except RateLimitError:
                self._stats["retried"] += 1
                wait = 2 ** attempt
                print(f"  [{self.name}] ⚠ 429 限流，等待 {wait} 秒后重试 (第 {attempt} 次)")
                time.sleep(wait)

        print(f"  [{self.name}] ✗ 超过最大重试次数")
        return None


class RateLimitError(Exception):
    """模拟 API 429 错误。"""
    pass


# ═══════════════════════════════════════════════════════════════════
# 演示：并发调用时限流效果
# ═══════════════════════════════════════════════════════════════════
def demo() -> None:
    print("=" * 60)
    print("限流器演示 — TokenBucket + SlidingWindow")
    print("=" * 60)

    # ── TokenBucket 演示 ──────────────────────────────────────────
    print("\n[TokenBucket] 容量=5, 填充率=2/秒")
    bucket = TokenBucket(capacity=5, refill_rate=2.0)
    for i in range(8):
        ok = bucket.consume()
        print(f"  请求 #{i+1}: {'✓ 通过' if ok else '✗ 拒绝'} (剩余: {bucket.available:.1f})")

    # ── SlidingWindow 演示 ────────────────────────────────────────
    print("\n[SlidingWindow] 最大 5 请求/秒")
    window = SlidingWindow(max_requests=5, window_seconds=1.0)
    for i in range(8):
        ok = window.allow()
        print(f"  请求 #{i+1}: {'✓ 通过' if ok else '✗ 拒绝'} (窗口内: {window.current_count})")

    # ── 多 Agent 并发调用演示 ─────────────────────────────────────
    print("\n[多 Agent 并发调用]")
    shared_bucket = TokenBucket(capacity=5, refill_rate=3.0)
    shared_window = SlidingWindow(max_requests=6, window_seconds=1.0)

    agent_a = RateLimitedAgent("Agent-A", bucket=shared_bucket, window=shared_window)
    agent_b = RateLimitedAgent("Agent-B", bucket=shared_bucket, window=shared_window)

    # 模拟 429 错误的回调
    call_count = {"count": 0}

    def call_with_rate_limit() -> str:
        call_count["count"] += 1
        if call_count["count"] % 4 == 0:
            raise RateLimitError("模拟 429")
        return "ok"

    print("  发起 10 个并发请求（共享限流器）...")
    results: list[str | None] = []
    threads: list[threading.Thread] = []
    lock = threading.Lock()

    def worker(i: int) -> None:
        agent = agent_a if i % 2 == 0 else agent_b
        r = agent.call(call_with_rate_limit)
        with lock:
            results.append(r)

    for i in range(10):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    success = sum(1 for r in results if r is not None)
    rejected = sum(1 for r in results if r is None)
    print(f"  结果: {success} 成功, {rejected} 被限流拒绝")
    print(f"  统计: {agent_a._stats} | {agent_b._stats}")


if __name__ == "__main__":
    demo()
