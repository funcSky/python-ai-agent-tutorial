from __future__ import annotations

import json
import os
from enum import Enum
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")


# ── Pydantic 分类模型 ───────────────────────────────────────────
class Category(str, Enum):
    CONSULT = "咨询"
    COMPLAINT = "投诉"
    AFTERSALES = "售后"
    CHITCHAT = "闲聊"


class ClassificationResult(BaseModel):
    category: Category = Field(description="用户消息的分类")
    confidence: float = Field(
        ge=0.0, le=1.0, description="分类置信度，0-1 之间"
    )
    keywords: list[str] = Field(description="触发分类的关键词")
    summary: str = Field(description="用户意图的一句话摘要")


# ── 结构化输出函数 ──────────────────────────────────────────────
SYSTEM_PROMPT = """你是一个文本分类器。分析用户消息，将其分类为以下四类之一：
- 咨询：用户询问产品功能、价格、使用方法等信息
- 投诉：用户表达不满、抱怨产品质量或服务
- 售后：用户需要退换货、维修、发票等售后操作
- 闲聊：问候、无关话题、非业务对话

请严格输出 JSON，包含 category、confidence、keywords、summary 字段。"""


def classify_message(user_input: str) -> ClassificationResult:
    """使用 JSON mode 进行结构化分类。"""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    raw = response.choices[0].message.content or "{}"
    data = json.loads(raw)

    # 标准化 category 枚举值
    cat_map = {
        "咨询": Category.CONSULT,
        "投诉": Category.COMPLAINT,
        "售后": Category.AFTERSALES,
        "闲聊": Category.CHITCHAT,
    }
    category = cat_map.get(data.get("category", ""), Category.CONSULT)
    return ClassificationResult(
        category=category,
        confidence=min(max(float(data.get("confidence", 0.8)), 0), 1),
        keywords=data.get("keywords", []),
        summary=data.get("summary", ""),
    )


# ── 实际应用：路由分发 ──────────────────────────────────────────
def route_by_category(result: ClassificationResult) -> str:
    """根据分类结果进行路由。"""
    routing: dict[Category, str] = {
        Category.CONSULT: "已转接至产品咨询专员，请稍候。",
        Category.COMPLAINT: "已转接至投诉处理专员，我们将尽快联系您。",
        Category.AFTERSALES: "已转接至售后服务专员，请提供订单号。",
        Category.CHITCHAT: "您好！有什么可以帮您的吗？",
    }
    return routing[result.category]


def main() -> None:
    print("=== 结构化输出：文本分类器 ===\n")
    samples = [
        "这个产品怎么用？有什么功能？",
        "你们的客服态度太差了，我要投诉！",
        "我买的商品坏了，想申请退货。",
        "今天天气真好，你吃饭了吗？",
    ]
    print("内置测试用例：")
    for i, msg in enumerate(samples, 1):
        print(f"\n--- 测试 {i} ---")
        print(f"输入：{msg}")
        result = classify_message(msg)
        print(f"分类：{result.category.value}")
        print(f"置信度：{result.confidence:.2f}")
        print(f"关键词：{', '.join(result.keywords)}")
        print(f"摘要：{result.summary}")
        print(f"路由：{route_by_category(result)}")

    print("\n" + "=" * 50)
    print("也可以输入自定义消息（输入 exit 退出）：")
    while True:
        try:
            user_input = input("> ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue
            result = classify_message(user_input)
            print(f"  → {result.category.value} (置信度 {result.confidence:.2f})")
            print(f"  → {route_by_category(result)}")
        except (KeyboardInterrupt, EOFError):
            break


if __name__ == "__main__":
    main()
