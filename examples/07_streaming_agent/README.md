# 流式 Agent（Streaming + Tool Calling）

使用 OpenAI SDK 的 `stream=True` 模式调用 DeepSeek API，展示如何在流式输出中正确处理 tool_calls。

## 功能

- 流式输出 LLM 文本响应
- 在流式模式下拼接 tool_calls 参数
- 工具：天气查询（模拟 get_weather）
- 工具执行后再次流式输出最终回答

## 运行

```bash
# 确保根目录下有 .env 文件并设置 DEEPSEEK_API_KEY
python examples/07_streaming_agent/main.py
```

## 关键点

1. 流式模式下 tool_calls 是分片到达的，需要按 index 和 function.name/arguments 手动拼接
2. 收集完所有 tool_calls 后执行本地工具，再将结果发回模型
3. 工具返回格式遵循项目规范：`{"ok": bool, "data": Any, "error": str | None}`
