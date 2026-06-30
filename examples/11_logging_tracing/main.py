from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ── 日志配置：双通道 ───────────────────────────────────────────────
# 1) 控制台：可读格式
# 2) 文件：JSON Lines 格式，供下游分析/ELK 消费
LOG_FILE = os.path.join(os.path.dirname(__file__), "agent_trace.jsonl")

file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setFormatter(logging.Formatter("%(message)s"))  # 原始 JSON

console_handler = logging.StreamHandler()
console_handler.setFormatter(
    logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%H:%M:%S")
)

logger = logging.getLogger("agent_tracer")
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)
logger.addHandler(console_handler)


# ── 模拟工具 ──────────────────────────────────────────────────────
def search_knowledge_base(query: str) -> dict[str, Any]:
    """模拟知识库搜索。"""
    time.sleep(0.15)  # 模拟延迟
    knowledge = {
        "退货政策": "30 天内凭发票可退货，商品需保持原包装。",
        "物流时效": "一线城市 1-2 天，二三线城市 3-5 天。",
    }
    result = knowledge.get(query, "未找到相关政策。")
    return {"ok": True, "data": {"query": query, "result": result}, "error": None}


def calculate_price(product: str, quantity: int) -> dict[str, Any]:
    """模拟价格计算。"""
    time.sleep(0.1)
    prices = {"widget": 9.9, "gadget": 19.9}
    unit_price = prices.get(product, 5.0)
    total = unit_price * quantity
    return {"ok": True, "data": {"product": product, "unit_price": unit_price, "quantity": quantity, "total": total}, "error": None}


# ── 工具注册 ──────────────────────────────────────────────────────
LOCAL_TOOLS = {
    "search_knowledge_base": search_knowledge_base,
    "calculate_price": calculate_price,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "搜索知识库获取政策、FAQ 等信息。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "搜索关键词"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_price",
            "description": "计算商品价格。",
            "parameters": {
                "type": "object",
                "properties": {
                    "product": {"type": "string", "description": "商品名"},
                    "quantity": {"type": "integer", "description": "数量"},
                },
                "required": ["product", "quantity"],
            },
        },
    },
]


# ── 日志辅助函数 ──────────────────────────────────────────────────
def _estimate_tokens(text: str) -> int:
    """简单的 token 估算（中文按字，英文按 1 token ≈ 4 字符）。"""
    return len(text)


def _truncate(text: str, max_len: int = 80) -> str:
    return text[:max_len] + "..." if len(text) > max_len else text


def log_step(
    run_id: str,
    step: int,
    event: str,
    model_input_summary: str = "",
    tool_name: str = "",
    tool_params: dict[str, Any] | None = None,
    tool_result: dict[str, Any] | None = None,
    elapsed_ms: float = 0,
    token_estimate: int = 0,
    model_output: str = "",
    extra: dict[str, Any] | None = None,
) -> None:
    """写一行结构化追踪日志。"""
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "run_id": run_id,
        "step": step,
        "event": event,
        "model_input_summary": model_input_summary,
        "tool_name": tool_name,
        "tool_params": tool_params,
        "tool_result": tool_result,
        "elapsed_ms": round(elapsed_ms, 2),
        "token_estimate": token_estimate,
        "model_output": _truncate(model_output, 200),
        **(extra or {}),
    }
    logger.info(json.dumps(entry, ensure_ascii=False))


# ── Agent Loop ────────────────────────────────────────────────────
def run_agent(user_input: str, max_steps: int = 3) -> str:
    client = OpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    run_id = str(uuid.uuid4())[:8]

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "你是一个客服 Agent，可以搜索知识库、计算价格。按需调用工具。"},
        {"role": "user", "content": user_input},
    ]

    for step in range(1, max_steps + 1):
        t0 = time.perf_counter()

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        message = response.choices[0].message
        elapsed = (time.perf_counter() - t0) * 1000

        usage = response.usage
        token_est = usage.total_tokens if usage else _estimate_tokens(user_input)

        log_step(
            run_id=run_id,
            step=step,
            event="model_call",
            model_input_summary=_truncate(user_input),
            elapsed_ms=elapsed,
            token_estimate=token_est,
            model_output=message.content or "(tool_call)",
        )

        if not message.tool_calls:
            log_step(run_id=run_id, step=step, event="final_answer", model_output=message.content or "")
            return message.content or ""

        messages.append({
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in message.tool_calls
            ],
        })

        for tc in message.tool_calls:
            t_tool = time.perf_counter()
            params = json.loads(tc.function.arguments)
            tool_fn = LOCAL_TOOLS[tc.function.name]
            result = tool_fn(**params)
            tool_elapsed = (time.perf_counter() - t_tool) * 1000

            log_step(
                run_id=run_id,
                step=step,
                event="tool_call",
                tool_name=tc.function.name,
                tool_params=params,
                tool_result=result,
                elapsed_ms=tool_elapsed,
            )

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

        user_input = ""  # 后续 step 的 user_input 摘要为空

    return "抱歉，处理超时，请稍后再试。"


def main() -> None:
    print("=== Logging & Tracing Agent ===\n")
    print(f"追踪日志将写入：{LOG_FILE}\n")

    queries = [
        "请问退货政策是什么？",
        "我想买 3 个 widget，一共多少钱？",
        "物流时效怎么样？",
    ]
    for q in queries:
        print(f"\n用户: {q}")
        answer = run_agent(q)
        print(f"Agent: {answer}")

    print(f"\n完整追踪日志已保存到 {LOG_FILE}")


if __name__ == "__main__":
    main()
