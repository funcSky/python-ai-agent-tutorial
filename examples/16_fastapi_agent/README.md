# FastAPI Agent

将客服 Agent 封装为 FastAPI HTTP 服务，支持同步和 SSE 流式接口。

## 特性

- **POST /chat** — 同步对话接口，一次请求返回完整回复
- **POST /chat/stream** — SSE 流式接口，逐 token 推送 Agent 思考过程
- **Pydantic 请求/响应模型** — 自动校验和文档生成
- **API Key 鉴权** — Header `X-API-Key` 简单鉴权
- **健康检查** — GET /health 无需鉴权
- **自动 OpenAPI 文档** — 访问 /docs 查看 Swagger UI
- **多轮工具调用** — Agent 内置 Agent 循环，支持多次工具调用

## 环境配置

设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
AGENT_API_KEY=demo-key-123          # 本服务的 API Key
```

## 安装依赖

```bash
pip install fastapi uvicorn
```

## 启动服务

```bash
python examples/16_fastapi_agent/main.py
```

## API 文档

启动后访问 http://localhost:8000/docs 查看 Swagger UI。

## 接口示例

### 同步对话

```bash
curl -X POST http://localhost:8000/chat \
  -H "X-API-Key: demo-key-123" \
  -H "Content-Type: application/json" \
  -d '{"message": "帮我查一下订单 A10086"}'
```

返回：
```json
{
  "answer": "您的订单 A10086 已发货，物流承运商为 DHL，预计 2026-06-05 送达。",
  "steps": 2,
  "model": "deepseek-chat"
}
```

### SSE 流式对话

```bash
curl -X POST http://localhost:8000/chat/stream \
  -H "X-API-Key: demo-key-123" \
  -H "Content-Type: application/json" \
  -d '{"message": "退货政策是什么？"}'
```

SSE 事件流：
```
data: {"type": "tool_call", "name": "search_policy"}
data: {"type": "tool_result", "name": "search_policy", "ok": true}
data: {"type": "text", "content": "根据"}
data: {"type": "text", "content": "公司"}
data: {"type": "text", "content": "政策"}
...
data: {"type": "done", "steps": 2}
```

### 鉴权失败

```bash
curl -X POST http://localhost:8000/chat \
  -H "X-API-Key: wrong-key" \
  -H "Content-Type: application/json" \
  -d '{"message": "hello"}'
```

返回 401：
```json
{"detail": "无效的 API Key。请在 Header 中提供正确的 X-API-Key。"}
```

## SSE 事件类型

| type | 说明 |
|------|------|
| `text` | LLM 输出的文本片段 |
| `tool_call` | Agent 调用了工具 |
| `tool_result` | 工具执行结果 |
| `done` | 对话完成 |
| `error` | 发生错误 |
