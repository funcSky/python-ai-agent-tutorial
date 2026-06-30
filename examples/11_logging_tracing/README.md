# Logging & Tracing

完整的 Agent 步骤追踪：使用 Python logging 为每一步记录 run_id、step 序号、模型输入摘要、工具调用名/参数/结果、耗时、token 估算。

运行前设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行：

```bash
python examples/11_logging_tracing/main.py
```

追踪日志以 JSON Lines 格式写入 `examples/11_logging_tracing/agent_trace.jsonl`，可直接导入 ELK/ClickHouse 等分析系统。
