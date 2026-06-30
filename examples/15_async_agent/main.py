from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
async_client = AsyncOpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
MAX_STEPS = 5


# ── 异步工具 1：天气查询 ─────────────────────────────────────────
async def async_get_weather(city: str, unit: str = "celsius") -> dict[str, Any]:
    """异步天气查询工具，模拟 API 延迟。"""
    print(f"  [async_get_weather] 查询 {city}...")
    await asyncio.sleep(0.3)  # 模拟网络延迟

    weather_db = {
        "北京": {"temp": 22, "condition": "晴", "humidity": 45},
        "上海": {"temp": 28, "condition": "多云", "humidity": 70},
        "深圳": {"temp": 30, "condition": "阵雨", "humidity": 85},
        "东京": {"temp": 18, "condition": "阴", "humidity": 60},
        "纽约": {"temp": 15, "condition": "小雨", "humidity": 65},
        "伦敦": {"temp": 12, "condition": "雾", "humidity": 80},
    }
    weather = weather_db.get(city)
    if not weather:
        return {"ok": False, "data": None, "error": f"未找到城市「{city}」的天气数据"}

    result = dict(weather)
    if unit == "fahrenheit":
        result["temp"] = round(weather["temp"] * 9 / 5 + 32, 1)
    result["city"] = city
    return {"ok": True, "data": result, "error": None}


# ── 异步工具 2：新闻搜索 ─────────────────────────────────────────
async def async_search_news(query: str, max_results: int = 3) -> dict[str, Any]:
    """异步新闻搜索工具，模拟搜索引擎延迟。"""
    print(f"  [async_search_news] 搜索 {query}...")
    await asyncio.sleep(0.5)  # 模拟搜索延迟

    news_db: dict[str, list[str]] = {
        "AI": [
            "GPT-5 发布，多模态能力大幅提升",
            "OpenAI 与微软达成新的战略合作",
            "AI Agent 在企业自动化中大规模应用",
        ],
        "天气": [
            "全球变暖导致极端天气事件频发",
            "气象局发布高温橙色预警",
            "台风「海鸥」预计下周登陆",
        ],
        "科技": [
            "量子计算突破：1000 量子比特芯片问世",
            "Apple 发布全新 M5 芯片",
            "SpaceX 星舰第六次试飞成功",
        ],
    }
    articles = news_db.get(query, [f"未找到与「{query}」相关的新闻。请尝试其他关键词。"])
    articles = articles[:max_results]
    return {
        "ok": True,
        "data": {"query": query, "articles": articles, "total": len(articles)},
        "error": None,
    }


# ── 异步工具 3：计算器 ───────────────────────────────────────────
async def async_calculate(expression: str) -> dict[str, Any]:
    """异步计算器工具，模拟计算延迟。"""
    print(f"  [async_calculate] 计算 {expression}...")
    await asyncio.sleep(0.1)  # 模拟计算延迟

    import re
    if not re.match(r"^[\d\s+\-*/().%^]+$", expression):
        return {"ok": False, "data": None, "error": "表达式包含非法字符，只允许数字和运算符"}

    try:
        result = eval(expression, {"__builtins__": {}}, {})
        return {"ok": True, "data": {"expression": expression, "result": result}, "error": None}
    except Exception as exc:
        return {"ok": False, "data": None, "error": f"计算错误：{exc}"}


# ── 工具定义 ──────────────────────────────────────────────────────
LOCAL_TOOLS: dict[str, Any] = {
    "async_get_weather": async_get_weather,
    "async_search_news": async_search_news,
    "async_calculate": async_calculate,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "async_get_weather",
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
    },
    {
        "type": "function",
        "function": {
            "name": "async_search_news",
            "description": "搜索最新新闻，支持按关键词查询。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "搜索关键词，如 AI、天气、科技"},
                    "max_results": {
                        "type": "integer",
                        "description": "最大返回结果数，默认 3",
                        "default": 3,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "async_calculate",
            "description": "执行数学计算，支持基本四则运算、幂运算和括号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，如 (3 + 5) * 2",
                    }
                },
                "required": ["expression"],
            },
        },
    },
]


# ── 并行工具执行（核心亮点：asyncio.gather）─────────────────────
async def execute_parallel_tools(tool_calls: list[Any]) -> list[dict[str, Any]]:
    """并行执行多个独立的工具调用。

    使用 asyncio.gather 同时发起所有异步工具调用，
    将串行执行的总延迟从 sum(latencies) 降至 max(latencies)。
    """
    async def call_one(tc: Any) -> dict[str, Any]:
        fn_name = tc.function.name
        fn_args = json.loads(tc.function.arguments)
        fn = LOCAL_TOOLS[fn_name]
        result = await fn(**fn_args)
        return {
            "tool_call_id": tc.id,
            "fn_name": fn_name,
            "result": result,
        }

    # ── asyncio.gather：并行执行所有独立工具调用 ──────────────────
    print("  ⚡ 并行执行工具调用中...")
    results = await asyncio.gather(*[call_one(tc) for tc in tool_calls])
    return results


# ── 异步 Agent 循环 ──────────────────────────────────────────────
async def async_run_agent(user_input: str) -> str:
    """异步 Agent 循环：展示 async/await 在 Agent 中的正确用法。"""

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "你是一个中文智能助手。你可以使用以下工具：\n"
                "1. async_get_weather - 查询城市天气\n"
                "2. async_search_news - 搜索最新新闻\n"
                "3. async_calculate - 数学计算\n\n"
                "当用户的问题需要多个工具时，请在单次回复中同时调用所有需要的工具。\n"
                "回答简洁友好，使用中文。"
            ),
        },
        {"role": "user", "content": user_input},
    ]

    for step in range(1, MAX_STEPS + 1):
        print(f"\n[Step {step}/{MAX_STEPS}] 调用 LLM...")

        # ── 异步 API 调用 ──────────────────────────────────────────
        response = await async_client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.3,
        )

        message = response.choices[0].message

        # 如果没有工具调用，返回最终答案
        if not message.tool_calls:
            return message.content or "抱歉，无法处理您的请求。"

        # ── 添加 assistant 消息（含 tool_calls）到历史 ────────────
        messages.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ],
        })

        # ── 并行执行多个工具（asyncio.gather）─────────────────────
        parallel_results = await execute_parallel_tools(message.tool_calls)

        # ── 将工具结果追加到消息历史 ──────────────────────────────
        for pr in parallel_results:
            print(f"  ✓ {pr['fn_name']}: {json.dumps(pr['result'], ensure_ascii=False)[:100]}")
            messages.append({
                "role": "tool",
                "tool_call_id": pr["tool_call_id"],
                "content": json.dumps(pr["result"], ensure_ascii=False),
            })

    return "抱歉，处理超时，请稍后重试。"


# ── 并行对比演示：串行 vs 并行 ───────────────────────────────────
async def demo_parallel_vs_serial() -> None:
    """演示 asyncio.gather 并行 vs 串行的性能对比。"""
    import time

    # 准备多个并发任务
    tasks = [
        async_get_weather("北京"),
        async_get_weather("上海"),
        async_search_news("AI"),
        async_calculate("100 * 25 + 50"),
    ]

    # 串行执行
    t0 = time.perf_counter()
    serial_results = []
    for task in tasks:
        serial_results.append(await task)
    serial_time = time.perf_counter() - t0

    # 并行执行
    t0 = time.perf_counter()
    parallel_results = await asyncio.gather(*tasks)
    parallel_time = time.perf_counter() - t0

    print(f"\n{'=' * 50}")
    print("性能对比：串行 vs 并行 (asyncio.gather)")
    print(f"{'=' * 50}")
    print(f"串行执行耗时: {serial_time:.2f}s")
    print(f"并行执行耗时: {parallel_time:.2f}s")
    print(f"加速比:       {serial_time / parallel_time:.1f}x")
    print(f"{'=' * 50}")


# ── 主函数 ────────────────────────────────────────────────────────
async def main() -> None:
    print("=== 异步 Agent (Async + asyncio.gather) ===\n")
    print("特性：AsyncOpenAI | 3个异步工具 | asyncio.gather 并行执行 | 串行/并行对比\n")

    # 首先展示并行 vs 串行性能对比
    await demo_parallel_vs_serial()

    # 交互式对话
    print("\n输入问题开始测试（输入 q 退出）：")
    demo_queries = [
        "北京和上海的天气分别如何？",
        "搜索 AI 新闻，并帮我计算 365 * 24",
        "伦敦天气怎么样？科技领域有什么新闻？再算一下 (100 + 50) * 3",
    ]

    for q in demo_queries:
        print(f"\n{'─' * 50}")
        print(f"用户: {q}")
        answer = await async_run_agent(q)
        print(f"助手: {answer}")
        await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
