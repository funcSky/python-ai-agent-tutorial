from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL_SIMPLE = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
MODEL_COMPLEX = os.getenv("DEEPSEEK_COMPLEX_MODEL", MODEL_SIMPLE)
# 生产环境建议：简单问题用 deepseek-chat，复杂问题用 deepseek-reasoner
# MODEL_COMPLEX = os.getenv("DEEPSEEK_COMPLEX_MODEL", "deepseek-reasoner")

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

SIMPLE_TEMPERATURE = 0.3
COMPLEX_TEMPERATURE = 0.1   # 复杂推理需要更低的温度以保证一致性

MAX_STEPS = 5

# ── 模拟工具（客服场景）───────────────────────────────────────────
def get_order_status(order_id: str) -> dict[str, Any]:
    orders = {
        "A10086": {"status": "shipped", "carrier": "DHL", "eta": "2026-06-05"},
        "B20001": {"status": "paid", "carrier": None, "eta": None},
    }
    order = orders.get(order_id.upper())
    if not order:
        return {"ok": False, "data": None, "error": f"订单 {order_id} 不存在"}
    return {"ok": True, "data": order, "error": None}


def calculate_refund(price: float, days: int) -> dict[str, Any]:
    if days <= 7:
        return {"ok": True, "data": {"refund": price, "reason": "7天内全额退款"}, "error": None}
    elif days <= 30:
        refund = round(price * 0.7, 2)
        return {"ok": True, "data": {"refund": refund, "reason": "30天内退70%"}, "error": None}
    return {"ok": True, "data": {"refund": 0.0, "reason": "超过30天无法退款"}, "error": None}


LOCAL_TOOLS = {"get_order_status": get_order_status, "calculate_refund": calculate_refund}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "查询订单状态",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string", "description": "订单号"}},
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_refund",
            "description": "计算退款金额",
            "parameters": {
                "type": "object",
                "properties": {
                    "price": {"type": "number", "description": "商品价格"},
                    "days": {"type": "integer", "description": "购买天数"},
                },
                "required": ["price", "days"],
            },
        },
    },
]


# ── 问题复杂度分类器 ──────────────────────────────────────────────
def classify_complexity(question: str) -> dict[str, Any]:
    """使用轻量关键词 + 规则判断问题复杂度。生产环境可替换为小模型分类。"""
    q_lower = question.lower()

    # 简单关键词：问候、感谢、常识、单一事实查询
    simple_keywords = [
        "你好", "谢谢", "再见", "是什么", "怎么读", "几点",
        "hello", "thanks", "hi", "介绍", "什么是",
    ]
    # 复杂关键词：需要多步推理、计算、比较、查询外部数据
    complex_keywords = [
        "算一下", "帮我查", "订单", "退款", "多少钱", "能不能",
        "对比", "分析", "原因", "怎么办", "为什么", "如果",
        "根据", "查询", "状态", "计算", "比较",
    ]

    simple_hits = sum(1 for kw in simple_keywords if kw in q_lower)
    complex_hits = sum(1 for kw in complex_keywords if kw in q_lower)

    # 长问题默认更复杂
    if len(question) > 80:
        complex_hits += 2

    if complex_hits > simple_hits:
        level = "复杂"
    elif simple_hits > complex_hits:
        level = "简单"
    else:
        level = "中等"

    return {
        "ok": True,
        "data": {"level": level, "simple_score": simple_hits, "complex_score": complex_hits},
        "error": None,
    }


# ── 简单路由：直答，无工具 ────────────────────────────────────────
def simple_answer(question: str) -> dict[str, Any]:
    """简单问题直接调用 LLM，不传 tools，低延迟低消耗。"""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "你是一个中文客服助手，简洁回答用户问题。不超过3句话。"},
        {"role": "user", "content": question},
    ]
    response = client.chat.completions.create(
        model=MODEL_SIMPLE,
        messages=messages,
        temperature=SIMPLE_TEMPERATURE,
    )
    usage = response.usage
    return {
        "ok": True,
        "data": {
            "answer": response.choices[0].message.content or "",
            "input_tokens": usage.input_tokens if usage else 0,
            "output_tokens": usage.completion_tokens if usage else 0,
            "steps": 0,
        },
        "error": None,
    }


# ── 复杂路由：工具 + 推理 ─────────────────────────────────────────
def complex_answer(question: str) -> dict[str, Any]:
    """复杂问题走 Agent 循环：工具调用 + 推理，多步完成。"""
    total_input = 0
    total_output = 0

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "你是一个客服 Agent。规则：\n"
                "1. 使用工具查询订单状态或计算退款金额\n"
                "2. 不确定时告知用户并询问更多信息\n"
                "3. 不要编造信息"
            ),
        },
        {"role": "user", "content": question},
    ]

    step = 0
    for step in range(1, MAX_STEPS + 1):
        response = client.chat.completions.create(
            model=MODEL_COMPLEX,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=COMPLEX_TEMPERATURE,
        )
        usage = response.usage
        if usage:
            total_input += usage.input_tokens or 0
            total_output += usage.completion_tokens or 0

        message = response.choices[0].message

        if not message.tool_calls:
            return {
                "ok": True,
                "data": {
                    "answer": message.content or "",
                    "input_tokens": total_input,
                    "output_tokens": total_output,
                    "steps": step,
                },
                "error": None,
            }

        # 添加 assistant 消息
        tool_calls_serialized = [
            {
                "id": tc.id,
                "type": tc.type,
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in message.tool_calls
        ]
        messages.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": tool_calls_serialized,
        })

        # 执行工具
        for tc in message.tool_calls:
            params = json.loads(tc.function.arguments)
            result = LOCAL_TOOLS[tc.function.name](**params)
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    return {
        "ok": True,
        "data": {
            "answer": "抱歉，处理超时，请稍后重试。",
            "input_tokens": total_input,
            "output_tokens": total_output,
            "steps": step,
        },
        "error": None,
    }


# ── 模型路由器 ────────────────────────────────────────────────────
def route_and_answer(question: str) -> dict[str, Any]:
    """根据问题复杂度自动选择处理路径。"""
    # 步骤 1：分类
    classification = classify_complexity(question)
    level = classification["data"]["level"]

    # 步骤 2：路由
    if level == "简单":
        route = "简单路由 (模型直答，无工具)"
        result = simple_answer(question)
    else:
        route = "复杂路由 (Agent 循环 + 工具调用)"
        result = complex_answer(question)

    # 步骤 3：汇总 token 消耗
    data = result["data"]
    data["classification"] = level
    data["route"] = route
    total_tokens = data.get("input_tokens", 0) + data.get("output_tokens", 0)
    data["total_tokens"] = total_tokens

    # 价格估算（DeepSeek V3: 输入 $0.27/M, 输出 $1.10/M）
    cost_input = data.get("input_tokens", 0) * 0.27 / 1_000_000
    cost_output = data.get("output_tokens", 0) * 1.10 / 1_000_000
    data["estimated_cost"] = round(cost_input + cost_output, 6)

    return result


# ── 主流程 ────────────────────────────────────────────────────────
def main() -> None:
    print("=== 模型路由示例 ===\n")
    print(f"简单问题模型: {MODEL_SIMPLE} (temperature={SIMPLE_TEMPERATURE})")
    print(f"复杂问题模型: {MODEL_COMPLEX} (temperature={COMPLEX_TEMPERATURE})")
    print("生产环境建议: 简单用 deepseek-chat, 复杂用 deepseek-reasoner\n")

    test_cases = [
        ("你好，请问你们支持什么支付方式？", "简单问候+常识"),
        ("什么是AI？请简单介绍一下。", "简单知识问答"),
        ("帮我查一下订单 A10086 的状态", "需要工具调用"),
        ("我买了一台手机花了5999元，用了12天想退款，能退多少钱？", "需要计算+工具"),
        ("我的订单 B20001 付了款但还没发货，同时我想知道如果要退款能退多少", "多步推理+多工具"),
    ]

    total_cost = 0.0
    for i, (question, expected) in enumerate(test_cases, 1):
        print(f"--- 测试 {i} ---")
        print(f"问题: {question}")
        print(f"预期复杂度: {expected}")

        result = route_and_answer(question)
        data = result["data"]

        print(f"分类结果: {data['classification']}")
        print(f"路由决策: {data['route']}")
        print(f"执行步数: {data.get('steps', 0)}")
        print(f"Token 消耗: 输入={data.get('input_tokens', 0)} 输出={data.get('output_tokens', 0)} 合计={data.get('total_tokens', 0)}")
        print(f"预估成本: ${data.get('estimated_cost', 0):.6f}")
        print(f"回答: {data['answer'][:100]}...")
        total_cost += data.get("estimated_cost", 0)
        print()

    print(f"{'=' * 60}")
    print(f"5 个测试总预估成本: ${total_cost:.6f}")
    print()

    # 交互模式
    print("输入自定义问题测试路由（输入 exit 退出）：")
    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            result = route_and_answer(user_input)
            data = result["data"]
            print(f"\n分类: {data['classification']} | 路由: {data['route']}")
            print(f"Token: {data.get('total_tokens', 0)} | 成本: ${data.get('estimated_cost', 0):.6f}")
            print(f"回答: {data['answer']}")
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    main()
