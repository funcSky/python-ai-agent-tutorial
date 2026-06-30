# Prompt 工程入门

Prompt 工程是通过设计输入文本来控制模型行为的工程实践。本章覆盖 system prompt 设计到版本管理的完整流程。

## 为什么需要 Prompt 工程

LLM 没有 prompt 指引时行为不可控。好的 prompt 能让模型理解任务边界、按固定格式输出、信息不足时追问而非编造。

## System Prompt 设计原则

system prompt 是发给模型的顶层行为指令：

1. **先角色，再约束**：先说清模型是谁，再说能做什么、不能做什么。
2. **正面指令优于负面指令**："请使用工具查询" 比 "不要编造数据" 更稳定。
3. **分层指令**：核心规则放前面，补充说明放后面。
4. **用分隔符**：用 `---` 或 XML 标签分隔不同指令区域。

```python
SYSTEM_PROMPT = """\
你是某电商平台的智能客服助手。

## 核心规则
- 必须使用工具查询数据，永远不要编造订单号或金额。
- 信息不足时先追问缺失信息。
- 涉及退款操作时，必须先向用户确认。

## 输出格式
- 简洁友好的中文回复，查询结果以分点列表呈现。
- 无法处理时说明原因并给出替代建议。

当前时间：{current_time}
"""
```

## 角色设定

角色设定明确职责边界，不是"假装成某人"：

```python
ROLE_TEMPLATE = """\
你是一个 {role}，面向 {audience}。

你的能力：{capabilities}
你的限制：{limitations}

无法提供确切信息时，请明确告知，而不是推测。
"""
```

核心要素：身份、能力、限制、受众、语气。

## Few-shot Prompting

提供几个输入/输出示例，帮助模型理解任务格式：

```python
FEW_SHOT_PROMPT = """\
将以下文本分类为：客服投诉、产品咨询、售后请求。

示例1:
输入: 我的订单三天了还没发货，退款！
输出: 客服投诉

示例2:
输入: 这个手机支持无线充电吗？
输出: 产品咨询

示例3:
输入: 收到的耳机左耳没声音，怎么换？
输出: 售后请求

现在请分类：
输入: {user_input}
输出:
"""
```

原则：2-5 个示例通常足够，覆盖边界情况，格式与期望输出完全一致。

## Chain-of-Thought（CoT）

让模型先输出推理过程再给答案，显著提升复杂推理正确率。

零样本 CoT——只需加一句：

```python
COT_ZERO_SHOT = """\
{question}

在回答之前，请一步步分析问题。写出推理过程，然后给出最终答案。
"""
```

少样本 CoT——示例中也展示推理步骤：

```python
COT_FEW_SHOT = """\
问题: 小明有5个苹果，吃了2个后又买了3个，现在有几个？
推理: 开始5个 → 吃2个剩3个 → 买3个共6个
答案: 6

问题: {problem}
推理:
"""
```

适用：多步推理、数学计算、逻辑判断。不适用：简单查询、格式转换。

## ReAct 模式

ReAct（Reasoning + Acting）是 Agent 的核心模式，模型交替推理和行动：

```text
Thought: 用户想查订单，但不知道订单号，需要先问用户。
Action: ask_user
Action Input: {"question": "请提供您的订单号"}

Thought: 用户提供了订单号，现在可以查询。
Action: query_order
Action Input: {"order_id": "12345"}

Thought: 已获取订单详情，可以回答用户。
Action: finish
Action Input: {"answer": "您的订单...预计明天送达。"}
```

实现 ReAct loop：

```python
def react_loop(user_input: str, max_steps: int = 5):
    messages = [
        {"role": "system", "content": REACT_SYSTEM_PROMPT},
        {"role": "user", "content": user_input},
    ]
    for step in range(max_steps):
        response = client.chat.completions.create(
            model="deepseek-chat", messages=messages, temperature=0,
        )
        answer = response.choices[0].message.content
        thought = extract_section(answer, "Thought")
        action = extract_section(answer, "Action")
        action_input = extract_section(answer, "Action Input")
        if action == "finish":
            return action_input
        result = execute_tool(action, action_input)
        messages.append({"role": "assistant", "content": answer})
        messages.append({"role": "user", "content": f"Observation: {result}"})
    return "达到最大步骤上限"
```

## Prompt 模板化

不要用字符串拼接构建 prompt：

```python
from string import Template

prompt_template = Template("""\
你是$role。请回答用户问题。
可用工具：$tools
用户问题：$question
""")

filled = prompt_template.substitute(
    role="订单查询助手", tools="query_order", question="我的订单到哪了？",
)
```

配合 LangChain：

```python
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是{role}。当前时间：{current_time}。"),
    ("user", "{input}"),
])
```

管理原则：变量显式声明、模板和代码一起版本化、system prompt 和 few-shot 分开管理。

## 常见陷阱

1. **指令冲突**：同一 prompt 中矛盾指令导致行为不可预测。明确优先级。
2. **过度约束**：规则太多让模型无法完成任务。只写必要约束。
3. **忽略上下文窗口**：过多无关内容占用 token。精确控制每条信息。
4. **负指令陷阱**："不要做X"可能让模型更关注X。用正面描述替代。
5. **忽略模型差异**：不同模型对 prompt 敏感度不同，独立测试。
6. **未处理异常**：模型可能不按预期格式输出，需要容错解析：

```python
import json, re

def safe_parse_json(text: str) -> dict | None:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
    return None
```

## 版本管理

Prompt 是"软代码"，变更影响可能比代码更大：

```python
# prompts/v1/customer_service.py
SYSTEM_PROMPT_V1 = """..."""

# prompts/v2/customer_service.py
SYSTEM_PROMPT_V2 = """..."""
```

每次修改记录：内容 diff、修改原因、评估结果、回滚方案。

发布流程：离线评估 → 内部试用 → 小流量灰度 → 监控 → 全量 → 异常回滚。

把 prompt 视为配置而非代码逻辑：

```text
代码 = 工具 + Agent loop + 解析 + 存储
配置 = system prompt + few-shot 示例 + 输出格式模板
```

## 延伸阅读

- 03-DeepSeek-Agent实战.md：DeepSeek function calling 与 system prompt 配合。
- 04-LangChain-Agent实战.md：LangChain prompt 模板和 ChatPromptTemplate。
- 10-评估调试与安全.md：如何评估 prompt 变更效果。
