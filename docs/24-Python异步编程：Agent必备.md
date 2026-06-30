# Python 异步编程：Agent 必备

> 目标：理解 async/await 原理，掌握 asyncio 核心用法，写出高性能异步 Agent loop。

## 1. 为什么 Agent 开发者必须懂 async

Agent 的每一步都在等 I/O——等 LLM API 返回（2-3s）、等工具执行（0.5-2s）、等数据库查询。这些等待期间 CPU 几乎空闲。

同步代码一次等一个，总耗时 = 所有等待之和。一次问答调 3 次 LLM + 2 次工具，串行可能 8-10s。

异步代码在等待期间切换去干别的事，总耗时 ≈ 最慢的那个调用，同样流程可能 < 3s。

更关键的是并发：异步单线程 + 事件循环撑起上千并发，无需为每个请求开线程。

```
同步（串行）：                 异步（并行）：
LLM_1  ████████░░░░            LLM_1  ████░░░░
Tool_1           ████░░░░      Tool_1 ████░░░░
LLM_2                  ████    LLM_2  ████░░░░
→ 总耗时: 8-10s                → 总耗时: ~3s
```

## 2. 同步 vs 异步代码对比

### 同步版本（串行，5s）

```python
import time

def call_llm(prompt):       # 模拟 API，等 2s
    time.sleep(2)
    return f"Answer: {prompt}"

def call_tool(name):         # 模拟工具，等 1s
    time.sleep(1)
    return f"Tool {name} done"

def sync_agent(q):
    t0 = time.time()
    a1 = call_llm(q)
    tr = call_tool("search")
    a2 = call_llm(f"{q} + {tr}")
    print(f"同步耗时: {time.time()-t0:.1f}s")  # 5.0s
    return a2
```

### 异步版本（并行，3s）

```python
import asyncio, time

async def async_llm(prompt):
    await asyncio.sleep(2)
    return f"Answer: {prompt}"

async def async_tool(name):
    await asyncio.sleep(1)
    return f"Tool {name} done"

async def async_agent(q):
    t0 = time.time()
    # 无依赖 → 并行
    llm_task = asyncio.create_task(async_llm(q))
    tool_task = asyncio.create_task(async_tool("search"))
    a1 = await llm_task
    tr = await tool_task
    # 有依赖 → 串行
    a2 = await async_llm(f"{q} + {tr}")
    print(f"异步耗时: {time.time()-t0:.1f}s")  # 3.0s
    return a2

asyncio.run(async_agent("你好"))
```

## 3. async/await 三大核心

### 3.1 协程（Coroutine）

`async def` 定义的函数返回协程对象，不自动执行——必须 `await` 或交给事件循环。

```python
async def hello():
    return "world"

coro = hello()          # 只是创建对象，没有执行
result = asyncio.run(coro)  # asyncio.run() 创建事件循环并运行
```

### 3.2 事件循环（Event Loop）

单线程调度器，不断检查哪些协程可以推进：

```text
while True:
    检查所有等待中的任务：
      如果某个 await 的 I/O 完成了 → 唤醒它继续
      如果全部在等 → 等操作系统通知
```

你不需要手写——`asyncio.run()` 帮你管理。

### 3.3 Task：让协程并发跑

```python
# 错误：串行等待
r1 = await fetch_a()  # 等 2s
r2 = await fetch_b()  # 再等 2s → 共 4s

# 正确：并发
ta = asyncio.create_task(fetch_a())  # 提交到事件循环
tb = asyncio.create_task(fetch_b())
r1 = await ta  # 两个已经在同时跑了
r2 = await tb  # 共约 2s
```

`await` 的本质：挂起当前协程 → 事件循环推进其他任务 → 完成后唤醒，把返回值赋给变量。

## 4. asyncio.gather 并行调用

```python
# 并行请求多个 URL
results = await asyncio.gather(
    fetch(u1), fetch(u2), fetch(u3)
)
# 返回值按传入顺序排列

# 部分失败不中断其他
results = await asyncio.gather(
    risky_a(), risky_b(), risky_c(),
    return_exceptions=True
)
for i, r in enumerate(results):
    if isinstance(r, Exception):
        print(f"任务 {i} 失败: {r}")
```

`as_completed`：谁先完成先处理谁，适合搜索结果渐进展示：

```python
for coro in asyncio.as_completed([fetch(u) for u in urls]):
    result = await coro
    print(f"完成: {result[:50]}...")
```

## 5. 实战：异步 Agent Loop

```python
import asyncio

async def llm_call(messages: list[dict]) -> str:
    await asyncio.sleep(1.5)
    last = messages[-1]["content"]
    if "查订单" in last:
        return '{"tool": "get_order_status", "params": {"order_id": "A10086"}}'
    if "结果" in last:
        return "订单 A10086 已由 DHL 派送，预计今日到达。"
    return "请提供更多信息。"

async def execute_tool(name: str, params: dict) -> str:
    print(f"  [tool] {name}({params})")
    await asyncio.sleep(0.5)
    return f"订单 A10086: 已发货, DHL 9876543210"

async def agent_loop(user_input: str, max_steps: int = 5):
    messages = [
        {"role": "system", "content": "你是客服 Agent，可用工具：get_order_status"},
        {"role": "user", "content": user_input},
    ]
    for step in range(max_steps):
        print(f"\n--- Step {step+1} ---")
        resp = await llm_call(messages)
        if '"tool"' not in resp:
            print(f"最终回答: {resp}")
            return resp
        # 执行工具
        tr = await execute_tool("get_order_status", {"order_id": "A10086"})
        messages.append({"role": "assistant", "content": resp})
        messages.append({"role": "tool", "content": tr})
    return "达到最大步数限制"

asyncio.run(agent_loop("查订单 A10086"))
```

### 并行优化：独立工具同时跑

```python
# LLM 返回 2 个无依赖的 tool_call
tool_tasks = [
    asyncio.create_task(execute_tool(n, p))
    for n, p in [("search", {}), ("query_db", {})]
]
results = await asyncio.gather(*tool_tasks, return_exceptions=True)
```

## 6. 常见坑

### 坑 1：忘记 await

```python
# 错误：协程没有执行！
async def bug():
    async_llm("hello")  # 返回协程对象，但没 await，直接跳过

# 正确：
async def fix():
    await async_llm("hello")
```

### 坑 2：阻塞事件循环

```python
# 错误：time.sleep 阻塞整个事件循环
async def bad():
    time.sleep(5)

# 正确：
async def good():
    await asyncio.sleep(5)

# 必须调同步函数时，放到线程池
async def ok():
    await asyncio.get_running_loop().run_in_executor(None, time.sleep, 5)
```

### 坑 3：混用同步 HTTP 库

```python
# 错误：requests 是同步的
import requests
async def fetch_bad(url):
    return requests.get(url).json()

# 正确：用 httpx 异步模式
import httpx
async def fetch_good(url):
    async with httpx.AsyncClient() as c:
        return (await c.get(url)).json()
```

### 坑 4：gather 中一个挂了全挂

```python
# 不加 return_exceptions，一个异常终止全部
results = await asyncio.gather(a(), b(), c(), return_exceptions=True)
```

### 坑 5：create_task 后忘记存引用（可能被 GC）

```python
task = asyncio.create_task(work())  # 存引用
await task
```

## 7. 练习：把同步 Agent 改成异步

源同步代码：

```python
def sync_llm(p): time.sleep(2); return f"LLM: {p}"
def sync_tool(n, a): time.sleep(0.5); return f"{n}({a})"

def sync_agent(q):
    plan = sync_llm(f"Plan: {q}")
    # 3 个工具串行跑（慢！）
    ra = sync_tool("search", "docs")
    rb = sync_tool("query", "orders")
    rc = sync_tool("check", "status")
    return sync_llm(f"Summary: {plan}+{ra}+{rb}+{rc}")
```

**任务：**

1. 把 `sync_llm` / `sync_tool` 改成 `async`（用 `asyncio.sleep`）。
2. 3 个工具用 `asyncio.gather` 并行。
3. 写 `main()` 对比同步/异步耗时。

**参考答案：**

```python
import asyncio, time

async def async_llm(p):
    await asyncio.sleep(2); return f"LLM: {p}"

async def async_tool(n, a):
    await asyncio.sleep(0.5); return f"{n}({a})"

async def async_agent(q):
    t0 = time.time()
    plan = await async_llm(f"Plan: {q}")
    ra, rb, rc = await asyncio.gather(
        async_tool("search", "docs"),
        async_tool("query", "orders"),
        async_tool("check", "status"),
    )
    result = await async_llm(f"Summary: {plan}+{ra}+{rb}+{rc}")
    print(f"异步耗时: {time.time()-t0:.1f}s")  # ~4.5s vs 同步 5.5s
    return result

asyncio.run(async_agent("查订单"))
```

真实场景工具耗时更长（2-3s），异步收益（节省 4-6s）远比 0.5s 明显。

## 总结

- Agent 是 I/O 密集应用，async/await 是高性能基础。
- 协程 + 事件循环 + Task = asyncio 三件套。
- 独立调用用 `gather` 并行，有依赖的才串行。
- 踩坑：忘记 await、阻塞事件循环、混用同步库、return_exceptions。
