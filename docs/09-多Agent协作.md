# 多 Agent 协作

多 Agent 不是把多个模型随便连在一起，而是把任务拆给不同角色，并设计清晰的交接协议。

## 文件位置

```text
examples/06_multi_agent/main.py
```

## 常见模式

### Supervisor 模式

一个主管 Agent 分配任务，多个专家 Agent 执行任务。主管负责合并结果。

### Debate 模式

多个 Agent 提出不同观点，再由裁判 Agent 选择或综合。

### Pipeline 模式

任务按固定顺序流转，例如研究、写作、审校、发布。

### Swarm 模式

多个 Agent 根据上下文动态移交任务。灵活但更难调试。

## 什么时候需要多 Agent

适合多 Agent 的情况：

- 任务天然有多个角色。
- 每个角色需要不同工具。
- 每个角色有不同约束。
- 需要交叉检查。

不适合多 Agent 的情况：

- 单个 prompt 就能完成。
- 任务流程很短。
- 只是为了看起来高级。

## 设计原则

- 每个 Agent 有清晰职责。
- Agent 之间传结构化数据。
- 设置最大轮数。
- 记录每次交接。
- 最终由一个明确节点负责输出。

多 Agent 最大的问题是复杂度。只有当收益超过调试成本时才值得使用。

## 协作协议

多 Agent 系统最重要的不是“有几个 Agent”，而是它们如何交换信息。建议定义统一消息结构：

```json
{
  "sender": "research_agent",
  "receiver": "writer_agent",
  "task_id": "task-001",
  "content": "检索摘要",
  "evidence": ["doc-1", "doc-2"],
  "confidence": 0.82
}
```

消息至少应该包含来源、目标、任务 ID、内容、依据和置信度。否则很难追踪错误从哪个 Agent 传递出来。

## Supervisor 与 Router

`Supervisor` 负责分配任务、检查结果和决定是否继续。`Router` 负责根据输入选择下一个 Agent。

常见流程：

```text
user -> supervisor -> researcher -> analyst -> writer -> reviewer -> final
```

不要让所有 Agent 互相自由聊天。自由通信很容易造成重复工作、循环争论和责任不清。

## 冲突处理

多个 Agent 给出不同结论时，需要规则：

- 以外部工具结果为准，而不是以自信语气为准。
- 要求 Agent 提供引用和证据。
- 让 reviewer 检查矛盾点。
- 冲突无法解决时返回“不确定”，或请求人工判断。

不要用“投票”解决所有问题。多个 Agent 可能因为相同上下文错误而一起错。

## 成本与延迟

多 Agent 会显著增加：

- 模型调用次数。
- token 成本。
- 工具调用次数。
- 日志和状态复杂度。
- 调试难度。

只有当任务确实能分解成不同专业角色，或者需要独立检查与互相制衡时，多 Agent 才值得使用。

## 反模式

- 为了显得高级而拆很多 Agent。
- 多个 Agent 使用同一套 prompt，只是名字不同。
- 没有统一状态和任务 ID。
- 没有最终审核者。
- 没有最大轮次。
- 让 Agent 直接互相转发大段上下文。

多数项目应该先做好单 Agent，再把明确可拆分的职责独立出去。

## 跟着做：Supervisor 模式实战

Supervisor 模式是最常见的多 Agent 协作模式。一个 Supervisor Agent 负责分配任务给专家 Agent，然后合并结果。下面用 LangGraph 实现一个完整的 Supervisor 模式示例。

### 环境准备

```bash
pip install langgraph langchain-openai python-dotenv
```

### 完整代码

```python
"""supervisor_demo.py —— Supervisor 模式多 Agent 协作"""
import os
from typing import TypedDict, Literal
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

load_dotenv()

# ========== 1. 状态定义 ==========
class MultiAgentState(TypedDict):
    question: str           # 用户问题
    research_result: str    # 研究员结果
    analysis_result: str    # 分析师结果
    final_answer: str       # 最终答案
    next_agent: str         # Supervisor 决策

# ========== 2. 创建模型 ==========
llm = ChatOpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0.1,
)

# ========== 3. 专家 Agent 函数 ==========
def researcher_node(state: MultiAgentState) -> dict:
    """研究员：检索和收集信息"""
    print("[researcher] 正在收集信息...")
    resp = llm.invoke([
        ("system", "你是信息研究员。收集回答用户问题所需的关键信息和数据。"
                   "输出 3 个要点，标注信息来源类型（公开数据/内部知识/推测）。"),
        ("human", state["question"]),
    ])
    result = resp.content.strip()
    print(f"[researcher] 收集完成 ({len(result)} 字符)")
    return {"research_result": result}

def analyst_node(state: MultiAgentState) -> dict:
    """分析师：基于研究结果做分析"""
    print("[analyst] 正在分析...")
    resp = llm.invoke([
        ("system", "你是数据分析师。根据研究员提供的信息进行分析，给出有洞察力的结论。"
                   "如果研究员未提供信息，请说明需要哪些额外数据。"),
        ("human", f"问题: {state['question']}\n\n研究结果: {state.get('research_result', '暂无')}"),
    ])
    result = resp.content.strip()
    print(f"[analyst] 分析完成 ({len(result)} 字符)")
    return {"analysis_result": result}

def writer_node(state: MultiAgentState) -> dict:
    """写手：综合所有信息给出最终答案"""
    print("[writer] 正在撰写最终答案...")
    resp = llm.invoke([
        ("system", "你是资深技术写手。综合研究员和分析师的结果，为用户写一份清晰、结构化的最终答案。"
                   "包含：背景、关键发现、建议。用 Markdown 格式输出。"),
        ("human", (
            f"问题: {state['question']}\n\n"
            f"研究结果: {state.get('research_result', '暂无')}\n\n"
            f"分析结论: {state.get('analysis_result', '暂无')}"
        )),
    ])
    result = resp.content.strip()
    print(f"[writer] 撰写完成 ({len(result)} 字符)")
    return {"final_answer": result}

# ========== 4. Supervisor ==========
def supervisor_node(state: MultiAgentState) -> dict:
    """监督者：决定调用哪个 Agent"""
    print("[supervisor] 决策中...")

    # 决定下一个 Agent 的简单逻辑
    if not state.get("research_result"):
        next_agent = "researcher"
    elif not state.get("analysis_result"):
        next_agent = "analyst"
    elif not state.get("final_answer"):
        next_agent = "writer"
    else:
        next_agent = "finish"

    print(f"[supervisor] 决定: {next_agent}")
    return {"next_agent": next_agent}

# ========== 5. 路由函数 ==========
def route_next(state: MultiAgentState) -> str:
    """根据 supervisor 决定路由到下一个节点"""
    return state["next_agent"]

# ========== 6. 构建图 ==========
def build_supervisor_graph():
    builder = StateGraph(MultiAgentState)

    builder.add_node("supervisor", supervisor_node)
    builder.add_node("researcher", researcher_node)
    builder.add_node("analyst", analyst_node)
    builder.add_node("writer", writer_node)

    builder.set_entry_point("supervisor")

    # Supervisor 决定路由
    builder.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "researcher": "researcher",
            "analyst": "analyst",
            "writer": "writer",
            "finish": END,
        }
    )

    # 每个专家完成后回到 supervisor
    builder.add_edge("researcher", "supervisor")
    builder.add_edge("analyst", "supervisor")
    builder.add_edge("writer", "supervisor")

    return builder.compile()

# ========== 7. 运行 ==========
if __name__ == "__main__":
    graph = build_supervisor_graph()

    print("=== Supervisor 多 Agent 协作演示 ===\n")

    questions = [
        "2026年AI Agent在金融行业的应用前景如何？",
        "Python异步编程对Agent性能的影响有哪些？",
    ]

    for q in questions:
        print(f"\n{'=' * 60}")
        print(f"用户问题: {q}")
        print(f"{'=' * 60}")
        result = graph.invoke({"question": q})
        print(f"\n最终答案:\n{result['final_answer']}\n")
```

### 运行结果预期

```text
=== Supervisor 多 Agent 协作演示 ===

用户问题: 2026年AI Agent在金融行业的应用前景如何？
[supervisor] 决策中...
[supervisor] 决定: researcher
[researcher] 正在收集信息...
[researcher] 收集完成 (XXX 字符)
[supervisor] 决策中...
[supervisor] 决定: analyst
[analyst] 正在分析...
[analyst] 分析完成 (XXX 字符)
[supervisor] 决策中...
[supervisor] 决定: writer
[writer] 正在撰写最终答案...
[writer] 撰写完成 (XXX 字符)
[supervisor] 决策中...
[supervisor] 决定: finish

最终答案:
（包含背景、关键发现、建议的完整 Markdown 回答）
```

### Supervisor 模式要点

| 要点 | 说明 |
|------|------|
| Supervisor 职责 | 只负责调度，不参与具体任务执行 |
| 状态传递 | 所有专家共享同一个 State，按字段读写 |
| 循环控制 | 在 Supervisor 中设置最大轮次，防止死循环 |
| 降级策略 | 某个专家连续失败 2 次，跳过它直接进入下一个环节 |

## Pipeline 模式实战

Pipeline 模式将任务按固定顺序流转，没有 Supervisor 做动态决策。适合流程固定的场景，如：研究 → 写作 → 审校 → 发布。

```python
"""pipeline_demo.py —— Pipeline 模式多 Agent 协作"""
import os
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

load_dotenv()

# ========== 状态 ==========
class PipelineState(TypedDict):
    topic: str
    draft: str
    reviewed_draft: str
    final: str
    error: str

llm = ChatOpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0.3,
)

# ========== 节点 ==========
def writer_node(state: PipelineState) -> dict:
    """写作 Agent：根据主题生成初稿"""
    print("[writer] 生成初稿...")
    resp = llm.invoke([
        ("system", "你是一个技术博主。根据给定主题写一篇 300 字左右的短文，包含观点和论据。"),
        ("human", state["topic"]),
    ])
    return {"draft": resp.content.strip()}

def reviewer_node(state: PipelineState) -> dict:
    """审校 Agent：检查文章质量和事实"""
    print("[reviewer] 审校中...")
    resp = llm.invoke([
        ("system", (
            "你是资深编辑。审校文章，检查以下几点：\n"
            "1. 事实是否准确\n"
            "2. 逻辑是否通顺\n"
            "3. 语句是否流畅\n"
            "输出修改后的版本，在修改处用 [*旧文本 → 新文本] 标注变更。"
        )),
        ("human", state["draft"]),
    ])
    return {"reviewed_draft": resp.content.strip()}

def publisher_node(state: PipelineState) -> dict:
    """发布 Agent：最终格式化并发布"""
    print("[publisher] 格式化并发布...")
    source = state.get("reviewed_draft") or state.get("draft")
    final = (
        f"# {state['topic']}\n\n"
        f"{source}\n\n"
        f"---\n*发布于 2026-06-03 | 经由 AI Pipeline 自动生成*"
    )
    return {"final": final}

def error_handler(state: PipelineState) -> dict:
    """错误处理"""
    return {"final": f"流水线中止: {state.get('error', '未知错误')}"}

# ========== 构建图 ==========
def build_pipeline():
    builder = StateGraph(PipelineState)

    builder.add_node("writer", writer_node)
    builder.add_node("reviewer", reviewer_node)
    builder.add_node("publisher", publisher_node)
    builder.add_node("error_handler", error_handler)

    builder.set_entry_point("writer")

    # 线性流转：无 Supervisor，顺序执行
    builder.add_conditional_edges(
        "writer",
        lambda s: "reviewer" if not s.get("error") else "error_handler",
        {"reviewer": "reviewer", "error_handler": "error_handler"},
    )
    builder.add_conditional_edges(
        "reviewer",
        lambda s: "publisher" if not s.get("error") else "error_handler",
        {"publisher": "publisher", "error_handler": "error_handler"},
    )
    builder.add_edge("publisher", END)
    builder.add_edge("error_handler", END)

    return builder.compile()

# ========== 运行 ==========
if __name__ == "__main__":
    graph = build_pipeline()

    topics = [
        "AI Agent 的幻觉问题与缓解策略",
        "为什么 Python 是 Agent 开发的首选语言",
    ]

    for topic in topics:
        print(f"\n{'=' * 60}")
        print(f"Pipeline 处理: {topic}")
        print(f"{'=' * 60}")
        result = graph.invoke({"topic": topic})
        print(f"\n流水线输出:\n{result['final'][:500]}...\n")
```

### Supervisor vs Pipeline 对比

| 维度 | Supervisor 模式 | Pipeline 模式 |
|------|----------------|---------------|
| 流程控制 | 动态决策，Supervisor 根据中间结果选择下一步 | 固定顺序，节点 A → B → C |
| 灵活度 | 高，可跳过、重试、降级 | 低，按死顺序走 |
| 复杂度 | 高，需要设计 Supervisor 决策逻辑 | 低，几乎只有 `add_edge` |
| 适用场景 | 任务不确定，需要动态分配专家 | 流程固定的"流水线"任务 |
| 调试难度 | 高，需追踪 Supervisor 每次决策 | 低，线性流转易于追踪 |

## 多 Agent 调试技巧

多 Agent 系统最头疼的是责任归属——答案出错了，到底是哪个 Agent 的问题？以下是实战中验证有效的调试方法。

### 技巧 1：给每个 Agent 的消息打上来源标签

```python
def agent_with_log(name: str, prompt: str, state: dict) -> str:
    """统一 Agent 调用入口，自动记录输入输出"""
    import time
    start = time.time()
    try:
        response = llm.invoke([("system", prompt), ("human", state.get("question", ""))])
        elapsed = time.time() - start
        print(f"[{name}] ✅ 完成 ({elapsed:.1f}s, {len(response.content)} 字符)")
        return response.content.strip()
    except Exception as e:
        elapsed = time.time() - start
        print(f"[{name}] ❌ 失败 ({elapsed:.1f}s): {e}")
        raise
```

### 技巧 2：在 State 中保存每步的中间产物

```python
# 好的做法：每步都有独立字段
class DebuggableState(TypedDict):
    question: str
    step1_research: str      # ← 研究员专属
    step2_analysis: str       # ← 分析师专属
    step3_draft: str          # ← 写手专属
    step4_final: str          # ← 最终结果
    # 每个 Agent 只写自己的字段，不回写别人的

# 坏的做法：所有 Agent 都写同一个字段
class BadState(TypedDict):
    output: str  # ← 研究员、分析师、写手都写这个，无法追溯
```

### 技巧 3：给 Supervisor 加决策日志

```python
def supervisor_with_log(state: dict) -> dict:
    decisions = []

    if not state.get("research_result"):
        decisions.append("researcher")
    elif not state.get("analysis_result"):
        decisions.append("analyst")
    elif not state.get("final_answer"):
        decisions.append("writer")
    else:
        decisions.append("finish")

    next_agent = decisions[0]

    # 关键：记录决策依据
    log_entry = {
        "ts": time.time(),
        "current_state": {
            k: bool(v) for k, v in state.items() if k.endswith("_result")
        },
        "decision": next_agent,
        "reason": {
            "researcher": "缺少研究结果",
            "analyst": "缺少分析结果",
            "writer": "缺少最终答案",
            "finish": "所有步骤完成",
        }.get(next_agent, "未知"),
    }
    print(f"[supervisor] 📋 {log_entry}")
    return {"next_agent": next_agent}
```

### 技巧 4：用确定性输入做回归测试

```python
# 为每个 Agent 准备固定输入，验证输出稳定性
REGRESSION_TESTS = {
    "researcher": [
        ("2026年AI趋势", ["大模型", "Agent", "多模态"]),      # 输入 + 期望关键词
        ("量子计算进展", ["量子比特", "纠错", "量子优越性"]),
    ],
    "analyst": [
        ("市场规模增长20%", ["增长", "原因", "预测"]),
    ],
}

def regression_test(agent_fn, tests: dict):
    """回归测试：验证 Agent 输出包含期望关键词"""
    for agent_name, cases in tests.items():
        for question, expected_keywords in cases:
            # 注意：这是概念示例，实际需要根据你的 Agent 函数签名调整
            print(f"[回归测试] {agent_name} 处理 '{question[:30]}...'")
```

### 常见调试场景速查

| 症状 | 排查方向 | 具体操作 |
|------|---------|---------|
| 最终答案与问题无关 | 第一个 Agent 就偏了 | 检查 researcher 的 prompt 和输入 |
| 答案缺少关键信息 | 某个 Agent 的输出被后一个 Agent 丢弃 | 检查 State 字段是否正确传递给下一个 Agent |
| Supervisor 死循环 | 决策条件永远不满足 | 在 supervisor 中加 `if len(state.history) > 10: return "finish"` |
| 某个 Agent 输出为空 | prompt 不匹配或 API 错误 | 检查该 Agent 的 prompt 是否引用了不存在的 State 字段 |
| 两个 Agent 给出矛盾结论 | Reviewer 没有发挥作用 | 在 Pipeline 中加入 reviewer 节点做一致性检查 |
| 多 Agent 比单 Agent 还慢 | 串行执行没优化 | 将无依赖的 Agent 改为并行（LangGraph 的 `Send` API） |

### 最小调试清单

```text
1. 孤立测试每个 Agent → 单独调用，确认输入输出正确
2. 检查 State 字段传递 → 每个 Agent 的输入是否来自正确的 State 字段
3. 检查 Supervisor 决策链 → 打印每一步的决策和依据
4. 跑回归测试套件 → 确认核心流程输出稳定
5. 对比单 Agent 基线 → 确认多 Agent 确实带来了收益
```
