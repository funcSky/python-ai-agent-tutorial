from __future__ import annotations

import os
import sqlite3
import uuid
from typing import Any, Literal, TypedDict

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph

load_dotenv()

# ── 状态定义 ──────────────────────────────────────────────────────
class SupportState(TypedDict):
    ticket_id: str
    user_message: str
    category: str                       # billing / technical / general
    triage_notes: str
    needs_review: bool
    review_approved: bool
    final_reply: str
    status: str                         # new → classified → triaged → reviewing → resolved


# ═══════════════════════════════════════════════════════════════════
# 节点函数
# ═══════════════════════════════════════════════════════════════════
def classify_ticket(state: SupportState) -> dict[str, Any]:
    """分类节点：识别问题类型。"""
    msg = state["user_message"].lower()
    if any(kw in msg for kw in ["账单", "退款", "扣费", "支付"]):
        category = "billing"
    elif any(kw in msg for kw in ["报错", "bug", "崩溃", "无法"]):
        category = "technical"
    else:
        category = "general"
    print(f"  [classify] ticket={state['ticket_id']} → {category}")
    return {
        "category": category,
        "status": "classified",
    }


def triage_ticket(state: SupportState) -> dict[str, Any]:
    """处理节点：生成处理建议。"""
    category = state["category"]
    notes: dict[str, str] = {
        "billing": "需财务团队介入，查看最近交易记录。优先级：高。",
        "technical": "需技术团队排查日志，确认是否为已知 bug。优先级：中。",
        "general": "标准客服流程可处理。优先级：低。",
    }
    triage_notes = notes.get(category, "一般咨询")
    needs_review = category in ("billing", "technical")
    print(f"  [triage] {category}: needs_review={needs_review}")
    return {
        "triage_notes": triage_notes,
        "needs_review": needs_review,
        "status": "triaged",
    }


def human_review(state: SupportState) -> dict[str, Any]:
    """人工审核节点：实际使用中通过 interrupt() 暂停。

    此处保留为占位节点，interrupt 在编译 graph 时配置。
    """
    print(f"  [review] ticket={state['ticket_id']} 等待人工审核...")
    print(f"    分类: {state['category']}")
    print(f"    建议: {state['triage_notes']}")
    # 默认审批通过（实际场景由外部输入决定）
    return {
        "review_approved": True,
        "status": "reviewing",
    }


def generate_reply(state: SupportState) -> dict[str, Any]:
    """回复节点：生成最终回复。"""
    replies: dict[str, str] = {
        "billing": "您好，您的账单问题已转交财务团队，预计 1 个工作日内回复。工单号: {id}",
        "technical": "您好，技术团队已确认您反馈的问题，正在紧急修复中。工单号: {id}",
        "general": "您好，感谢您的咨询。客服已记录您的问题，稍后会有专人跟进。工单号: {id}",
    }
    template = replies.get(state["category"], replies["general"])
    final_reply = template.format(id=state["ticket_id"])
    print(f"  [reply] {final_reply}")
    return {
        "final_reply": final_reply,
        "status": "resolved",
    }


# ═══════════════════════════════════════════════════════════════════
# 路由函数
# ═══════════════════════════════════════════════════════════════════
def route_after_triage(state: SupportState) -> Literal["human_review", "generate_reply"]:
    if state.get("needs_review", False):
        return "human_review"
    return "generate_reply"


# ═══════════════════════════════════════════════════════════════════
# 构建 Graph
# ═══════════════════════════════════════════════════════════════════
def build_graph(
    checkpoint_path: str | None = None,
) -> StateGraph:
    """构建带 checkpoint 的客服流程图。"""
    if checkpoint_path is None:
        checkpoint_path = os.path.join(os.path.dirname(__file__), "checkpoint.db")

    # 使用 SqliteSaver 持久化 checkpoint
    conn = sqlite3.connect(checkpoint_path, check_same_thread=False)
    checkpointer = SqliteSaver(conn)

    graph = StateGraph(SupportState)

    # 添加节点
    graph.add_node("classify_ticket", classify_ticket)
    graph.add_node("triage_ticket", triage_ticket)
    graph.add_node("human_review", human_review)
    graph.add_node("generate_reply", generate_reply)

    # 边与条件边
    graph.set_entry_point("classify_ticket")
    graph.add_edge("classify_ticket", "triage_ticket")
    graph.add_conditional_edges("triage_ticket", route_after_triage)
    graph.add_edge("human_review", "generate_reply")
    graph.add_edge("generate_reply", END)

    # 编译时注入 interrupt —— human_review 节点执行前暂停
    compiled = graph.compile(checkpointer=checkpointer, interrupt_before=["human_review"])

    return compiled


# ═══════════════════════════════════════════════════════════════════
# 演示
# ═══════════════════════════════════════════════════════════════════
def demo() -> None:
    print("=" * 60)
    print("LangGraph Checkpoint 演示 — 客服流程 + 人工审核")
    print("=" * 60)

    db_path = os.path.join(os.path.dirname(__file__), "checkpoint.db")
    # 清理旧 checkpoint
    if os.path.exists(db_path):
        os.remove(db_path)

    app = build_graph(db_path)

    # ── Ticket 1: billing 类，需人工审核 ────────────────────────
    ticket1 = str(uuid.uuid4())[:8]
    initial_state: SupportState = {
        "ticket_id": ticket1,
        "user_message": "我的账户被多扣了 299 元，请立即退款！",
        "category": "",
        "triage_notes": "",
        "needs_review": False,
        "review_approved": False,
        "final_reply": "",
        "status": "new",
    }

    config: dict[str, Any] = {"configurable": {"thread_id": ticket1}}

    print(f"\n── 工单 1: 账单投诉 (需审核) ──")
    print(f"  用户: {initial_state['user_message']}")

    # 第一步：运行到 human_review 之前（自动暂停）
    print("\n  [运行 classify → triage]")
    result = app.invoke(initial_state, config)
    print(f"  状态: {result['status']}")

    # 获取当前状态 — 应该暂停在 human_review 前
    current = app.get_state(config)
    print(f"  下一步: {current.next}")  # 应该显示 ('human_review',)

    # 模拟人工审核：使用 update_state 注入审批结果
    print("\n  [人工审核] 审批通过，继续执行...")
    app.update_state(config, {"review_approved": True})

    # 继续运行
    final = app.invoke(None, config)
    print(f"\n  最终状态: {final['status']}")
    print(f"  回复: {final['final_reply']}")

    # ── Ticket 2: general 类，无需审核直接完成 ──────────────────
    ticket2 = str(uuid.uuid4())[:8]
    initial_state2: SupportState = {
        "ticket_id": ticket2,
        "user_message": "请问你们的营业时间是？",
        "category": "",
        "triage_notes": "",
        "needs_review": False,
        "review_approved": False,
        "final_reply": "",
        "status": "new",
    }
    config2: dict[str, Any] = {"configurable": {"thread_id": ticket2}}

    print(f"\n── 工单 2: 一般咨询 (无需审核) ──")
    print(f"  用户: {initial_state2['user_message']}")
    result2 = app.invoke(initial_state2, config2)
    print(f"  最终状态: {result2['status']}")
    print(f"  回复: {result2['final_reply']}")

    # ── Checkpoint 恢复演示 ─────────────────────────────────────
    print(f"\n── Checkpoint 持久化恢复 ──")
    state1 = app.get_state(config)
    print(f"  工单 {ticket1}: status={state1.values.get('status')}, "
          f"step={state1.metadata.get('step') if state1.metadata else 'N/A'}")

    state2 = app.get_state(config2)
    print(f"  工单 {ticket2}: status={state2.values.get('status')}, "
          f"step={state2.metadata.get('step') if state2.metadata else 'N/A'}")

    print(f"\n  Checkpoint DB: {db_path} ({os.path.getsize(db_path)} bytes)")

    # 清理
    if os.path.exists(db_path):
        os.remove(db_path)


if __name__ == "__main__":
    demo()
