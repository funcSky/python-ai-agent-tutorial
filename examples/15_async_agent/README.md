# Async Agent (asyncio + asyncio.gather)

异步 Agent 示例：使用 `AsyncOpenAI` + `asyncio.gather` 实现高效的工具并行调用。

## 特性

- **AsyncOpenAI 客户端**：使用 openai 库自带的 `AsyncOpenAI`，无需额外依赖
- **3 个异步工具**：`async_get_weather`、`async_search_news`、`async_calculate`
- **asyncio.gather 并行执行**：多个独立工具调用并发执行，延迟从 sum 降至 max
- **串行 vs 并行对比**：运行时可直观看到加速效果
- **完整 Agent 循环**：展示 async/await 在 Agent loop 中的正确用法
- **错误处理**：工具参数校验、LLM 调用失败的优雅降级

## 核心亮点

```python
# 并行执行多个工具调用
results = await asyncio.gather(*[
    call_one(tc) for tc in tool_calls
])
```

将工具调用的总耗时从 `sum(latencies)` 降至 `max(latencies)`，在多工具场景下有显著的性能提升。

## 环境配置

设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## 运行

```bash
python examples/15_async_agent/main.py
```

## 输出示例

```
=== 异步 Agent (Async + asyncio.gather) ===

性能对比：串行 vs 并行 (asyncio.gather)
串行执行耗时: 1.21s
并行执行耗时: 0.52s
加速比:       2.3x

用户: 北京和上海的天气分别如何？
[Step 1/5] 调用 LLM...
  ⚡ 并行执行工具调用中...
  [async_get_weather] 查询 北京...
  [async_get_weather] 查询 上海...
  ✓ async_get_weather: {"ok": true, "data": {"temp": 22, ...}}
  ✓ async_get_weather: {"ok": true, "data": {"temp": 28, ...}}
助手: 北京当前晴，22°C；上海多云，28°C。
```
