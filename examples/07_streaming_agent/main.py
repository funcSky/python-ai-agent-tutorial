from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")


# ── Tool: 模拟天气查询 ──────────────────────────────────────────
def get_weather(city: str, unit: str = "celsius") -> dict[str, Any]:
    """模拟天气查询工具，返回虚构的天气数据。"""
    fake_weather: dict[str, dict[str, Any]] = {
        "北京": {"temp": 22, "condition": "晴", "humidity": 45},
        "上海": {"temp": 28, "condition": "多云", "humidity": 70},
        "深圳": {"temp": 30, "condition": "阵雨", "humidity": 85},
        "东京": {"temp": 18, "condition": "阴", "humidity": 60},
    }
    weather = fake_weather.get(city)
    if not weather:
        return {"ok": False, "data": None, "error": f"未找到城市「{city}」的天气数据"}
    result = dict(weather)
    if unit == "fahrenheit":
        result["temp"] = round(weather["temp"] * 9 / 5 + 32, 1)
    result["city"] = city
    return {"ok": True, "data": result, "error": None}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的天气信息，支持摄氏度和华氏度。",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名称，如北京、上海"},
                    "unit": {
                        "type": "string",
                        "enum": ["celsius", "fahrenheit"],
                        "description": "温度单位，默认摄氏",
                    },
                },
                "required": ["city"],
            },
        },
    }
]

LOCAL_TOOLS: dict[str, Any] = {"get_weather": get_weather}


# ── 流式 Agent ──────────────────────────────────────────────────
def run_streaming_agent(user_input: str) -> str:
    """流式调用 DeepSeek，处理 tool_calls 并进行二次流式输出。"""
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": "你是一个中文天气助手。用户询问天气时调用 get_weather 工具。回答简洁友好。",
        },
        {"role": "user", "content": user_input},
    ]

    # 第一次流式请求
    stream = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
        stream=True,
    )

    # 在流式模式下收集完整的 tool_calls
    tool_calls_buffer: list[dict[str, Any]] = []
    content_buffer: list[str] = []
    current_tool_call: dict[str, Any] | None = None

    print("\n[流式输出]")
    for chunk in stream:
        delta = chunk.choices[0].delta if chunk.choices else None
        if delta is None:
            continue

        # 处理文本内容（流式打印）
        if delta.content:
            print(delta.content, end="", flush=True)
            content_buffer.append(delta.content)

        # 处理 tool_calls（在流式中需要手动拼接）
        if delta.tool_calls:
            for tc_delta in delta.tool_calls:
                idx = tc_delta.index
                while len(tool_calls_buffer) <= idx:
                    tool_calls_buffer.append(
                        {
                            "id": "",
                            "type": "function",
                            "function": {"name": "", "arguments": ""},
                        }
                    )
                if tc_delta.id:
                    tool_calls_buffer[idx]["id"] = tc_delta.id
                if tc_delta.function:
                    if tc_delta.function.name:
                        tool_calls_buffer[idx]["function"]["name"] = tc_delta.function.name
                    if tc_delta.function.arguments:
                        tool_calls_buffer[idx]["function"]["arguments"] += tc_delta.function.arguments
    print()

    # 如果模型没有调用工具，直接返回
    if not tool_calls_buffer:
        return ""

    # 添加 assistant 消息（含 tool_calls）
    assistant_content = "".join(content_buffer) or None
    messages.append({
        "role": "assistant",
        "content": assistant_content,
        "tool_calls": tool_calls_buffer,
    })

    # 执行工具并收集结果
    for tc in tool_calls_buffer:
        fn_name = tc["function"]["name"]
        fn_args = json.loads(tc["function"]["arguments"])
        result = LOCAL_TOOLS[fn_name](**fn_args)
        messages.append({
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": json.dumps(result, ensure_ascii=False),
        })
        print(f"\n[调用工具 {fn_name}] {json.dumps(result, ensure_ascii=False)}")

    # 第二次流式请求（最终回答）
    final_stream = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        stream=True,
    )
    print("\n[最终回答]")
    final_content: list[str] = []
    for chunk in final_stream:
        delta = chunk.choices[0].delta if chunk.choices else None
        if delta and delta.content:
            print(delta.content, end="", flush=True)
            final_content.append(delta.content)
    print()
    return "".join(final_content)


def main() -> None:
    print("=== 流式 Agent ===\n")
    print("示例问题：北京今天天气怎么样？\n")
    while True:
        try:
            user_input = input("> ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            run_streaming_agent(user_input)
            print()
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    main()
