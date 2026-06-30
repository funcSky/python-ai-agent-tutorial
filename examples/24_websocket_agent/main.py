from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# Lazy import OpenAI to allow app to start without API key
try:
    from openai import AsyncOpenAI

    _client = AsyncOpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    HAS_CLIENT = True
except Exception:
    _client = None  # type: ignore[assignment]
    HAS_CLIENT = False

MAX_STEPS = 5

# ── 工具定义 ──────────────────────────────────────────────────────
TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的天气",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名"},
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "执行数学计算",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "数学表达式"},
                },
                "required": ["expression"],
            },
        },
    },
]


def execute_tool(name: str, arguments: dict[str, Any]) -> str:
    """执行工具并返回结果字符串。"""
    if name == "get_weather":
        city = arguments.get("city", "未知")
        weather_db = {
            "北京": "晴 22°C 湿度45%",
            "上海": "多云 28°C 湿度70%",
            "深圳": "阵雨 30°C 湿度85%",
            "东京": "阴 18°C 湿度60%",
        }
        return weather_db.get(city, f"未找到「{city}」的天气数据")
    elif name == "calculate":
        expr = arguments.get("expression", "")
        try:
            result = eval(expr, {"__builtins__": {}}, {})
            return str(result)
        except Exception as e:
            return f"计算错误: {e}"
    return "未知工具"


# ═══════════════════════════════════════════════════════════════════
# FastAPI App + WebSocket
# ═══════════════════════════════════════════════════════════════════
app = FastAPI(title="WebSocket Agent Demo")


@app.websocket("/ws/chat")
async def ws_chat(websocket: WebSocket) -> None:
    await websocket.accept()
    print("[ws] 客户端已连接")

    try:
        while True:
            # 接收用户消息
            raw = await websocket.receive_text()
            data = json.loads(raw)
            user_message = data.get("message", "").strip()

            if not user_message:
                await websocket.send_json({"type": "error", "content": "消息不能为空"})
                continue

            # 推送用户消息回显
            await websocket.send_json({"type": "user", "content": user_message})

            # 运行 Agent 循环
            if HAS_CLIENT and _client:
                await _run_agent_loop(websocket, user_message)
            else:
                await _run_mock_agent(websocket, user_message)

    except WebSocketDisconnect:
        print("[ws] 客户端断开连接")
    except Exception as e:
        print(f"[ws] 错误: {e}")
        try:
            await websocket.send_json({"type": "error", "content": str(e)})
        except Exception:
            pass


async def _run_agent_loop(websocket: WebSocket, user_message: str) -> None:
    """真实 Agent 循环：调用 DeepSeek API，支持工具调用，流式推送。"""
    assert _client is not None
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "你是一个有用的助手，可以使用工具查询天气和执行计算。"},
        {"role": "user", "content": user_message},
    ]

    for step in range(MAX_STEPS):
        await websocket.send_json({
            "type": "status",
            "content": f"Agent 思考中... (第 {step + 1} 步)",
        })

        stream = await _client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            stream=True,
        )

        # 收集流式响应
        collected_content = ""
        collected_tool_calls: list[dict[str, Any]] = []
        async for chunk in stream:
            delta = chunk.choices[0].delta
            if delta.content:
                collected_content += delta.content
                await websocket.send_json({"type": "token", "content": delta.content})
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    while len(collected_tool_calls) <= tc.index:
                        collected_tool_calls.append(
                            {"id": "", "function": {"name": "", "arguments": ""}}
                        )
                    if tc.id:
                        collected_tool_calls[tc.index]["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            collected_tool_calls[tc.index]["function"]["name"] = tc.function.name
                        if tc.function.arguments:
                            collected_tool_calls[tc.index]["function"]["arguments"] += tc.function.arguments

        if collected_content:
            assistant_msg: dict[str, Any] = {"role": "assistant", "content": collected_content}
            messages.append(assistant_msg)

        if collected_tool_calls:
            for tc in collected_tool_calls:
                tool_name = tc["function"]["name"]
                args = json.loads(tc["function"]["arguments"]) if tc["function"]["arguments"] else {}

                await websocket.send_json({
                    "type": "tool_call",
                    "content": f"🔧 调用工具: {tool_name}({json.dumps(args, ensure_ascii=False)})",
                })

                result = execute_tool(tool_name, args)

                await websocket.send_json({
                    "type": "tool_result",
                    "content": f"📋 结果: {result}",
                })

                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [tc],
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"] or f"call_{step}",
                    "content": result,
                })

        # 如果 assistant 只发了文本没有 tool_calls，表示最终回复
        if collected_content and not collected_tool_calls:
            await websocket.send_json({"type": "done", "content": "完成"})
            return

    await websocket.send_json({"type": "done", "content": f"达到最大步数 {MAX_STEPS}"})


async def _run_mock_agent(websocket: WebSocket, user_message: str) -> None:
    """Mock Agent（无需 API key）：模拟流式响应 + 工具调用。"""
    await websocket.send_json({"type": "status", "content": "Agent 思考中... (Mock 模式)"})

    # 模拟流式 token
    mock_reply = f"收到您的消息：「{user_message}」。这是模拟回复。请设置 DEEPSEEK_API_KEY 以启用真实 Agent。"
    for char in mock_reply:
        await websocket.send_json({"type": "token", "content": char})
        await asyncio.sleep(0.02)

    # 模拟工具调用
    if "天气" in user_message:
        await asyncio.sleep(0.3)
        await websocket.send_json({
            "type": "tool_call",
            "content": '🔧 调用工具: get_weather({"city":"北京"})',
        })
        await asyncio.sleep(0.3)
        await websocket.send_json({
            "type": "tool_result",
            "content": "📋 结果: 晴 22°C 湿度45%",
        })

    await websocket.send_json({"type": "done", "content": "完成 (Mock)"})


# ── 内嵌 HTML 测试页面 ───────────────────────────────────────────
TEST_PAGE_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>WebSocket Agent 测试</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, -apple-system, sans-serif; background: #1a1a2e; color: #e0e0e0; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
  .container { width: 100%; max-width: 700px; background: #16213e; border-radius: 12px; box-shadow: 0 8px 32px rgba(0,0,0,0.3); overflow: hidden; }
  .header { background: #0f3460; padding: 16px 20px; display: flex; align-items: center; gap: 8px; }
  .header .dot { width: 10px; height: 10px; border-radius: 50%; background: #e94560; }
  .header .dot.connected { background: #00ff88; }
  .header h1 { font-size: 18px; font-weight: 600; }
  .header .status { margin-left: auto; font-size: 12px; color: #888; }
  #messages { height: 400px; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 8px; }
  .msg { padding: 8px 12px; border-radius: 8px; max-width: 85%; animation: fadeIn 0.2s ease; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  .msg.user { align-self: flex-end; background: #e94560; color: #fff; }
  .msg.assistant { align-self: flex-start; background: #1a1a3e; border: 1px solid #333; white-space: pre-wrap; }
  .msg.tool { align-self: flex-start; background: #0f3460; color: #00ff88; font-family: monospace; font-size: 13px; }
  .msg.status { align-self: center; font-size: 12px; color: #666; background: none; padding: 4px; }
  .msg.error { align-self: center; color: #ff6b6b; background: #2a1a1a; }
  .input-area { display: flex; padding: 12px 16px; gap: 8px; border-top: 1px solid #333; }
  #input { flex: 1; padding: 10px 14px; border-radius: 8px; border: 1px solid #444; background: #1a1a2e; color: #e0e0e0; font-size: 14px; outline: none; }
  #input:focus { border-color: #e94560; }
  #send { padding: 10px 20px; border-radius: 8px; border: none; background: #e94560; color: #fff; font-size: 14px; cursor: pointer; font-weight: 600; }
  #send:hover { background: #d63850; }
  #send:disabled { background: #555; cursor: not-allowed; }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div class="dot" id="status-dot"></div>
    <h1>WebSocket Agent</h1>
    <span class="status" id="status-text">未连接</span>
  </div>
  <div id="messages"></div>
  <div class="input-area">
    <input id="input" type="text" placeholder="输入消息... (试试: 北京天气如何？)" autofocus />
    <button id="send" disabled>发送</button>
  </div>
</div>
<script>
const ws = new WebSocket(`ws://${location.host}/ws/chat`);
const messagesEl = document.getElementById('messages');
const inputEl = document.getElementById('input');
const sendBtn = document.getElementById('send');
const statusDot = document.getElementById('status-dot');
const statusText = document.getElementById('status-text');

let assistantMsgEl = null;

ws.onopen = () => {
  statusDot.classList.add('connected');
  statusText.textContent = '已连接';
  sendBtn.disabled = false;
  addMessage('status', '✓ 已连接到 Agent');
};

ws.onclose = () => {
  statusDot.classList.remove('connected');
  statusText.textContent = '已断开';
  sendBtn.disabled = true;
};

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  const type = data.type;
  const content = data.content;

  switch (type) {
    case 'user':
      addMessage('user', content);
      assistantMsgEl = null;
      break;
    case 'token':
      if (!assistantMsgEl) {
        assistantMsgEl = addMessage('assistant', '');
      }
      assistantMsgEl.textContent += content;
      messagesEl.scrollTop = messagesEl.scrollHeight;
      break;
    case 'tool_call':
    case 'tool_result':
      addMessage('tool', content);
      break;
    case 'status':
      addMessage('status', content);
      break;
    case 'done':
      addMessage('status', '✓ ' + content);
      assistantMsgEl = null;
      break;
    case 'error':
      addMessage('error', '✗ ' + content);
      break;
  }
};

function addMessage(type, content) {
  const el = document.createElement('div');
  el.className = 'msg ' + type;
  el.textContent = content;
  messagesEl.appendChild(el);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return el;
}

function send() {
  const msg = inputEl.value.trim();
  if (!msg || ws.readyState !== WebSocket.OPEN) return;
  ws.send(JSON.stringify({ message: msg }));
  inputEl.value = '';
  inputEl.focus();
}

sendBtn.addEventListener('click', send);
inputEl.addEventListener('keydown', (e) => { if (e.key === 'Enter') send(); });
</script>
</body>
</html>"""


@app.get("/")
async def test_page() -> str:
    """返回内嵌 HTML 测试页面。"""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=TEST_PAGE_HTML)


# ═══════════════════════════════════════════════════════════════════
# 启动入口
# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("WebSocket Agent 演示")
    print("=" * 60)
    print(f"\n  模式: {'真实 Agent' if HAS_CLIENT else 'Mock（未设置 API Key）'}")
    print(f"  测试页面: http://localhost:8000")
    print(f"  WebSocket: ws://localhost:8000/ws/chat")
    print(f"\n  启动服务...\n")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
