from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
MAX_REVISION_ROUNDS = 3
TEMPERATURE = 0.7


@dataclass
class AgentResult:
    role: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


# ── System Prompts ──────────────────────────────────────────────

RESEARCHER_PROMPT = """你是资深研究员（Researcher），对主题进行深入调研。
要求：
1. 拆解核心概念、背景与现状
2. 识别目标用户及其需求和痛点
3. 列举相关方法论、工具或行业最佳实践
4. 指出潜在风险、挑战和边界条件
输出结构化调研报告，使用标题和条目组织，直接输出不要问候语。"""

WRITER_PROMPT = """你是专业撰稿人（Writer），基于调研报告撰写面向读者的内容。
要求：
1. 严格基于调研内容，不得编造信息
2. 结构完整：引言 → 主体（至少3个分点）→ 总结
3. 语言流畅专业但易懂，适当使用实例
如果是修订请求（含审校意见）：逐条针对性修改，只输出修改后的完整稿件。
直接输出稿件全文，不要前置说明。"""

REVIEWER_PROMPT = """你是严格审校员（Reviewer），审校稿件质量。
维度：完整性、逻辑性、准确性、实用性、风险意识。
严格输出 JSON（不要额外文本）：
{"passed": bool, "score": int(0-10), "issues": ["问题"], "suggestions": ["建议"], "summary": "总结"}
passed=false 时 issues 和 suggestions 不能为空；建议具体可操作。"""

SUPERVISOR_PROMPT = """你是项目主管（Supervisor），合并各阶段产出为最终文档。
合并结构：
1. **文档摘要** — 2-3句概括
2. **调研发现** — 3-5条核心洞察
3. **正文内容** — 使用最终稿件（可轻微润色）
4. **关键建议与注意事项** — 3-5条可执行建议
直接输出完整文档，语言精炼专业。"""


# ── LLM Call ────────────────────────────────────────────────────

def call_llm(
    system_prompt: str, user_message: str,
    temperature: float = TEMPERATURE, max_tokens: int = 4096,
) -> str:
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=temperature, max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""
    except Exception as e:
        print(f"[LLM 错误] {e}")
        return f"(调用失败: {e})"


# ── Agent Classes ───────────────────────────────────────────────

class ResearchAgent:
    role = "researcher"

    def run(self, topic: str) -> AgentResult:
        print(f"\n{'─'*50}\n[{self.role}] 🔍 调研: {topic}")
        content = call_llm(RESEARCHER_PROMPT, f"请调研以下主题：\n\n{topic}")
        print(f"[{self.role}] ✅ 完成 ({len(content)} 字符)")
        return AgentResult(role=self.role, content=content)


class WriterAgent:
    role = "writer"

    def run(
        self, research: AgentResult, feedback: str | None = None,
    ) -> AgentResult:
        tag = "修订" if feedback else "初稿"
        print(f"\n[{self.role}] ✏️ 撰写{tag}...")
        if feedback:
            prompt = (
                f"原始调研：\n\n{research.content}\n\n"
                f"审校意见（请逐条处理）：\n{feedback}\n\n"
                f"输出修改后的完整稿件。"
            )
        else:
            prompt = f"请根据以下调研报告撰写稿件：\n\n{research.content}"
        content = call_llm(WRITER_PROMPT, prompt)
        print(f"[{self.role}] ✅ 完成 ({len(content)} 字符)")
        return AgentResult(role=self.role, content=content)


class ReviewerAgent:
    role = "reviewer"

    def run(
        self, draft: AgentResult, research: AgentResult,
    ) -> dict[str, Any]:
        print(f"\n[{self.role}] 🔎 审校中...")
        prompt = (
            f"参考调研：\n\n{research.content}\n\n"
            f"待审稿件：\n\n{draft.content}"
        )
        raw = call_llm(REVIEWER_PROMPT, prompt, temperature=0.3)
        try:
            raw_clean = raw.strip()
            if raw_clean.startswith("```"):
                lines = raw_clean.split("\n")
                raw_clean = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            result: dict[str, Any] = json.loads(raw_clean)
            if not isinstance(result, dict):
                raise ValueError
            result.setdefault("passed", True)
            result.setdefault("issues", [])
            result.setdefault("suggestions", [])
            result.setdefault("score", 7)
            result.setdefault("summary", "审校完成")
        except (json.JSONDecodeError, ValueError):
            result = {"passed": True, "score": 7, "issues": [],
                       "suggestions": [], "summary": raw[:200] if raw else ""}
        status = "✅ 通过" if result["passed"] else "❌ 需修改"
        print(f"[{self.role}] 评分 {result['score']}/10 {status}")
        for issue in result.get("issues", []):
            print(f"  ⚡ {issue}")
        return result


class Supervisor:
    def __init__(self) -> None:
        self.researcher = ResearchAgent()
        self.writer = WriterAgent()
        self.reviewer = ReviewerAgent()

    def run(self, topic: str) -> dict[str, Any]:
        print(f"\n{'='*50}\n🎯 Supervisor 启动 | 主题: {topic}"
              f"\n   模型: {MODEL} | 最大修订: {MAX_REVISION_ROUNDS} 轮\n{'='*50}")

        # Phase 1: Research
        print("\n📋 Phase 1/3: 调研")
        research = self.researcher.run(topic)
        if not research.content.strip():
            return {"ok": False, "data": None, "error": "调研返回空内容"}

        # Phase 2: Write + Review loop
        print("\n📝 Phase 2/3: 撰写与审校")
        draft = self.writer.run(research)
        review = self.reviewer.run(draft, research)
        rev_count = 0
        while not review.get("passed") and rev_count < MAX_REVISION_ROUNDS:
            rev_count += 1
            print(f"\n  🔄 修订 {rev_count}/{MAX_REVISION_ROUNDS}")
            feedback = (
                f"问题：{'；'.join(review.get('issues', ['未指定']))}\n"
                f"建议：{'；'.join(review.get('suggestions', ['未指定']))}"
            )
            draft = self.writer.run(research, feedback=feedback)
            review = self.reviewer.run(draft, research)
        if not review.get("passed"):
            print(f"\n⚠️ 已达最大修订轮次，使用当前版本")

        # Phase 3: Merge
        print("\n📦 Phase 3/3: 合并输出")
        merge_prompt = (
            f"主题：{topic}\n\n"
            f"=== 调研报告 ===\n{research.content}\n\n"
            f"=== 最终稿件 ===\n{draft.content}\n\n"
            f"=== 审校状态 ===\n"
            f"通过: {'是' if review.get('passed') else '否'} | "
            f"评分: {review.get('score', '?')}/10 | "
            f"修订: {rev_count} 轮\n"
            f"总结: {review.get('summary', 'N/A')}"
        )
        final = call_llm(SUPERVISOR_PROMPT, merge_prompt)
        print(f"[Supervisor] ✅ 交付物完成 ({len(final)} 字符)")

        return {
            "ok": True,
            "data": {
                "topic": topic, "research": research.content,
                "draft": draft.content, "review": review,
                "revision_rounds": rev_count, "final_output": final,
            },
            "error": None,
        }


# ── Main ────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 50)
    print("  🤖 多 Agent 协同 | Researcher → Writer → Reviewer → Supervisor")
    print("=" * 50)
    topic = input("\n任务主题（回车使用默认）：").strip()
    if not topic:
        topic = "如何构建一个高效可靠的 AI Agent 系统"
        print(f"默认主题：{topic}")
    print("\n启动协同流程（约需 1-2 分钟）...")

    result = Supervisor().run(topic)
    if not result["ok"]:
        print(f"\n❌ 失败: {result['error']}")
        return
    data = result["data"]

    print(f"\n{'='*50}\n  📄 最终交付物\n{'='*50}")
    print(data["final_output"])

    print(f"\n{'='*50}\n  📊 统计\n{'='*50}")
    print(f"  修订轮次: {data['revision_rounds']}")
    print(f"  审校评分: {data['review'].get('score', '?')}/10")
    print(f"  调研/稿件/最终: {len(data['research'])}/{len(data['draft'])}/"
          f"{len(data['final_output'])} 字符")


if __name__ == "__main__":
    main()
