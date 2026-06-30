# Agent 自我反思与优化

> 让 Agent 自己找问题、自己修正。覆盖 Reflexion 模式、Self-Critique、LangChain/LangGraph 实现和实战代码。

---

## 1. 为什么需要自反思

LLM 的首次输出不一定正确：可能编造数据、遗漏步骤、误解需求。传统做法靠人工 review，但 Agent 可以自我反思——先检查自己的输出，发现问题后自我修正，显著提升准确率。

核心思想：**让 LLM 当自己的评委**。

---

## 2. Reflexion 模式原理

Reflexion 是 Shinn et al. 2023 提出的框架，核心循环：

```
┌──────────────────────────────────────────────────────┐
│                                                      │
│  用户输入 → [执行] → 输出 → [评估] → 合格?           │
│                              │          │            │
│                           不合格      合格           │
│                              │          │            │
│                              ↓          ↓           │
│                          [反思]     返回用户          │
│                              │                       │
│                              ↓                       │
│                    将反思注入上下文                 │
│                              │                       │
│                              ↓                       │
│                           [重试]                     │
│                              │                       │
│                              └────────→ 回到执行     │
│                                                      │
└──────────────────────────────────────────────────────┘
```

四个阶段：
1. **执行 (Actor)**: Agent 正常执行，产生输出
2. **评估 (Evaluator)**: 检查输出是否合格（可规则/LLM/人工）
3. **反思 (Self-Reflection)**: 分析失败原因，生成改进建议
4. **重试**: 将反思注入上下文，重新执行

---

## 3. Self-Critique 实现

Self-Critique 是最简单的自反思形式：让 LLM 生成输出后，再用另一个 prompt 让 LLM 检查自己的输出。

```python
from __future__ import annotations

import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")


def generate(prompt: str) -> str:
    """第一阶段：生成初始输出。"""
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content or ""


def self_critique(original_prompt: str, original_output: str) -> str:
    """第二阶段：让 LLM 批判自己的输出并提出改进建议。"""
    critique_prompt = f"""\
请审查以下 AI 助手的回答。回答以下几个问题：

1. 是否完全回应了用户的问题？
2. 有没有事实性错误或编造的内容？
3. 回答是否清晰、完整、有帮助？
4. 有没有遗漏的重要信息？

如果发现问题，请提供修改后的回答。

---

用户问题：
{original_prompt}

AI 回答：
{original_output}

---

请以 JSON 格式输出：
{{
  "score": 1-10,
  "issues": ["问题1", "问题2"],
  "improved_answer": "改进后的回答"
}}
"""
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": critique_prompt}],
    )
    return resp.choices[0].message.content or ""


# ── 使用 ──
question = "什么是递归？请用 Python 写一个例子"
first_answer = generate(question)
print(f"[初版] {first_answer}\n")

critique = self_critique(question, first_answer)
print(f"[反思] {critique}")
```

---

## 4. Reflexion 完整实现

与 Self-Critique 不同，Reflexion 会在重试时将反思注入上下文，形成闭环改进：

```python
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

MAX_RETRIES = 3
PASS_THRESHOLD = 7  # 1-10 评分阈值


def evaluate(output: str, task: str) -> tuple[bool, str, dict[str, Any]]:
    """评估输出质量。返回 (是否通过, 反馈, 评分详情)。"""
    eval_prompt = f"""\
评估以下 AI 助手的回答。请评分并给出反馈。

任务：{task}
回答：{output}

以 JSON 格式输出：
{{"score": 1-10, "passed": true/false, "feedback": "具体反馈"}}
"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": eval_prompt}],
    )
    raw = resp.choices[0].message.content or "{}"
    # 提取 JSON
    try:
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw)
    except json.JSONDecodeError:
        result = {"score": 5, "passed": False, "feedback": "无法解析评估结果"}

    passed = result.get("score", 0) >= PASS_THRESHOLD
    return passed, result.get("feedback", ""), result


def reflect(feedback: str, task: str) -> str:
    """基于评估反馈生成反思和改进建议。"""
    reflect_prompt = f"""\
你是 Agent 的性能优化教练。根据以下反馈，生成具体的改进建议。

任务：{task}
反馈：{feedback}

请给出 2-3 条具体可执行的改进建议，每一条包含：
- 问题是什么
- 为什么会导致评分低
- 下次应该怎么做
"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": reflect_prompt}],
    )
    return resp.choices[0].message.content or ""


def reflexion_agent(task: str) -> tuple[str, list[dict[str, Any]]]:
    """带自反思的 Agent 主循环。"""
    memory: list[dict[str, Any]] = []
    reflections: list[str] = []

    for attempt in range(1, MAX_RETRIES + 1):
        print(f"\n{'='*50}\n  第 {attempt} 次尝试\n{'='*50}")

        # 构建上下文（含历史反思）
        context = task
        if reflections:
            context = (
                f"任务：{task}\n\n"
                f"⚠️ 之前的尝试有以下问题，请避免：\n" +
                "\n".join(f"- {r}" for r in reflections)
            )

        # 执行
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": context}],
        )
        output = resp.choices[0].message.content or ""
        print(f"[执行输出]\n{output[:200]}...")

        # 评估
        passed, feedback, eval_result = evaluate(output, task)
        memory.append({
            "attempt": attempt,
            "output": output,
            "score": eval_result.get("score"),
            "passed": passed,
            "feedback": feedback,
        })
        print(f"[评估] 评分 {eval_result.get('score')}/10, 通过={passed}")
        print(f"[反馈] {feedback}")

        if passed:
            print(f"\n✅ 第 {attempt} 次尝试通过！")
            return output, memory

        # 反思
        reflection = reflect(feedback, task)
        reflections.append(reflection)
        print(f"[反思] {reflection[:150]}...")

    print(f"\n❌ {MAX_RETRIES} 次尝试后仍未达标，返回最后一次输出")
    return memory[-1]["output"], memory


# ── 使用示例 ──
if __name__ == "__main__":
    task = "用 Python 写一个快速排序算法，包含注释和时间复杂度分析"
    final, history = reflexion_agent(task)
    print(f"\n{' 最终输出 ':=^60}")
    print(final)
```

---

## 5. LangChain / LangGraph 中的自反思实现

### 5.1 LangChain: `LLMCheckerChain`

LangChain 内置了检查链，自动生成→检查→修正：

```python
from langchain_openai import ChatOpenAI
from langchain.chains import LLMCheckerChain

llm = ChatOpenAI(model="deepseek-chat")
chain = LLMCheckerChain.from_llm(llm, verbose=True)

result = chain.invoke("Python 中的 GIL 是什么？")
print(result["text"])
```

执行流程：
1. 生成初始回答
2. 生成一组"断言"（从回答中提取事实声明）
3. 逐个验证断言是否正确
4. 如果有误，修正回答

### 5.2 LangGraph: 反思循环节点

```python
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="deepseek-chat")


class ReflexionState(TypedDict):
    task: str
    output: str
    score: int
    feedback: str
    attempt: int


def execute(state: ReflexionState) -> ReflexionState:
    """Actor 节点：执行任务。"""
    resp = llm.invoke(state["task"])
    return {**state, "output": resp.content, "attempt": state.get("attempt", 0) + 1}


def evaluate(state: ReflexionState) -> ReflexionState:
    """Evaluator 节点：评分。"""
    eval_resp = llm.invoke(
        f"评分 1-10: 任务「{state['task']}」的回答「{state['output']}」。只输出数字。"
    )
    try:
        score = int(eval_resp.content.strip())
    except ValueError:
        score = 5
    return {**state, "score": score}


def should_continue(state: ReflexionState) -> str:
    """条件边：大于等于 7 分通过，否则继续。"""
    if state["score"] >= 7 or state.get("attempt", 0) >= 3:
        return "end"
    return "reflect"


def reflect(state: ReflexionState) -> ReflexionState:
    """Reflection 节点：反思。"""
    reflect_resp = llm.invoke(
        f"回答得分 {state['score']}/10。分析为什么得分低，给出改进建议。\n"
        f"任务：{state['task']}\n回答：{state['output']}"
    )
    improved_task = f"{state['task']}\n\n⚠️ 改进建议: {reflect_resp.content}"
    return {**state, "task": improved_task, "feedback": reflect_resp.content}


# 构建图
builder = StateGraph(ReflexionState)
builder.add_node("execute", execute)
builder.add_node("evaluate", evaluate)
builder.add_node("reflect", reflect)

builder.set_entry_point("execute")
builder.add_edge("execute", "evaluate")
builder.add_conditional_edges("evaluate", should_continue, {"end": END, "reflect": "reflect"})
builder.add_edge("reflect", "execute")

graph = builder.compile()

result = graph.invoke({"task": "用 Python 写一个二分查找函数，包含注释"})
print(result["output"])
```

---

## 6. 实践建议

1. **评分标准明确化**: 用具体标准替代模糊的"好不好"——事实准确、格式规范、步骤完整
2. **控制重试次数**: 一般 3 次足够，过多重试可能导致回答退化
3. **反思粒度**: 不一定每次都全文反思，可以只针对特定字段（如代码的正确性）
4. **成本控制**: 每次反思消耗额外 token（约 1.5-3x），需权衡精度 vs 成本
5. **组合使用**: Reflexion + RAG（检索相关知识辅助评估）+ Human-in-the-Loop（关键决策由人审核）
6. **记录反思日志**: 将每次反思持久化，分析常见错误模式，针对性地优化 system prompt
