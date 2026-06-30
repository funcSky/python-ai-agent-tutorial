from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI


load_dotenv()


@tool
def calculate(expression: str) -> str:
    """计算一个简单数学表达式。只用于用户明确要求计算时。"""
    allowed = set("0123456789+-*/(). ")
    if any(char not in allowed for char in expression):
        return "表达式包含不允许的字符"
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as exc:
        return f"计算失败：{exc}"


@tool
def search_product_policy(keyword: str) -> str:
    """查询产品政策知识。适合回答退货、保修、发票相关问题。"""
    docs = {
        "退货": "未拆封商品支持 7 天无理由退货。",
        "保修": "电子产品默认保修 12 个月。",
        "发票": "订单完成后可在账户中心申请电子发票。",
    }
    for key, value in docs.items():
        if key in keyword:
            return value
    return "没有找到相关政策。"


def build_agent() -> AgentExecutor:
    model = ChatOpenAI(
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        temperature=0,
    )
    tools = [calculate, search_product_policy]
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "你是一个中文 Agent。能直接回答就直接回答，需要工具时再调用工具。"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ]
    )
    agent = create_tool_calling_agent(model, tools, prompt)
    return AgentExecutor(agent=agent, tools=tools, verbose=True)


def main() -> None:
    executor = build_agent()
    user_input = input("请输入问题：").strip()
    result = executor.invoke({"input": user_input})
    print(result["output"])


if __name__ == "__main__":
    main()
