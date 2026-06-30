# WebSocket Agent — 实时流式对话 + 工具调用推送

基于 FastAPI WebSocket 的流式 Agent，支持 token 级实时推送、工具调用状态实时反馈，并内嵌可视化 HTML 测试页面。

## 功能

- **WebSocket 端点** `/ws/chat` — 双向通信，支持 JSON 消息格式
- **流式推送** — Agent 思考过程逐 token 推送到客户端
- **工具调用实时反馈** — 工具调用和结果以 `tool_call` / `tool_result` 类型推送
- **内嵌 HTML 测试页面** — 访问 `/` 即可获得可视化 WebSocket 客户端
- **Mock 模式** — 未设置 `DEEPSEEK_API_KEY` 时自动降级为模拟 Agent，无需 API Key 即可演示

## 消息协议

| type         | 说明               |
|-------------|-------------------|
| `user`      | 用户消息回显         |
| `token`     | 流式 token 片段     |
| `tool_call` | 工具调用开始         |
| `tool_result` | 工具返回结果       |
| `status`    | 状态信息            |
| `done`      | 对话结束            |
| `error`     | 错误信息            |

## 安装依赖

```bash
pip install fastapi uvicorn websockets
```

## 启动服务

```bash
python examples/24_websocket_agent/main.py
```

## 测试

1. 浏览器打开 http://localhost:8000
2. 输入消息（如 "北京天气如何？"）
3. 观察流式 token 输出和工具调用状态

也可以使用命令行 WebSocket 客户端测试：

```bash
# 安装 websocat
brew install websocat  # macOS
# 或: cargo install websocat

# 连接并发送消息
echo '{"message":"北京天气如何？"}' | websocat ws://localhost:8000/ws/chat
```

## 关键点

1. **流式 + 工具调用**：通过 `stream=True` 获取逐 token 响应，同时捕获 `delta.tool_calls`
2. **前端自动拼接**：assistant token 累加到同一个 DOM 元素，tool 消息独立显示
3. **Mock 降级**：无 API Key 时自动使用模拟 Agent，便于演示和测试
4. **Agent 循环**：最多 MAX_STEPS=5 轮工具调用，防止无限循环
