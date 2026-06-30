# 限流器 — TokenBucket + SlidingWindow

纯 Python 实现两种经典限流算法，并可包装到 Agent 调用链路中，在调用前做预检查、遇到 API 429 自动重试。

## 功能

- `TokenBucket` — 令牌桶限流器：恒定速率填充，请求消耗令牌，令牌不足时拒绝
- `SlidingWindow` — 滑动窗口限流器：记录时间戳，窗口内超过上限则拒绝
- `RateLimitedAgent` — 将限流集成到 Agent 调用中：调用前双检 + 429 指数退避重试
- `RateLimitError` — 模拟 API 429 错误，用于演示重试逻辑
- 多线程并发演示：共享限流器下的多 Agent 调用效果

## 安装

无需额外依赖，纯 Python 标准库实现。

## 运行

```bash
python examples/22_rate_limiter/main.py
```

## 关键点

1. **令牌桶**：适合平滑限流，允许短时突发（桶里有积攒的令牌）
2. **滑动窗口**：适合精确 QPS 控制，严格限制窗口内请求数
3. 两种限流器组合使用：令牌桶做资源保护，滑动窗口做并发控制
4. 429 重试采用指数退避（2^n 秒），最多重试 3 次
5. 所有关键方法线程安全（`threading.Lock`）
