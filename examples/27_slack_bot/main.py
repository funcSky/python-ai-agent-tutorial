from __future__ import annotations

import json
import os
import re
import time
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

load_dotenv()

# ── DeepSeek Agent ────────────────────────────────────────────────

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

SYSTEM_PROMPT = """\
你是 Slack 智能助手。用中文回复，简洁友好。

可用工具：
- get_weather: 查询城市天气（模拟数据）
- calculate: 执行数学计算

规则：
- 必须调用工具获取数据，不编造
- 回复限制在 300 字以内
"""

# ── 工具定义 ──────────────────────────────────────────────────────

def get_weather(city: str) -> dict[str, Any]:
    """模拟天气查询。"""
    fake_weather: dict[str, dict[str, Any]] = {
        "北京": {"temp": 28, "condition": "晴", "humidity": "45%"},
        "上海": {"temp": 32, "condition": "多云", "humidity": "65%"},
        "深圳": {"temp": 30, "condition": "阵雨", "humidity": "80%"},
        "东京": {"temp": 25, "condition": "阴", "humidity": "55%"},
        "纽约": {"temp": 22, "condition": "晴", "humidity": "40%"},
    }
    result = fake_weather.get(city, {"temp": 20, "condition": "未知", "humidity": "??"})
    return {"city": city, **result}


def calculate(expression: str) -> dict[str, Any]:
    """执行安全的数学计算。"""
    try:
        # 只允许数字、运算符、空格、小数点、括号
        if not re.match(r"^[\d\s+\-*/().%]+$", expression):
            return {"error": "表达式包含不允许的字符"}
        result = eval(expression, {"__builtins__": {}}, {})
        return {"expression": expression, "result": result}
    except Exception as e:
        return {"error": str(e)}


LOCAL_TOOLS: dict[str, Any] = {
    "get_weather": get_weather,
    "calculate": calculate,
}

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的天气",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，如 北京、上海"}
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": "执行数学计算，如 2+3*4",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "数学表达式"}
                },
                "required": ["expression"],
            },
        },
    },
]


def ask_agent(user_input: str) -> str:
    """调用 DeepSeek Agent 处理用户输入，返回最终文本回复。"""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_input},
    ]

    for _ in range(5):  # 最多 5 轮工具调用
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        msg = response.choices[0].message

        if not msg.tool_calls:
            return msg.content or "抱歉，我没能生成回复。"

        # 追加 assistant 消息（含 tool_calls）
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ],
        })

        # 执行每个工具调用
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments)
            fn = LOCAL_TOOLS.get(fn_name)
            if fn:
                result = fn(**fn_args)
            else:
                result = {"error": f"未知工具: {fn_name}"}
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    # 最后一轮强制获取文本回复
    final = client.chat.completions.create(model=MODEL, messages=messages)
    return final.choices[0].message.content or "抱歉，我没能生成回复。"


# ── Slack Bolt App ────────────────────────────────────────────────

app = App(token=os.getenv("SLACK_BOT_TOKEN", ""))


@app.event("app_mention")
def handle_mention(event: dict[str, Any], say: Any) -> None:
    """处理 @mention 事件：提取文本 → 调用 Agent → 回复。"""
    user = event.get("user", "unknown")
    text = event.get("text", "")
    channel = event.get("channel", "")
    thread_ts = event.get("ts", "")

    # 去掉 <@BOT_ID> mention 部分
    clean_text = re.sub(r"<@[A-Z0-9]+>", "", text).strip()
    if not clean_text:
        say(text="你好！请告诉我需要什么帮助？", thread_ts=thread_ts)
        return

    print(f"[{time.strftime('%H:%M:%S')}] 用户 {user} 在 {channel}: {clean_text}")

    try:
        reply = ask_agent(clean_text)
    except Exception as e:
        reply = f"抱歉，出了点问题：{e}"

    say(text=reply, thread_ts=thread_ts)


# ── 启动 ──────────────────────────────────────────────────────────

def main() -> None:
    bot_token = os.getenv("SLACK_BOT_TOKEN")
    app_token = os.getenv("SLACK_APP_TOKEN")

    if not bot_token or not app_token:
        print("⚠️  未配置 SLACK_BOT_TOKEN 或 SLACK_APP_TOKEN")
        print()
        print("这是 Slack Bot 示例代码。要真实运行，需要：")
        print("  1. 前往 https://api.slack.com/apps 创建 App")
        print("  2. 启用 Socket Mode")
        print("  3. 在 OAuth & Permissions 中添加 scopes: app_mentions:read, chat:write")
        print("  4. 安装到工作区，获取 Bot Token (xoxb-...) 和 App Token (xapp-...)")
        print("  5. 设置环境变量：")
        print("     export SLACK_BOT_TOKEN=xoxb-...")
        print("     export SLACK_APP_TOKEN=xapp-...")
        print("     export DEEPSEEK_API_KEY=sk-...")
        print("  6. 重新运行 python examples/27_slack_bot/main.py")
        print()
        print("💡 你也可以单独测试 Agent 功能：")
        print("   python -c \"from examples.27_slack_bot.main import ask_agent; print(ask_agent('北京天气'))\"")
        return

    print("🚀 Slack Bot 启动中...")
    handler = SocketModeHandler(app, app_token)
    handler.start()


if __name__ == "__main__":
    main()
