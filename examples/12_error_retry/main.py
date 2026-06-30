from __future__ import annotations

import json
import math
import os
import random
import time
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

random.seed(42)

# ── 错误类型定义 ──────────────────────────────────────────────────
class TransientError(Exception):
    """临时错误，可重试（网络超时、服务暂时不可用）。"""
    pass

class RateLimitError(Exception):
    """限流错误，可重试（需更长退避）。"""
    pass

class FatalError(Exception):
    """永久错误，不应重试（权限不足、参数无效）。"""
    pass


# ── 带重试的工具调用器 ─────────────────────────────────────────────
def call_tool_with_retry(
    tool_name: str,
    params: dict[str, Any],
    max_retries: int = 3,
    base_delay: float = 0.5,
    jitter: float = 0.5,
) -> dict[str, Any]:
    """调用工具并带 exponential backoff + jitter 重试。

    返回统一格式 {"ok": bool, "data": Any, "error": str | None, "retries": int}。
    """
    last_error: str | None = None
    for attempt in range(max_retries + 1):
        try:
            result = _execute_tool(tool_name, params)
            result["retries"] = attempt
            return result

        except TransientError as e:
            last_error = f"[临时错误] {e}"
            print(f"    第 {attempt + 1}/{max_retries + 1} 次尝试失败：{e}")
            if attempt < max_retries:
                delay = base_delay * (2 ** attempt) + random.uniform(0, jitter)
                print(f"    等待 {delay:.2f}s 后重试...")
                time.sleep(delay)

        except RateLimitError as e:
            last_error = f"[限流错误] {e}"
            print(f"    第 {attempt + 1}/{max_retries + 1} 次尝试失败：{e}")
            if attempt < max_retries:
                # 限流错误使用更长的基础退避
                delay = base_delay * (4 ** attempt) + random.uniform(0, jitter * 2)
                print(f"    等待 {delay:.2f}s 后重试...")
                time.sleep(delay)

        except FatalError as e:
            last_error = f"[致命错误] {e}"
            print(f"    第 {attempt + 1}/{max_retries + 1} 次尝试失败：{e}")
            break  # 致命错误立即终止，不重试

    # ── 所有重试耗尽后降级 ─────────────────────────────────────────
    fallback = _get_fallback(tool_name, params)
    fallback["error"] = f"重试耗尽 | {last_error}"
    fallback["retries"] = max_retries + 1
    fallback["ok"] = False
    fallback["_fallback"] = True
    return fallback


# ── 工具执行（带随机失败模拟） ────────────────────────────────────
def _execute_tool(tool_name: str, params: dict[str, Any]) -> dict[str, Any]:
    """模拟可能失败的外部 API 调用，30% 概率失败。"""
    roll = random.random()

    # 30% 概率失败
    if roll < 0.10:
        raise TransientError("网络超时：connection reset")
    elif roll < 0.20:
        raise RateLimitError("API 限流：rate_limit_exceeded")
    elif roll < 0.25:
        raise FatalError("权限不足：no_permission")
    elif roll < 0.30:
        raise TransientError("服务暂时不可用：503 Service Unavailable")

    # 成功
    if tool_name == "get_order_status":
        orders = {"A10086": {"status": "shipped", "eta": "2026-05-28"}}
        order = orders.get(params["order_id"])
        if order:
            return {"ok": True, "data": order, "error": None}
        return {"ok": True, "data": {"status": "not_found"}, "error": None}

    if tool_name == "search_policy":
        policies = {"退货": "30天内可退，需原包装。", "保修": "1年免费保修。"}
        result = policies.get(params["keyword"], "未找到相关政策。")
        return {"ok": True, "data": {"keyword": params["keyword"], "result": result}, "error": None}

    return {"ok": False, "data": None, "error": f"未知工具：{tool_name}"}


# ── 降级答案 ──────────────────────────────────────────────────────
def _get_fallback(tool_name: str, params: dict[str, Any]) -> dict[str, Any]:
    """当工具重试全部失败时，提供体验降级的 fallback 答案。"""
    if tool_name == "get_order_status":
        return {
            "data": {
                "status": "unknown",
                "message": "暂无法查询订单，请稍后重试或联系人工客服。",
            },
            "error": None,
        }
    if tool_name == "search_policy":
        return {
            "data": {
                "keyword": params.get("keyword", ""),
                "result": "系统繁忙，请访问官网帮助中心查看相关政策。",
            },
            "error": None,
        }
    return {"data": {"message": "服务暂时不可用"}, "error": None}


# ── Agent ─────────────────────────────────────────────────────────
def run_agent(user_input: str) -> str:
    client = OpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    tools = [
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
                "name": "search_policy",
                "description": "搜索政策/FAQ",
                "parameters": {
                    "type": "object",
                    "properties": {"keyword": {"type": "string", "description": "关键词"}},
                    "required": ["keyword"],
                },
            },
        },
    ]

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "你是一个客服 Agent。需要查订单或政策时调用工具。"},
        {"role": "user", "content": user_input},
    ]

    for step in range(3):
        response = client.chat.completions.create(
            model=model, messages=messages, tools=tools, tool_choice="auto",
        )
        message = response.choices[0].message

        if not message.tool_calls:
            return message.content or ""

        messages.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tc.id, "type": tc.type,
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in message.tool_calls
            ],
        })

        for tc in message.tool_calls:
            params = json.loads(tc.function.arguments)
            print(f"\n  调用工具 {tc.function.name}({params})")

            result = call_tool_with_retry(tc.function.name, params)
            prefix = "[FALLBACK]" if result.get("_fallback") else "[OK]"
            print(f"  {prefix} 结果：{json.dumps(result, ensure_ascii=False)[:120]}")

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    final = client.chat.completions.create(model=model, messages=messages)
    return final.choices[0].message.content or ""


def main() -> None:
    print("=== Error Handling & Retry ===\n")
    print("模拟 30% 失败率的工具调用，展示 exponential backoff + jitter 重试和 fallback。\n")

    queries = [
        "帮我查一下订单 A10086 的状态",
        "退货政策是什么？",
    ]

    for q in queries:
        print(f"\n{'='*50}")
        print(f"用户: {q}")
        answer = run_agent(q)
        print(f"\nAgent 最终回复: {answer}")

    print("\n演示完成。多次运行观察不同失败模式下的重试行为。")


if __name__ == "__main__":
    main()
