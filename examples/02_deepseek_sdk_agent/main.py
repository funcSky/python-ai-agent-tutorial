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


def get_order_status(order_id: str) -> dict[str, Any]:
    fake_orders = {
        "A10086": {"status": "shipped", "carrier": "DHL", "eta": "2026-05-28"},
        "B20001": {"status": "paid", "carrier": None, "eta": None},
    }
    order = fake_orders.get(order_id)
    if not order:
        return {"ok": False, "data": None, "error": "订单不存在"}
    return {"ok": True, "data": order, "error": None}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "查询订单状态。只有用户询问订单物流、支付、发货状态时才调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单号，例如 A10086",
                    }
                },
                "required": ["order_id"],
            },
        },
    }
]


LOCAL_TOOLS = {
    "get_order_status": get_order_status,
}


def run_agent(user_input: str) -> str:
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": "你是一个中文客服 Agent。需要订单状态时调用工具；资料不足时先询问用户。",
        },
        {"role": "user", "content": user_input},
    ]

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        tool_choice="auto",
    )
    message = response.choices[0].message

    if not message.tool_calls:
        return message.content or ""

    messages.append(
        {
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": tool_call.type,
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments,
                    },
                }
                for tool_call in message.tool_calls
            ],
        }
    )

    for tool_call in message.tool_calls:
        arguments = json.loads(tool_call.function.arguments)
        tool_result = LOCAL_TOOLS[tool_call.function.name](**arguments)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(tool_result, ensure_ascii=False),
            }
        )

    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
    )
    return final_response.choices[0].message.content or ""


def main() -> None:
    print("DeepSeek SDK Agent。示例问题：帮我查一下订单 A10086 的物流状态。")
    user_input = input("> ").strip()
    print(run_agent(user_input))


if __name__ == "__main__":
    main()
