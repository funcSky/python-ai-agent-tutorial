from __future__ import annotations

import ast
import operator
from dataclasses import dataclass
from typing import Any, Callable


Tool = Callable[[str], dict[str, Any]]


DOCS = {
    "agent": "Agent 是围绕目标循环调用模型和工具的软件系统。",
    "tool": "工具是 Agent 访问外部能力的函数，例如搜索、计算、数据库查询。",
    "rag": "RAG 会先检索相关知识，再让模型基于知识生成回答。",
}


ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
}


@dataclass
class Action:
    kind: str
    tool_name: str | None = None
    tool_input: str | None = None
    answer: str | None = None


def safe_eval_math(expression: str) -> float:
    def eval_node(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in ALLOWED_OPERATORS:
            return ALLOWED_OPERATORS[type(node.op)](eval_node(node.left), eval_node(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in ALLOWED_OPERATORS:
            return ALLOWED_OPERATORS[type(node.op)](eval_node(node.operand))
        raise ValueError("只允许数字和基本数学运算")

    tree = ast.parse(expression, mode="eval")
    return eval_node(tree.body)


def calculator(tool_input: str) -> dict[str, Any]:
    try:
        return {"ok": True, "data": safe_eval_math(tool_input), "error": None}
    except Exception as exc:
        return {"ok": False, "data": None, "error": str(exc)}


def search_docs(tool_input: str) -> dict[str, Any]:
    keyword = tool_input.strip().lower()
    matches = {key: value for key, value in DOCS.items() if keyword in key or keyword in value.lower()}
    if not matches:
        return {"ok": False, "data": None, "error": "没有找到相关文档"}
    return {"ok": True, "data": matches, "error": None}


TOOLS: dict[str, Tool] = {
    "calculator": calculator,
    "search_docs": search_docs,
}


def planner(user_input: str) -> Action:
    text = user_input.strip()
    if text.startswith("calc "):
        return Action(kind="tool", tool_name="calculator", tool_input=text.removeprefix("calc ").strip())
    if text.startswith("doc "):
        return Action(kind="tool", tool_name="search_docs", tool_input=text.removeprefix("doc ").strip())
    return Action(kind="final", answer=f"我可以处理 calc 和 doc 指令。你刚才输入的是：{text}")


def run_agent(user_input: str, max_steps: int = 3) -> str:
    context = user_input
    for _ in range(max_steps):
        action = planner(context)
        if action.kind == "final":
            return action.answer or ""

        if not action.tool_name or action.tool_name not in TOOLS:
            return "工具不存在，任务停止。"

        result = TOOLS[action.tool_name](action.tool_input or "")
        if result["ok"]:
            return f"工具 {action.tool_name} 返回：{result['data']}"
        return f"工具 {action.tool_name} 失败：{result['error']}"

    return "达到最大步骤数，任务停止。"


def main() -> None:
    print("纯 Python Agent。输入 exit 退出。")
    while True:
        user_input = input("> ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break
        print(run_agent(user_input))


if __name__ == "__main__":
    main()
