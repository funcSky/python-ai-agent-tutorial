from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable


# ═══════════════════════════════════════════════════════════════════
# 内存缓存（fallback 模式，不需要真 Redis）
# ═══════════════════════════════════════════════════════════════════
@dataclass
class InMemoryCache:
    """内存缓存实现，作为 Redis 不可用时的 fallback。

    接口与 redis.Redis 常用方法对齐：
    - get(key) -> str | None
    - setex(key, ttl_seconds, value)
    - exists(key) -> bool
    - delete(key)
    """

    _store: dict[str, tuple[str, float]] = field(default_factory=dict)

    def get(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expiry = entry
        if expiry != 0 and time.monotonic() > expiry:
            del self._store[key]
            return None
        return value

    def setex(self, key: str, ttl: int, value: str) -> None:
        expiry = time.monotonic() + ttl if ttl > 0 else 0
        self._store[key] = (value, expiry)

    def set(self, key: str, value: str, ex: int = 0) -> None:
        self.setex(key, ex, value)

    def exists(self, key: str) -> bool:
        return self.get(key) is not None

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    @property
    def size(self) -> int:
        return len(self._store)


# ═══════════════════════════════════════════════════════════════════
# 缓存连接工厂
# ═══════════════════════════════════════════════════════════════════
def get_cache_client(redis_url: str | None = None) -> Any:
    """获取缓存客户端：优先 Redis，失败回退到内存缓存。

    Args:
        redis_url: Redis 连接地址，如 'redis://localhost:6379/0'。
                   为 None 时直接使用内存缓存。

    Returns:
        缓存客户端对象（redis.Redis 或 InMemoryCache）。
    """
    if redis_url:
        try:
            import redis

            client = redis.Redis.from_url(redis_url, decode_responses=True)
            client.ping()  # 验证连接
            print(f"[缓存] Redis 已连接: {redis_url}")
            return client
        except (ImportError, Exception) as e:
            print(f"[缓存] Redis 连接失败 ({e})，回退到内存缓存")
    else:
        print("[缓存] 未配置 Redis，使用内存缓存（数据仅进程内有效）")

    return InMemoryCache()


# ═══════════════════════════════════════════════════════════════════
# 带缓存的 Agent 工具包装器
# ═══════════════════════════════════════════════════════════════════
@dataclass
class CachedTool:
    """包装一个 Agent 工具，在执行前查缓存、执行后写缓存。

    特性：
    - 缓存命中时跳过工具执行（节省 API 调用）
    - TTL 自动过期
    - 缓存命中率统计
    """

    name: str
    func: Callable[..., dict[str, Any]]
    cache: Any  # Redis 或 InMemoryCache
    ttl: int = 300  # 缓存过期秒数，默认 5 分钟
    _hits: int = field(default=0, init=False)
    _misses: int = field(default=0, init=False)

    def _cache_key(self, **kwargs) -> str:
        """根据工具名和参数生成缓存键。"""
        raw = json.dumps({"tool": self.name, "args": kwargs}, sort_keys=True)
        return f"agent:tool:{hashlib.md5(raw.encode()).hexdigest()[:16]}"

    def execute(self, **kwargs) -> dict[str, Any]:
        """执行工具调用（带缓存）。"""
        key = self._cache_key(**kwargs)

        # ── 查缓存 ──
        cached = self.cache.get(key)
        if cached is not None:
            self._hits += 1
            result = json.loads(cached)
            result["_cache"] = "hit"
            return result

        # ── 未命中：执行真实调用 ──
        self._misses += 1
        result = self.func(**kwargs)
        result["_cache"] = "miss"

        # ── 写缓存 ──
        self.cache.setex(key, self.ttl, json.dumps(result, default=str))
        return result

    @property
    def hit_rate(self) -> float:
        total = self._hits + self._misses
        if total == 0:
            return 0.0
        return self._hits / total

    @property
    def stats(self) -> dict[str, Any]:
        return {
            "tool": self.name,
            "hits": self._hits,
            "misses": self._misses,
            "total": self._hits + self._misses,
            "hit_rate": f"{self.hit_rate:.1%}",
            "cache_size": getattr(self.cache, "size", "N/A"),
        }


# ═══════════════════════════════════════════════════════════════════
# 演示：缓存效果
# ═══════════════════════════════════════════════════════════════════
def demo() -> None:
    print("=" * 60)
    print("Redis 缓存 Agent 工具结果演示")
    print("=" * 60)

    # ── 初始化缓存客户端（内存模式） ──
    cache = get_cache_client()  # 无 Redis 时自动 fallback

    # ── 模拟一个昂贵的 API 调用 ──
    api_calls: list[str] = []

    def get_weather(city: str) -> dict[str, Any]:
        api_calls.append(city)
        # 模拟网络延迟
        time.sleep(0.1)
        temps = {"北京": 28, "上海": 32, "深圳": 30}
        return {
            "ok": True,
            "data": {"city": city, "temperature": temps.get(city, 25), "unit": "°C"},
            "error": None,
        }

    # ── 包装为缓存工具 ──
    tool = CachedTool(name="get_weather", func=get_weather, cache=cache, ttl=600)

    # ── 第一轮：全部 MISS ──
    print("\n[第一轮] 查询天气（应全部 MISS）")
    cities = ["北京", "上海", "深圳", "北京", "上海"]
    for i, city in enumerate(cities, 1):
        result = tool.execute(city=city)
        tag = result["_cache"]
        temp = result["data"]["temperature"]
        print(f"  {i}. {city}: {temp}°C  [{tag.upper()}]")

    print(f"\n  统计: {tool.stats}")

    # ── 第二轮：部分 HIT ──
    print("\n[第二轮] 再次查询（部分应 HIT）")
    for i, city in enumerate(["北京", "广州", "深圳", "北京", "上海"], 1):
        result = tool.execute(city=city)
        tag = result["_cache"]
        temp = result["data"]["temperature"]
        print(f"  {i}. {city}: {temp}°C  [{tag.upper()}]")

    print(f"\n  最终统计: {tool.stats}")
    print(f"  真实 API 调用次数: {len(api_calls)}")
    print(f"  缓存避免调用次数: {len(cities) * 2 - len(api_calls)}")

    # ── TTL 过期演示 ──
    print("\n[TTL 过期演示] 短 TTL=1 秒")
    short_tool = CachedTool(name="get_weather_short", func=get_weather, cache=cache, ttl=1)

    r1 = short_tool.execute(city="杭州")
    print(f"  第1次: {r1['data']['temperature']}°C [{r1['_cache'].upper()}]")

    r2 = short_tool.execute(city="杭州")
    print(f"  立即再查: {r2['data']['temperature']}°C [{r2['_cache'].upper()}]")

    print("  等待 1.5 秒让缓存过期...")
    time.sleep(1.5)

    r3 = short_tool.execute(city="杭州")
    print(f"  过期后查: {r3['data']['temperature']}°C [{r3['_cache'].upper()}]")
    print(f"  短期统计: {short_tool.stats}")


if __name__ == "__main__":
    demo()
