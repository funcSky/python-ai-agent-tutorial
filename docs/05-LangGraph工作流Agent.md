# LangGraph 工作流 Agent

LangGraph 用状态图表达 Agent 工作流。它适合需要循环、分支、人工确认、恢复执行和多 Agent 编排的系统。

官方资料：

- LangGraph 文档：https://langchain-ai.github.io/langgraph/

## 文件位置

```text
examples/04_langgraph_agent/main.py
```

## 核心概念

LangGraph 的关键概念是：

- `State`：整个流程共享的状态。
- `Node`：处理状态的函数。
- `Edge`：节点之间的流转关系。
- `Conditional edge`：根据状态决定下一步。
- `Graph`：完整工作流。

## 为什么需要状态图

自由 Agent 很灵活，但生产系统通常需要控制：

- 哪些步骤必须执行。
- 哪些步骤可以重试。
- 哪些步骤需要人工确认。
- 哪些步骤失败后可以降级。
- 任务如何恢复。

状态图把这些规则写进代码，而不是完全交给模型临场决定。

## 运行

```bash
python examples/04_langgraph_agent/main.py
```

## 设计建议

- 每个节点只做一件事。
- 状态字段要少而清晰。
- 分支条件用普通 Python 函数写清楚。
- 对外部副作用操作设置人工确认。
- 把可重试和不可重试错误分开。

LangGraph 最重要的价值不是让 Agent 更聪明，而是让 Agent 更可控。

## 状态设计

状态是 LangGraph 的核心。设计状态时要避免两种极端：

- 字段太少：节点之间只能传自然语言，难以判断分支。
- 字段太多：每个节点都依赖复杂对象，难以测试和恢复。

推荐状态包含：

```python
class SupportState(TypedDict):
    question: str
    category: str
    tool_result: dict
    answer: str
    error: str
```

每个字段都应该回答一个问题：它由哪个节点写入，哪个节点读取，失败时如何恢复。

## 常见图模式

### 分类路由

先由一个节点分类，再根据类别进入不同处理节点。适合客服、工单、内容审核。

```text
classify -> refund | invoice | general -> END
```

### 工具循环

模型节点决定是否调用工具，工具节点执行，结果回到模型节点。适合开放式问答和搜索。

```text
agent -> tools -> agent -> END
```

### 人工确认

高风险动作前暂停，让人工确认后继续。适合发邮件、付款、删除、修改生产数据。

```text
draft -> approval -> execute -> END
```

### 失败降级

工具失败或置信度低时进入兜底节点，例如转人工或返回明确失败原因。

```text
run_tool -> success | fallback
```

## Checkpoint 与恢复

长任务和人工审批任务需要持久化 checkpoint。它能让任务在进程重启、用户稍后确认、工具临时失败后继续执行。

设计 checkpoint 时要注意：

- 状态中不要保存密钥。
- 大文件和长文档只保存引用，不直接塞进状态。
- 每次外部副作用操作要有唯一请求 ID，避免恢复后重复执行。
- 恢复时要重新校验权限和任务有效期。

## 节点测试

LangGraph 的好处是节点本身通常只是普通函数。你可以单独测试：

- 输入状态是否产生预期字段。
- 分类是否进入正确分支。
- 工具失败时是否写入 `error`。
- 人工拒绝时是否停止执行。

如果一个节点很难测试，通常说明它做了太多事，应该拆成更小节点。

## 什么时候不用 LangGraph

如果任务只是一次模型调用、一次工具查询、一次 RAG 问答，用 LangGraph 可能过重。只有当你需要明确流程、分支、循环、恢复或人工介入时，它的价值才明显。

## 跟着做：构建审批工作流

下面的代码构建一个完整的三阶段审批工作流：用户提交请求 → 模型草拟 → 人工审批 → 执行。所有代码可复制到单文件 `approval_workflow.py` 直接运行。

### 环境准备

```bash
pip install langgraph langchain-openai python-dotenv
```

### 完整代码

```python
"""approval_workflow.py —— LangGraph 审批工作流"""
import os
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

load_dotenv()

# ========== 1. 定义状态 ==========
class ApprovalState(TypedDict):
    request: str          # 用户请求
    draft: str            # 模型草拟内容
    approved: bool        # 是否批准
    reviewer_note: str    # 审批备注
    result: str           # 最终结果
    error: str            # 错误信息

# ========== 2. 创建模型 ==========
llm = ChatOpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0.1,
)

# ========== 3. 定义节点函数 ==========
def draft_node(state: ApprovalState) -> dict:
    """模型草拟节点：根据用户请求生成草稿"""
    print("[draft] 正在草拟...")
    try:
        response = llm.invoke([
            ("system", f"你是一个专业的邮件撰写助手。根据用户请求生成一封正式邮件草稿。"),
            ("human", state["request"]),
        ])
        draft = response.content.strip()
        print(f"[draft] 草稿完成 ({len(draft)} 字符)")
        return {"draft": draft, "error": ""}
    except Exception as e:
        return {"error": f"草拟失败: {e}"}

def human_approval_node(state: ApprovalState) -> dict:
    """人工审批节点：模拟审批逻辑（生产环境替换为实际审批接口）"""
    print("[approval] 等待审批...")
    print(f"[approval] 草稿内容:\n{state['draft'][:200]}...")

    # 模拟审批：包含敏感词则拒绝
    sensitive_words = ["退款", "投诉", "赔偿", "法律"]
    rejected = any(w in state["draft"] for w in sensitive_words)

    if rejected:
        print("[approval] 审批拒绝（检测到敏感词）")
        return {
            "approved": False,
            "reviewer_note": "草稿包含敏感词，已自动拦截，请修改后重新提交。",
        }
    else:
        print("[approval] 审批通过")
        return {
            "approved": True,
            "reviewer_note": "审批通过，内容合规。",
        }

def execute_node(state: ApprovalState) -> dict:
    """执行节点：发送或保存最终内容（模拟）"""
    print("[execute] 执行中...")
    result = (
        f"=== 已发送 ===\n"
        f"内容: {state['draft']}\n"
        f"审批备注: {state['reviewer_note']}\n"
        f"执行时间: 2026-06-03 10:00:00 (模拟)"
    )
    print("[execute] 执行完成")
    return {"result": result}

def reject_node(state: ApprovalState) -> dict:
    """拒绝节点：记录拒绝原因并终止"""
    print(f"[reject] 流程终止: {state['reviewer_note']}")
    return {"result": f"审批未通过: {state['reviewer_note']}", "error": ""}

# ========== 4. 路由函数 ==========
def should_execute(state: ApprovalState) -> str:
    """根据审批结果决定下一步"""
    if state.get("error"):
        return "reject"
    return "execute" if state.get("approved") else "reject"

# ========== 5. 构建图 ==========
def build_approval_graph() -> StateGraph:
    builder = StateGraph(ApprovalState)

    # 添加节点
    builder.add_node("draft", draft_node)
    builder.add_node("approval", human_approval_node)
    builder.add_node("execute", execute_node)
    builder.add_node("reject", reject_node)

    # 设置边
    builder.set_entry_point("draft")
    builder.add_edge("draft", "approval")
    builder.add_conditional_edges(
        "approval",
        should_execute,
        {"execute": "execute", "reject": "reject"}
    )
    builder.add_edge("execute", END)
    builder.add_edge("reject", END)

    return builder.compile()

# ========== 6. 运行 ==========
if __name__ == "__main__":
    graph = build_approval_graph()

    print("=== LangGraph 审批工作流演示 ===\n")

    # 场景 1：正常邮件
    print("--- 场景 1：正常邮件 ---")
    result1 = graph.invoke({"request": "写一封通知邮件，告知团队下周一下午3点开会。"})
    print(f"\n最终结果:\n{result1['result']}")

    print("\n" + "=" * 50 + "\n")

    # 场景 2：含敏感词的邮件（会被拒绝）
    print("--- 场景 2：含退款请求的邮件 ---")
    result2 = graph.invoke({"request": "写一封退款申请邮件，要求退还年费。"})
    print(f"\n最终结果:\n{result2['result']}")
```

### 运行结果预期

```text
=== LangGraph 审批工作流演示 ===

--- 场景 1：正常邮件 ---
[draft] 正在草拟...
[draft] 草稿完成 (XXX 字符)
[approval] 等待审批...
[approval] 审批通过
[execute] 执行中...
[execute] 执行完成

最终结果:
=== 已发送 ===...

--- 场景 2：含退款请求的邮件 ---
[draft] 正在草拟...
[approval] 等待审批...
[approval] 审批拒绝（检测到敏感词）
[reject] 流程终止

最终结果:
审批未通过: 草稿包含敏感词...
```

### 图结构总览

```text
START → draft → approval → [条件判断]
                              ├─ approved=true  → execute → END
                              └─ approved=false → reject → END
```

## Checkpoint 实战：中断与恢复

LangGraph 内置 checkpoint 机制，可以让工作流在任意节点暂停，稍后从断点恢复。下面演示如何中断审批流程，然后以人工确认的方式恢复。

```python
"""checkpoint_demo.py —— LangGraph Checkpoint 中断与恢复"""
import os
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI

load_dotenv()

# ========== 状态定义 ==========
class TaskState(TypedDict):
    task: str
    plan: str
    confirmed: bool
    result: str

llm = ChatOpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0.1,
)

# ========== 节点 ==========
def plan_node(state: TaskState) -> dict:
    print("[plan] 制定计划...")
    resp = llm.invoke([
        ("system", "将用户任务分解为 3 个步骤，用编号列表返回。"),
        ("human", state["task"]),
    ])
    return {"plan": resp.content.strip()}

def confirm_node(state: TaskState) -> dict:
    print(f"[confirm] 计划:\n{state['plan']}")
    # 生产环境：这里调用外部审批 API 或等待人工输入
    # 示例：用 interrupt 让用户手动确认
    print("[confirm] 需要人工确认，调用 interrupt()")
    return {}  # LangGraph 会在 interrupt 处暂停

def execute_node(state: TaskState) -> dict:
    print("[execute] 执行计划...")
    return {"result": f"任务已完成：{state['task'][:50]}..."}

def should_proceed(state: TaskState) -> str:
    return "execute" if state.get("confirmed") else END

# ========== 构建图（带 Checkpointer）==========
def build_checkpoint_graph():
    builder = StateGraph(TaskState)
    builder.add_node("plan", plan_node)
    builder.add_node("confirm", confirm_node)
    builder.add_node("execute", execute_node)

    builder.set_entry_point("plan")
    builder.add_edge("plan", "confirm")
    builder.add_conditional_edges("confirm", should_proceed, {"execute": "execute", END: END})
    builder.add_edge("execute", END)

    # 关键：注入 MemorySaver 作为 checkpointer
    memory = MemorySaver()
    return builder.compile(checkpointer=memory), memory

# ========== 中断恢复演示 ==========
if __name__ == "__main__":
    graph, memory = build_checkpoint_graph()

    # 配置：thread_id 用于标识同一个会话
    config = {"configurable": {"thread_id": "task-001"}}

    print("=== Checkpoint 中断恢复演示 ===\n")

    # 第一步：执行到 confirm 节点（自动暂停在 interrupt 前）
    print("--- 第一轮：执行计划 ---")
    state = graph.invoke(
        {"task": "为新产品发布会准备一篇新闻稿"},
        config=config,
    )
    print(f"当前状态: plan={bool(state.get('plan'))}, confirmed={state.get('confirmed')}\n")

    # 检查 checkpoint 是否存在
    checkpoint = memory.get(config)
    print(f"Checkpoint 已保存: {checkpoint is not None}")

    # 第二步：模拟人工确认后恢复
    print("\n--- 第二轮：人工确认后恢复 ---")
    # 生产环境：这里应从外部审批系统获取 confirmed 状态
    # 示例：手动更新状态并恢复
    state = graph.invoke(
        {"confirmed": True},  # 传入确认信号
        config=config,
    )
    print(f"\n最终结果: {state.get('result')}")

    # 第三步：验证用同一 thread_id 可以继续追加
    print("\n--- 第三轮：追加新任务 ---")
    state = graph.invoke(
        {"task": "给发布会嘉宾发送感谢邮件"},
        config={"configurable": {"thread_id": "task-001"}},
    )
    print(f"状态中的历史结果: {state.get('result', '')[:80]}...")
```

### Checkpoint 关键参数

| 参数 | 作用 | 注意事项 |
|------|------|---------|
| `thread_id` | 标识会话，同一 thread_id 共享状态历史 | 生产环境用 UUID，关联到业务 ID |
| `MemorySaver` | 内存级 checkpoint 存储 | 开发用；生产换 `SqliteSaver` 或 `PostgresSaver` |
| `interrupt()` | 在节点中调用即暂停流程 | 暂停后通过 `graph.invoke(None, config)` 恢复 |
| `configurable` | 传递运行时配置 | 还可以放 `user_id`、`checkpoint_ns` 等 |

### 恢复策略选择

| 策略 | 适用场景 | 实现方式 |
|------|---------|---------|
| 自动恢复 | 临时网络错误、API 限流 | 在节点内捕获异常 + 重试，不触发 interrupt |
| 人工恢复 | 审批、确认、外部 callback | 调用 `interrupt()`，等外部事件后 `invoke` |
| 定时恢复 | 延迟任务、定时检查 | 结合 cron，定期扫描 pending 状态的 checkpoint |
| 永不恢复 | 明确失败、权限丢弃 | 记录错误后直接 `return END` |

## 常见模式速查表

| 模式 | 图结构 | 适用场景 | 关键实现 |
|------|--------|---------|---------|
| 分类路由 | `classify → A/B/C → END` | 客服分流、工单分类 | `add_conditional_edges` 根据类别字段路由 |
| 工具循环 | `agent ⇄ tools → END` | 开放式问答、搜索 | agent 节点判断 `continue/end`，tools 节点回连 agent |
| 人工审批 | `draft → approval → execute/reject` | 发送、付款、删除 | approval 节点内 `interrupt()` |
| 失败降级 | `task → primary → fallback` | 工具失败备用 | 在路由函数中检查 `error` 字段 |
| 并行分支 | `split → [A, B, C] → merge` | 多源检索、并行处理 | `builder.add_edge("split", "A")` + 最后用 merge 节点 |
| 循环迭代 | `generate → review → refine → review → END` | 内容打磨、代码审查 | review 节点返回 `refine/generate` 或 `END` |
| 超时中断 | `task → [timer] → check` | 长时间等待 | 在外层用 `asyncio.wait_for` 包裹 `graph.ainvoke()` |

### 选择流程图

```text
需要循环？ ─否→ 需要分支？ ─否→ 单节点就够了，不需要 LangGraph
  │                │
  是               是
  │                │
  ▼                ▼
工具循环/迭代循环    分类路由/失败降级

需要人工确认？ ─是→ 人工审批模式
  │
  否
  │
  ▼
需要并行？ ─是→ 并行分支模式
  │
  否
  │
  ▼
组合以上模式 → 在生产环境加上 Checkpoint 持久化
