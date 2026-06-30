from __future__ import annotations

from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph


class SupportState(TypedDict):
    question: str
    category: str
    answer: str


def classify(state: SupportState) -> SupportState:
    question = state["question"]
    if "退款" in question or "退货" in question:
        category = "refund"
    elif "发票" in question:
        category = "invoice"
    else:
        category = "general"
    return {**state, "category": category}


def answer_refund(state: SupportState) -> SupportState:
    return {**state, "answer": "退货政策：未拆封商品支持 7 天无理由退货。"}


def answer_invoice(state: SupportState) -> SupportState:
    return {**state, "answer": "发票政策：订单完成后可在账户中心申请电子发票。"}


def answer_general(state: SupportState) -> SupportState:
    return {**state, "answer": "这个问题需要人工客服进一步确认。"}


def route(state: SupportState) -> Literal["refund", "invoice", "general"]:
    return state["category"]  # type: ignore[return-value]


def build_graph():
    graph = StateGraph(SupportState)
    graph.add_node("classify", classify)
    graph.add_node("refund", answer_refund)
    graph.add_node("invoice", answer_invoice)
    graph.add_node("general", answer_general)

    graph.set_entry_point("classify")
    graph.add_conditional_edges(
        "classify",
        route,
        {
            "refund": "refund",
            "invoice": "invoice",
            "general": "general",
        },
    )
    graph.add_edge("refund", END)
    graph.add_edge("invoice", END)
    graph.add_edge("general", END)
    return graph.compile()


def main() -> None:
    app = build_graph()
    question = input("请输入客服问题：").strip()
    result = app.invoke({"question": question, "category": "", "answer": ""})
    print(result["answer"])


if __name__ == "__main__":
    main()
