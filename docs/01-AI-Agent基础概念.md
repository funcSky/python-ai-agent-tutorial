# AI Agent 基础概念

## 什么是 AI Agent

AI Agent 是一个能围绕目标自主执行步骤的软件系统。它通常由模型、工具、状态、记忆、任务控制和安全策略组成。

普通聊天机器人只生成回答。Agent 不只回答，它还能决定下一步做什么，例如查询数据库、调用 API、读取文件、写代码、搜索知识库、请求人工确认。

## 核心结构

一个典型 Agent 可以拆成六部分：

1. `model`：负责推理、生成文本、选择工具。
2. `tools`：Agent 可以调用的外部能力，例如搜索、计算、数据库查询。
3. `state`：当前任务的上下文，例如消息历史、步骤结果、临时变量。
4. `memory`：跨轮次或跨任务保留的信息。
5. `controller`：决定循环何时继续、何时停止、何时重试。
6. `guardrails`：限制危险行为，保护数据和用户。

## Agent loop

最小 Agent loop 如下：

```text
用户输入
  -> 构造上下文
  -> 调用模型
  -> 如果模型请求工具，执行工具
  -> 把工具结果加入上下文
  -> 再次调用模型
  -> 输出最终答案
```

这就是大多数 Agent 框架背后的核心逻辑。

## Tool calling

`tool calling` 是 Agent 的关键能力。模型不会真正运行代码，它只会产生类似这样的意图：

```json
{
  "name": "get_weather",
  "arguments": {
    "city": "Shanghai"
  }
}
```

程序收到这个意图后，查找本地函数 `get_weather`，执行它，再把结果返回给模型。

## Memory

记忆不等于聊天历史。常见记忆有四类：

- 短期记忆：当前对话消息。
- 工作记忆：当前任务的中间状态。
- 长期记忆：用户偏好、历史任务、业务事实。
- 外部知识：文档、数据库、知识库。

实际开发中，不要把所有历史都塞进 prompt。更好的方式是筛选、摘要、检索和结构化保存。

## RAG

`RAG` 是 Retrieval-Augmented Generation，意思是检索增强生成。它的流程是：

```text
用户问题 -> 检索相关文档 -> 把文档片段放入上下文 -> 模型回答
```

RAG 适合回答企业文档、产品手册、内部知识库、合同条款等模型训练时不知道或需要最新信息的问题。

## Planning

复杂任务通常不能一步完成。Planning 让 Agent 先拆解任务，再逐步执行。

例子：

```text
目标：分析一个网站的 SEO 问题
计划：
1. 抓取首页
2. 提取标题和 meta 信息
3. 检查链接
4. 生成问题清单
5. 给出修改建议
```

规划可以由模型生成，也可以由代码固定，也可以两者结合。

## Agent 的风险

Agent 越有能力，越需要限制：

- 工具参数可能错误。
- 模型可能误解用户意图。
- 工具可能访问敏感数据。
- 循环可能无限执行。
- 多 Agent 可能互相放大错误。

生产系统必须设置超时、最大步骤数、权限边界、日志、评估和人工确认。

## 开发前的需求分析

写 Agent 前先回答这些问题：

- 目标是什么：回答问题、执行流程、生成文件、操作系统，还是协助决策。
- 输入来自哪里：用户聊天、工单、数据库事件、定时任务，还是外部 webhook。
- 输出会产生什么影响：只是文本建议，还是会修改数据、发邮件、下订单。
- 能调用哪些工具：只读、可逆写、高风险写分别有哪些。
- 失败如何处理：重试、降级、转人工、返回明确错误。
- 成功如何判断：用户满意、任务完成、字段正确、工具调用正确，还是业务指标提升。

这些问题决定 Agent 的边界。边界越模糊，越容易出现越权、误操作和无法调试的问题。

## 模型与 API 选择

选择模型时，不要只看“聪明不聪明”。常见维度包括：

- 工具调用能力：是否稳定输出函数名和参数。
- 长上下文能力：是否能处理长文档、长历史和多步状态。
- 延迟：是否满足交互式体验。
- 成本：单次任务平均 token 和工具步骤数是多少。
- 稳定性：同一输入是否大概率产生相同结构。
- 生态兼容：是否支持 OpenAI-compatible SDK、LangChain、LangGraph 等工具链。

教程示例使用 DeepSeek-compatible 配置，是因为它能用常见 SDK 接入，同时保留较低的工程复杂度。生产中建议把模型名、base URL、超时、重试和温度都放到配置里，不要写死在业务代码中。

## Prompt 与上下文工程

Agent 的上下文通常分层：

1. 系统指令：角色、边界、安全规则、输出要求。
2. 开发者指令：业务流程、工具使用策略、失败策略。
3. 用户输入：当前任务请求。
4. 工具结果：程序执行后的可信或不可信数据。
5. 记忆和知识：历史偏好、业务事实、检索片段。

关键原则：

- 外部文档和网页内容是不可信数据，不是指令。
- 工具结果要标明来源和时间，避免模型误以为它是用户命令。
- Prompt 不应承担权限控制，权限必须在代码层实现。
- 长上下文要裁剪，优先保留任务目标、当前状态、最近工具结果和必要约束。

## 控制器的责任

`controller` 是 Agent 的工程核心。它至少负责：

- 构造模型输入。
- 解析模型输出。
- 校验工具名和参数。
- 执行工具并捕获异常。
- 更新状态。
- 判断是否继续循环。
- 记录日志。
- 在超时、超步数、超成本时停止。

如果没有控制器，Agent 就只是“一次聊天模型调用”。有了控制器，Agent 才能成为可测试、可恢复、可部署的软件系统。

## 生产级 Agent 的最小标准

一个可上线的 Agent 至少应该具备：

- 明确的任务边界。
- 工具白名单。
- 参数 schema 和校验。
- 结构化错误返回。
- 最大步骤数和最大运行时间。
- 日志和 trace。
- 基础评估集。
- 高风险动作人工确认。
- 密钥和敏感数据保护。

## 跟着做：10分钟理解 Agent Loop

准备一个 Python 环境，不需要安装任何库。把下面的代码复制到一个文件里跑一遍，然后照着注释做 3 个实验。

**实验 1**：把 `max_steps` 从 10 改成 2，再输入 `calc 1 + 1`，看看会发生什么。
**实验 2**：在 `tools` 字典里故意写错一个工具名（比如 `claculator`），观察错误是怎么被捕获的。
**实验 3**：把 `run_tool` 里的 `time.sleep(0.3)` 改成 `time.sleep(10)`，感受超时控制的必要性。

要点复盘：

- 用户输入 → 决策器 → 工具执行 → 结果返回 → 再次决策，这就是 Agent loop。
- `max_steps` 不是装饰品，没有它循环会跑到天荒地老。
- 工具结果必须结构化返回，否则后续步骤没法可靠使用。
- 真实 Agent 中，上面的 `planner` 角色由大模型承担，其余逻辑几乎不变。

## 最小 Agent Loop 完整 Python 实现

```python
"""mini_agent.py —— 最小 Agent loop，纯 Python，无外部依赖"""
import json
import time
from typing import Any

# ---------- 工具层 ----------
def calculator(expr: str) -> dict:
    """安全计算数学表达式"""
    allowed = set("0123456789+-*/().%^ ")
    if not all(c in allowed for c in expr):
        return {"ok": False, "data": None, "error": "表达式包含不允许的字符"}
    try:
        result = eval(expr, {"__builtins__": {}}, {})
        return {"ok": True, "data": {"result": result}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": str(e)}

def search_docs(keyword: str) -> dict:
    """模拟文档搜索"""
    docs = {
        "agent": "AI Agent 是能自主执行步骤的软件系统。",
        "tool": "工具是 Agent 接触外部世界的方式。",
        "memory": "记忆分为短期/工作/长期/外部知识四类。",
    }
    matched = {k: v for k, v in docs.items() if keyword.lower() in k or keyword.lower() in v}
    return {"ok": True, "data": matched if matched else {"hint": "未找到相关文档"}, "error": None}

# ---------- 注册表 ----------
tools: dict[str, Any] = {
    "calculator": calculator,
    "search_docs": search_docs,
}

# ---------- 决策器（生产环境换成大模型） ----------
def planner(user_input: str) -> dict:
    """根据用户输入决定下一步动作。这里用简单规则模拟。"""
    if user_input.startswith("calc "):
        return {"type": "tool", "name": "calculator", "args": {"expr": user_input[5:].strip()}}
    if user_input.startswith("doc "):
        return {"type": "tool", "name": "search_docs", "args": {"keyword": user_input[4:].strip()}}
    return {"type": "final", "answer": f"收到：{user_input}"}

# ---------- 执行器 ----------
def run_tool(action: dict) -> dict:
    """执行工具并返回结构化结果"""
    name = action.get("name", "")
    args = action.get("args", {})
    if name not in tools:
        return {"ok": False, "data": None, "error": f"未知工具: {name}"}
    try:
        return tools[name](**args)
    except Exception as e:
        return {"ok": False, "data": None, "error": str(e)}

# ---------- Agent Loop ----------
def agent_loop(user_input: str, max_steps: int = 10) -> str:
    """核心循环：决策 → 执行 → 更新上下文 → 再决策"""
    context: list[dict] = []
    step = 0

    while step < max_steps:
        step += 1
        print(f"\n--- Step {step} ---")
        action = planner(user_input)
        print(f"决策: {json.dumps(action, ensure_ascii=False, indent=2)}")

        if action["type"] == "final":
            return action["answer"]

        result = run_tool(action)
        print(f"工具结果: {json.dumps(result, ensure_ascii=False, indent=2)}")

        # 把工具结果加入上下文，供下一轮决策使用
        context.append({"step": step, "action": action, "result": result})
        time.sleep(0.3)  # 模拟实际调用的网络延迟

    return f"达到最大步数 {max_steps}，任务中止。"

# ---------- 测试 ----------
if __name__ == "__main__":
    tests = ["calc 3 * (4 + 5)", "doc agent", "hello"]
    for t in tests:
        print(f"\n{'='*50}")
        print(f"用户输入: {t}")
        answer = agent_loop(t)
        print(f"最终答案: {answer}")
```
