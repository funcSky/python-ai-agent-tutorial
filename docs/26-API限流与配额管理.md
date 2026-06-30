# API 限流与配额管理

> 目标：理解限流策略，学会 Token Bucket 实现，掌握 429 退避，给 Agent 加上生产级并发控制。

## 1. 为什么 Agent 需要限流

### 1.1 保护 API Key

每个 API key 都有频率上限（RPM/TPM）。DeepSeek 免费 key 可能仅 10 RPM / 100K TPM。不加限流，一个并发循环 30 秒就能打爆配额。

### 1.2 控制成本

没有限流的 Agent 几秒能烧几十块：

```python
# 危险——无限循环
while True:
    r = llm.call("再想想还有没有更好的方案？")
    if "满意" in r: break
# 可能几十轮，每轮几千 token
```

### 1.3 公平性

多用户共享一个 key 时，不能一人占满配额。

## 2. 常见限流策略

### 2.1 Token Bucket（令牌桶）

```text
                  每秒放入 N 个令牌
                       ↓  ↓  ↓
                  ┌─────────────┐
                  │  🎫🎫🎫🎫  │  ← 容量（burst）
                  └─────────────┘
                       ↓
                  取走令牌才能发请求
```

桶以固定速率填充，空了拒绝/等待。**最推荐 Agent 使用**：允许短时突发，长期平均可控。

### 2.2 Sliding Window（滑动窗口）

记录最近 N 秒所有请求时间戳，窗口内超限拒绝。精确但内存占用大。

```text
─●──●──●──●──●──●──●──●──▶ now
│←── 窗口(60s) ──→│  8次 > 限制 5次 → 拒绝
```

### 2.3 三种策略对比

| 算法 | 突发 | 复杂度 | Agent 适用 |
|------|------|--------|-----------|
| Token Bucket | ✅ | 中 | ⭐ 首选 |
| Sliding Window | ❌ | 高 | 精确控制场景 |
| Leaky Bucket | ❌ | 低 | 平滑消费队列 |

## 3. 实战：Python Token Bucket

### 3.1 基础版本

```python
import time

class TokenBucket:
    def __init__(self, rate: float, capacity: float):
        self.rate = rate          # 每秒填充令牌数
        self.capacity = capacity  # 桶容量
        self.tokens = capacity
        self.last = time.monotonic()

    def _refill(self):
        now = time.monotonic()
        elapsed = now - self.last
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last = now

    def consume(self, tokens=1.0) -> bool:
        self._refill()
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False

    def wait_time(self, tokens=1.0) -> float:
        self._refill()
        if self.tokens >= tokens:
            return 0.0
        return (tokens - self.tokens) / self.rate
```

### 3.2 异步版本（不阻塞事件循环）

```python
import asyncio

class AsyncTokenBucket:
    def __init__(self, rate: float, capacity: float):
        self.rate = rate
        self.capacity = capacity
        self.tokens = capacity
        self.last = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self):
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
        self.last = now

    async def acquire(self, tokens=1.0):
        async with self._lock:
            while True:
                self._refill()
                if self.tokens >= tokens:
                    self.tokens -= tokens
                    return
                wait = (tokens - self.tokens) / self.rate
                self._lock.release()
                await asyncio.sleep(wait)
                await self._lock.acquire()
```

### 3.3 双层限流器（RPM + TPM）

```python
class AgentRateLimiter:
    def __init__(self, rpm: int, tpm: int):
        self.req_bucket = AsyncTokenBucket(rpm/60.0, rpm)
        self.tok_bucket = AsyncTokenBucket(tpm/60.0, tpm)

    async def acquire(self, est_tokens: int = 0):
        await self.req_bucket.acquire(1)
        if est_tokens > 0:
            await self.tok_bucket.acquire(est_tokens)

    async def call(self, llm_func, messages, est_input: int):
        await self.acquire(est_input)
        result = await llm_func(messages)
        # 实际 token 与预估不符时修正
        actual = result.usage.total_tokens
        if actual > est_input:
            await self.tok_bucket.acquire(actual - est_input)
        return result
```

## 4. API 错误码处理

### 4.1 关键错误码

| 状态码 | 含义 | 策略 |
|--------|------|------|
| 429 | 超速率限制 | 读 Retry-After，等待后重试 |
| 503 | 服务过载 | 指数退避重试 |
| 500/502 | 服务端错误 | 重试，超次换模型 |
| 401 | Key 无效 | 立即失败 |
| 400 | 请求格式错 | 不重试，修正参数 |

### 4.2 429/503 退避实现

```python
import httpx, asyncio, random

async def call_llm_with_retry(messages, max_retries=3):
    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient() as c:
                resp = await c.post(
                    "https://api.deepseek.com/v1/chat/completions",
                    json={"model": "deepseek-chat", "messages": messages},
                    headers={"Authorization": f"Bearer {API_KEY}"},
                    timeout=60,
                )
            if resp.status_code == 200:
                return resp.json()

            if resp.status_code == 429:
                retry_after = int(resp.headers.get("Retry-After", 5))
                print(f"⚠️ 429，等待 {retry_after}s")
                await asyncio.sleep(retry_after)
                continue

            if resp.status_code in (500, 502, 503):
                wait = 2 ** attempt + random.uniform(0, 1)
                print(f"⚠️ {resp.status_code}，{wait:.1f}s 后重试")
                await asyncio.sleep(wait)
                continue

            raise RuntimeError(f"不可重试: {resp.status_code}")

        except (httpx.TimeoutException, httpx.ConnectError) as e:
            wait = 2 ** attempt
            print(f"⚠️ 网络错误 {e}，{wait}s 后重试")
            await asyncio.sleep(wait)

    raise RuntimeError(f"重试 {max_retries} 次后仍失败")
```

关键点：读 Retry-After 头（不是盲等）、指数退避 + jitter（防惊群）、4xx 非 429 不重试。

## 5. 并发控制：Semaphore

Token Bucket 控速率，Semaphore 控并发数——缺一不可：

```text
Token Bucket: 每分钟 60 次（速率）
Semaphore:    同时最多 5 个（并发）

只用 Bucket → 桶满瞬间 20 个并发 → 服务器扛不住
```

```python
sem = asyncio.Semaphore(5)

async def limited_call(url):
    async with sem:
        return await fetch(url)

# 20 个请求，最多 5 个同时进行
results = await asyncio.gather(*[limited_call(u) for u in urls])
```

### 组合限流器

```python
class ConcurrencyController:
    def __init__(self, rpm: int, tpm: int, max_concurrent: int):
        self.limiter = AgentRateLimiter(rpm, tpm)
        self.sem = asyncio.Semaphore(max_concurrent)

    async def call(self, llm_func, messages, est_tokens: int):
        async with self.sem:
            await self.limiter.acquire(est_tokens)
            return await llm_func(messages)
```

## 6. 速率监控

不做监控的限流等于盲飞：

```python
from collections import deque

class RateMonitor:
    def __init__(self, window=60.0):
        self.window = window
        self.times: deque[float] = deque()
        self.token_records: deque[tuple[float, int]] = deque()

    def record(self, tokens: int = 0):
        now = time.monotonic()
        self.times.append(now)
        self.token_records.append((now, tokens))
        self._prune()

    def _prune(self):
        cutoff = time.monotonic() - self.window
        while self.times and self.times[0] < cutoff:
            self.times.popleft()
        while self.token_records and self.token_records[0][0] < cutoff:
            self.token_records.popleft()

    @property
    def rpm(self) -> float:
        self._prune()
        elapsed = time.monotonic() - (self.times[0] if self.times else time.monotonic())
        return len(self.times) / max(elapsed, 1.0) * 60

    @property
    def tpm(self) -> float:
        self._prune()
        total = sum(t for _, t in self.token_records)
        elapsed = time.monotonic() - (self.token_records[0][0] if self.token_records else time.monotonic())
        return total / max(elapsed, 1.0) * 60

    def status(self) -> str:
        return f"📊 RPM: {self.rpm:.1f} | TPM: {self.tpm:.0f} | 窗口请求: {len(self.times)}"
```

配套告警：

```python
async def monitor_loop(mon: RateMonitor, rpm_limit: int, tpm_limit: int):
    while True:
        await asyncio.sleep(5)
        if mon.rpm > rpm_limit * 0.8:
            print(f"⚠️ RPM 达 {rpm_limit} 的 80%")
        if mon.tpm > tpm_limit * 0.8:
            print(f"⚠️ TPM 达 {tpm_limit} 的 80%")
```

## 7. 练习：给 Agent 加上限流器

### 基础 Agent（无限流，危险）

```python
async def base_llm(prompt):
    await asyncio.sleep(0.3)
    return f"回复: {prompt}"

async def base_agent(queries):
    return await asyncio.gather(*[base_llm(q) for q in queries])
# 100 条查询 → 100 个请求瞬间发出
```

### 任务

给 Agent 加：Token Bucket（30 RPM）+ Semaphore（5 并发）+ RateMonitor + 429 模拟退避。

### 参考答案

```python
class LimitedAgent:
    def __init__(self, rpm=30, max_concurrent=5):
        self.bucket = AsyncTokenBucket(rpm/60.0, rpm)
        self.sem = asyncio.Semaphore(max_concurrent)
        self.monitor = RateMonitor()

    async def call(self, prompt: str) -> str:
        await self.bucket.acquire(1)
        async with self.sem:
            if random.random() < 0.1:  # 模拟 10% 429
                await asyncio.sleep(random.uniform(1, 3))
                return await self.call(prompt)
            await asyncio.sleep(0.3)
            self.monitor.record(tokens=100)
            return f"回复: {prompt}"

    async def process(self, queries: list[str]):
        t0 = time.time()
        results = await asyncio.gather(
            *[self.call(q) for q in queries], return_exceptions=True
        )
        print(f"请求: {len(queries)} | {time.time()-t0:.1f}s | "
              f"{len(queries)/(time.time()-t0)*60:.0f} RPM")
        print(self.monitor.status())
        return results

agent = LimitedAgent(rpm=30, max_concurrent=5)
asyncio.run(agent.process([f"查询 #{i}" for i in range(50)]))
```

### 思考题

1. rpm=30 改 rpm=10，总耗时怎么变？
2. 去掉 Semaphore 但留 Bucket 有何风险？
3. 退避用 time.sleep 会怎样？

## 总结

- Agent 必须有速率限制：保护 key、控成本、保证公平。
- Token Bucket 最适合 Agent：支持突发、实现简单。
- 生产需双层限流：RPM（频率）+ TPM（token 量）。
- Semaphore 限制并发 + Token Bucket 限制速率 = 完整方案。
- 429 退避：读 Retry-After 头、指数退避 + jitter、4xx 不重试。
- 监控不能省：实时 RPM/TPM，接近配额提前告警。
