# Redis 缓存 Agent 工具结果

用 Redis 缓存 Agent 工具调用的结果，重复查询时跳过 API 调用，减少延迟和成本。

## 功能

- `InMemoryCache` — 内存缓存实现，接口对齐 `redis.Redis`（get / setex / exists / delete）
- `get_cache_client()` — 缓存客户端工厂：优先连接 Redis，不可用时自动回退到内存缓存
- `CachedTool` — 包装 Agent 工具：执行前查缓存，命中则返回缓存结果；未命中则真实调用并写缓存
- TTL 过期机制：`setex(key, ttl, value)` 设置缓存存活时间，到期自动失效
- 缓存命中率统计：记录 hits / misses，计算命中率
- 不需要真 Redis 也能演示（内存 fallback 模式）

## 安装

```bash
pip install redis
```

或直接安装项目依赖（已包含 redis）：

```bash
pip install -r requirements.txt
```

## 运行

```bash
# 纯内存模式（无需安装 Redis）
python examples/28_redis_cache/main.py

# 使用真实 Redis（需先启动 Redis 服务）
REDIS_URL=redis://localhost:6379/0 python examples/28_redis_cache/main.py
```

## 关键点

1. **怎么用真 Redis**：设置环境变量 `REDIS_URL`，或在代码中调用 `get_cache_client("redis://localhost:6379/0")`
2. **缓存键设计**：对 `{tool_name, args}` 做 MD5 hash，保证相同参数复用缓存
3. **TTL 选择**：实时性要求高的数据设短 TTL（如 60 秒），稳定数据设长 TTL（如 3600 秒）
4. **fallback 安全**：Redis 挂了不影响工具调用，自动降级到内存缓存
5. **统计监控**：通过 `CachedTool.stats` 查看各工具的命中率，优化 TTL 策略
