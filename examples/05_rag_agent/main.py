from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Document:
    source: str
    text: str


DOCUMENTS = [
    Document("agent.md", "AI Agent 会根据目标选择工具、执行步骤，并根据结果继续推理。"),
    Document("rag.md", "RAG 的关键流程是文档切分、检索、把相关片段放入上下文、生成回答。"),
    Document("memory.md", "Agent 记忆分为短期记忆、工作记忆、长期记忆和外部知识。"),
    Document("safety.md", "生产级 Agent 应该设置最大步骤数、工具权限、审计日志和人工确认。"),
]


def retrieve(query: str, limit: int = 2) -> list[Document]:
    query_terms = set(query.lower().split())
    scored: list[tuple[int, Document]] = []
    for doc in DOCUMENTS:
        text = doc.text.lower()
        score = sum(1 for term in query_terms if term in text)
        for char in query:
            if char.strip() and char in doc.text:
                score += 1
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [doc for _, doc in scored[:limit]]


def answer_with_context(query: str, docs: list[Document]) -> str:
    if not docs:
        return "没有检索到相关资料，我不能基于知识库回答。"
    evidence = "\n".join(f"- [{doc.source}] {doc.text}" for doc in docs)
    return f"根据检索资料，回答如下：\n{evidence}\n\n简要结论：{docs[0].text}"


def main() -> None:
    query = input("请输入知识库问题：").strip()
    docs = retrieve(query)
    print(answer_with_context(query, docs))


if __name__ == "__main__":
    main()
