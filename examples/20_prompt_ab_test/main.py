from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ── Prompt 变体定义 ────────────────────────────────────────────────
PROMPTS: dict[str, str] = {
    "concise": (
        "你是一个客服助手。用中文回复。"
        "可用工具：get_order_status（查订单）、search_policy（查政策）。"
        "回答要简洁，不超过3句话。"
    ),
    "detailed": (
        "你是一个专业的电商客服 Agent『小助』。\n"
        "## 职责\n"
        "- 帮助用户查询订单状态、物流信息\n"
        "- 解答退货、换货、保修等政策问题\n"
        "- 对不确定的问题礼貌引导用户提供更多信息\n"
        "## 规则\n"
        "- 用中文回复，语气友好耐心\n"
        "- 必须调用工具获取真实数据，不得编造\n"
        "- 信息不足时追问而非猜测\n"
        "- 回答尽量详细完整，包含步骤和建议\n"
        "## 可用工具\n"
        "- get_order_status: 输入订单号，返回状态/物流/预计送达\n"
        "- search_policy: 输入关键词，返回相关政策内容"
    ),
    "roleplay": (
        "你是『小助手』，一个活泼可爱的客服小精灵 🧚。\n"
        "你生活在电商世界里，帮助用户解决问题。\n"
        "## 性格\n"
        "- 热情开朗，喜欢用 emoji\n"
        "- 用『亲』称呼用户\n"
        "- 像朋友聊天一样自然\n"
        "## 能力\n"
        "- 可以帮用户查订单（get_order_status）\n"
        "- 可以帮用户查政策（search_policy）\n"
        "## 注意\n"
        "- 即使查到不好的结果（如订单不存在），也要用温暖的方式表达"
    ),
}

# ── 测试问题 ───────────────────────────────────────────────────────
TEST_QUESTIONS: list[str] = [
    "帮我查一下订单 A10086 的状态",
    "订单 B20001 怎么样了？",
    "退货政策是什么？",
    "我的订单号是 A10086，帮我看看物流",
    "查订单 X99999",
    "hello",
    "帮我看一下",
    "保修政策是怎样的？",
    "A10086 什么时候到货？",
    "如果收到的商品有质量问题怎么办？",
]

# ── 模拟工具 ──────────────────────────────────────────────────────
def get_order_status(order_id: str) -> dict[str, Any]:
    fake_orders = {
        "A10086": {"status": "shipped", "carrier": "DHL", "eta": "2026-06-10"},
        "B20001": {"status": "paid", "carrier": None, "eta": None},
    }
    order = fake_orders.get(order_id)
    if not order:
        return {"ok": False, "data": None, "error": "订单不存在"}
    return {"ok": True, "data": order, "error": None}


def search_policy(keyword: str) -> dict[str, Any]:
    policies = {
        "退货": "30天内可退货，需保持原包装和发票。跨境商品不支持退货。",
        "保修": "电子产品保修1年，配件3个月。人为损坏不在保修范围。",
        "物流": "一线城市1-2天，二三线城市3-5天。",
        "质量": "收到商品7天内发现质量问题可申请退换货，需提供照片凭证。",
    }
    for key, value in policies.items():
        if key in keyword:
            return {"ok": True, "data": {"keyword": keyword, "result": value}, "error": None}
    return {
        "ok": True,
        "data": {"keyword": keyword, "result": f"未找到关于「{keyword}」的政策，建议联系人工客服。"},
        "error": None,
    }


LOCAL_TOOLS = {"get_order_status": get_order_status, "search_policy": search_policy}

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
            "name": "search_policy",
            "description": "搜索政策/FAQ",
            "parameters": {
                "type": "object",
                "properties": {"keyword": {"type": "string", "description": "搜索关键词"}},
                "required": ["keyword"],
            },
        },
    },
]


# ── 单次运行结果 ──────────────────────────────────────────────────
@dataclass
class RunResult:
    variant: str
    question: str
    answer: str
    answer_length: int
    tool_calls_count: int
    tool_names: list[str]
    elapsed_seconds: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


# ── Agent 运行器（带耗时和 token 统计） ────────────────────────────
def run_agent(system_prompt: str, user_input: str) -> RunResult:
    client = OpenAI(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_input},
    ]

    tool_calls_count = 0
    tool_names: list[str] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0
    start_time = time.perf_counter()

    for _step in range(3):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        usage = response.usage
        if usage:
            total_prompt_tokens += usage.prompt_tokens or 0
            total_completion_tokens += usage.completion_tokens or 0
            total_tokens += usage.total_tokens or 0

        message = response.choices[0].message

        if not message.tool_calls:
            elapsed = time.perf_counter() - start_time
            return RunResult(
                variant="",
                question=user_input,
                answer=message.content or "",
                answer_length=len(message.content or ""),
                tool_calls_count=tool_calls_count,
                tool_names=tool_names,
                elapsed_seconds=round(elapsed, 3),
                prompt_tokens=total_prompt_tokens,
                completion_tokens=total_completion_tokens,
                total_tokens=total_tokens,
            )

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
            tool_calls_count += 1
            tool_names.append(tc.function.name)
            params = json.loads(tc.function.arguments)
            result = LOCAL_TOOLS[tc.function.name](**params)
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    # 最后一步强制获取文本回复
    final = client.chat.completions.create(model=model, messages=messages)
    if final.usage:
        total_prompt_tokens += final.usage.prompt_tokens or 0
        total_completion_tokens += final.usage.completion_tokens or 0
        total_tokens += final.usage.total_tokens or 0

    elapsed = time.perf_counter() - start_time
    return RunResult(
        variant="",
        question=user_input,
        answer=final.choices[0].message.content or "",
        answer_length=len(final.choices[0].message.content or ""),
        tool_calls_count=tool_calls_count,
        tool_names=tool_names,
        elapsed_seconds=round(elapsed, 3),
        prompt_tokens=total_prompt_tokens,
        completion_tokens=total_completion_tokens,
        total_tokens=total_tokens,
    )


# ── 聚合统计 ──────────────────────────────────────────────────────
@dataclass
class VariantStats:
    name: str
    avg_answer_length: float
    avg_tool_calls: float
    avg_elapsed: float
    avg_total_tokens: float
    total_cost_estimate: float  # 按 DeepSeek 价格粗略估算
    results: list[RunResult]


# ── 报告生成 ───────────────────────────────────────────────────────
def print_table(stats_list: list[VariantStats]) -> None:
    """打印终端对比表格。"""
    header = f"{'指标':<20} | " + " | ".join(f"{s.name:<20}" for s in stats_list)
    sep = "-" * len(header)
    print(f"\n{' Prompt A/B Test 对比报告 ':=^80}")
    print()
    print(header)
    print(sep)

    rows = [
        ("平均答案长度(字符)", [f"{s.avg_answer_length:,.0f}" for s in stats_list]),
        ("平均工具调用次数", [f"{s.avg_tool_calls:.2f}" for s in stats_list]),
        ("平均耗时(秒)", [f"{s.avg_elapsed:.3f}" for s in stats_list]),
        ("平均 Token 消耗", [f"{s.avg_total_tokens:,.0f}" for s in stats_list]),
        (
            "估算成本(USD/10问)",
            [f"${s.total_cost_estimate:.6f}" for s in stats_list],
        ),
    ]
    for label, values in rows:
        print(f"{label:<20} | " + " | ".join(f"{v:<20}" for v in values))

    print(sep)
    print()
    # 快速结论
    best_by_speed = min(stats_list, key=lambda s: s.avg_elapsed)
    best_by_token = min(stats_list, key=lambda s: s.avg_total_tokens)
    best_by_cost = min(stats_list, key=lambda s: s.total_cost_estimate)
    print(f"🏆 最快：{best_by_speed.name} ({best_by_speed.avg_elapsed:.3f}s)")
    print(f"🏆 最省 Token：{best_by_token.name} ({best_by_token.avg_total_tokens:,.0f} tokens)")
    print(f"🏆 最省钱：{best_by_cost.name} (${best_by_cost.total_cost_estimate:.6f})")
    print()


def to_json(stats_list: list[VariantStats]) -> dict[str, Any]:
    """导出为 JSON 结构。"""
    return {
        "test_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        "total_questions": len(TEST_QUESTIONS),
        "variants": {
            s.name: {
                "avg_answer_length": round(s.avg_answer_length, 1),
                "avg_tool_calls": round(s.avg_tool_calls, 2),
                "avg_elapsed_seconds": round(s.avg_elapsed, 3),
                "avg_total_tokens": round(s.avg_total_tokens, 1),
                "total_cost_estimate_usd": round(s.total_cost_estimate, 6),
                "details": [
                    {
                        "question": r.question,
                        "answer_len": r.answer_length,
                        "tool_calls": r.tool_calls_count,
                        "tools": r.tool_names,
                        "elapsed": r.elapsed_seconds,
                        "tokens": r.total_tokens,
                    }
                    for r in s.results
                ],
            }
            for s in stats_list
        },
    }


# ── 主流程 ────────────────────────────────────────────────────────
def main() -> None:
    print("=== Prompt A/B Test ===\n")
    print(f"变体数量：{len(PROMPTS)}（{', '.join(PROMPTS.keys())}）")
    print(f"测试问题数量：{len(TEST_QUESTIONS)}")
    total_runs = len(PROMPTS) * len(TEST_QUESTIONS)
    print(f"总计运行次数：{total_runs}\n")

    all_stats: list[VariantStats] = []

    for variant_name, system_prompt in PROMPTS.items():
        print(f"{'='*60}")
        print(f"  测试变体：{variant_name}")
        print(f"{'='*60}")

        results: list[RunResult] = []
        for i, question in enumerate(TEST_QUESTIONS, 1):
            print(f"  [{i}/{len(TEST_QUESTIONS)}] {question[:60]}...")
            result = run_agent(system_prompt, question)
            result.variant = variant_name
            results.append(result)
            print(
                f"      → 答案 {result.answer_length} 字符 | "
                f"工具调用 {result.tool_calls_count} 次 | "
                f"耗时 {result.elapsed_seconds:.3f}s | "
                f"Token {result.total_tokens}"
            )
            if i < len(TEST_QUESTIONS):
                time.sleep(0.3)

        stats = VariantStats(
            name=variant_name,
            avg_answer_length=sum(r.answer_length for r in results) / len(results),
            avg_tool_calls=sum(r.tool_calls_count for r in results) / len(results),
            avg_elapsed=sum(r.elapsed_seconds for r in results) / len(results),
            avg_total_tokens=sum(r.total_tokens for r in results) / len(results),
            # DeepSeek 价格：输入 $0.27/1M tokens, 输出 $1.10/1M tokens（估计值）
            total_cost_estimate=sum(
                (r.prompt_tokens * 0.27 + r.completion_tokens * 1.10) / 1_000_000
                for r in results
            ),
            results=results,
        )
        all_stats.append(stats)
        print()

    # 终端表格
    print_table(all_stats)

    # JSON 报告
    json_path = os.path.join(os.path.dirname(__file__), "ab_test_report.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(to_json(all_stats), f, ensure_ascii=False, indent=2)
    print(f"JSON 报告已保存：{json_path}")
    print(f"\n{' 完成 ':=^80}")


if __name__ == "__main__":
    main()
