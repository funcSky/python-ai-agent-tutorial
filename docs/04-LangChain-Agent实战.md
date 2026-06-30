# LangChain Agent 实战

LangChain 提供了模型、prompt、工具、retriever 和 Agent 的组合能力。它适合快速构建原型，也适合把常见组件拼成应用。

官方资料：

- LangChain Python 文档：https://python.langchain.com/docs/

## 文件位置

```text
examples/03_langchain_agent/main.py
```

## 核心思路

LangChain 的 Agent 通常包含：

- `ChatOpenAI`：聊天模型。
- `tool`：用装饰器声明工具。
- `create_tool_calling_agent`：创建支持工具调用的 Agent。
- `AgentExecutor`：负责执行 Agent loop。

你可以把 `AgentExecutor` 理解为框架版 controller。它会处理模型请求工具、执行工具、把结果交回模型这些步骤。

## 运行

```bash
python examples/03_langchain_agent/main.py
```

## 适合 LangChain 的场景

- 快速连接模型和工具。
- 使用已有 retriever、document loader、vector store。
- 做 demo 或内部工具。
- 团队已经熟悉 LangChain 生态。

## 需要注意的地方

LangChain 封装较多。遇到问题时，不要只看最外层异常，要打开 verbose 或 tracing，确认每一步的 prompt、工具调用和中间结果。

如果业务流程非常固定，LangGraph 往往比自由 Agent 更容易控制。

## 组件边界

使用 LangChain 时，建议把组件分清：

- `model`：只负责生成和工具选择。
- `prompt`：只负责说明角色、任务、边界和输出。
- `tool`：只负责执行一个明确动作。
- `retriever`：只负责检索候选知识。
- `executor`：只负责调度 Agent loop。

不要把业务权限、数据库事务、人工确认全部藏进 prompt。框架能减少样板代码，但不能替代系统设计。

## 工具装饰器注意事项

`@tool` 函数的 docstring 会成为模型理解工具的重要依据。好的 docstring 应该包含：

- 什么时候使用。
- 参数代表什么。
- 不应该什么时候使用。
- 返回结果的含义。

示例：

```python
@tool
def search_product_policy(keyword: str) -> str:
    """查询退货、保修、发票等产品政策。只在用户询问售后政策时使用。"""
```

## Callback 与调试

生产调试时要记录：

- 进入 Agent 的输入。
- 实际发送给模型的 prompt。
- 模型选择的工具。
- 工具参数。
- 工具结果。
- 每一步耗时和 token 成本。

LangChain 支持 callback 和 tracing。即使不用外部平台，也建议在本地日志里保留这些字段，否则很难判断是 prompt 问题、工具问题还是框架调度问题。

## 适合与不适合

适合 LangChain：

- 快速验证 Agent 想法。
- 组合常见工具、retriever 和模型。
- 团队接受框架抽象。
- 业务流程不是完全固定。

不适合直接用自由 Agent：

- 每一步都必须严格审批。
- 失败恢复规则复杂。
- 多个系统写操作需要事务边界。
- 合规要求必须可解释每个状态转移。

这些场景更适合 LangGraph 或自己写控制器。

## 生产建议

- 把 prompt、工具和模型配置分文件管理。
- 给工具函数写单元测试。
- 给 Agent 准备输入输出样例集。
- 开启 verbose 只适合开发环境，生产环境应使用结构化日志。
- 对高风险工具增加人工确认层，而不是让 Agent 直接执行。

## 跟着做：从零搭建 LangChain Agent

下面的代码是一个最小但完整的 LangChain Agent。它包含：定义工具 → 创建 Agent → 包装 Executor → 运行对话。所有代码可以复制到单文件 `langchain_demo.py` 直接运行。

### 环境准备

```bash
pip install langchain langchain-openai python-dotenv
```

### 完整代码

```python
"""langchain_demo.py —— 从零搭建 LangChain Agent"""
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain.agents import tool, create_tool_calling_agent, AgentExecutor
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

load_dotenv()

# ========== 1. 定义工具 ==========
@tool
def get_user_balance(user_id: str) -> str:
    """查询用户账户余额。输入 user_id，返回余额信息。只在用户明确询问余额时调用。"""
    balances = {"U001": 1520.50, "U002": 890.00, "U003": 45.00}
    balance = balances.get(user_id, 0)
    return f"用户 {user_id} 的余额为 ¥{balance:.2f}"

@tool
def transfer_funds(from_user: str, to_user: str, amount: float) -> str:
    """在用户之间转账。参数 from_user 是付款方，to_user 是收款方，amount 是金额。
    只在用户明确要求转账时才调用。转账前应展示详情并请求用户再次确认。"""
    if amount <= 0:
        return "错误：转账金额必须大于零"
    return f"已从 {from_user} 向 {to_user} 转账 ¥{amount:.2f}（模拟执行）"

@tool
def get_transaction_history(user_id: str, limit: int = 5) -> str:
    """查询用户的交易记录。只在用户问"记录""历史""明细"时调用。"""
    history = [
        {"date": "2026-06-01", "type": "收入", "amount": 500},
        {"date": "2026-06-02", "type": "支出", "amount": -120},
        {"date": "2026-06-03", "type": "收入", "amount": 200},
    ]
    return "\n".join(f"{h['date']} {h['type']} ¥{h['amount']}" for h in history[:limit])

# ========== 2. 创建模型 ==========
llm = ChatOpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    temperature=0.1,
)

# ========== 3. 组装 Agent ==========
tools = [get_user_balance, transfer_funds, get_transaction_history]

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一个银行客服助手。你可以查询余额、转账和查看交易记录。"
               "转账前必须确认收款人和金额。不确定时请询问更多信息。"),
    MessagesPlaceholder(variable_name="chat_history", optional=True),
    ("human", "{input}"),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])

agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)
executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    max_iterations=5,
    handle_parsing_errors=True,
)

# ========== 4. 运行 ==========
if __name__ == "__main__":
    print("=== LangChain Agent 演示 ===\n")

    queries = [
        "用户 U001 的余额是多少？",
        "从 U001 转 200 元到 U002，可以吗？",
        "看看 U001 最近的交易记录",
    ]

    for q in queries:
        print(f"\n>>> 用户: {q}")
        result = executor.invoke({"input": q})
        print(f"<<< Agent: {result['output']}\n")
```

### 运行结果预期

```text
>>> 用户: 用户 U001 的余额是多少？
[verbose: tool_call get_user_balance("U001")]
<<< Agent: 用户 U001 的余额为 ¥1520.50

>>> 用户: 从 U001 转 200 元到 U002，可以吗？
[verbose: tool_call transfer_funds("U001", "U002", 200)]
<<< Agent: 已从 U001 向 U002 转账 ¥200.00（模拟执行）

>>> 用户: 看看 U001 最近的交易记录
[verbose: tool_call get_transaction_history("U001", 5)]
<<< Agent: 以下是 U001 最近的交易记录：...
```

### 关键参数解释

| 参数 | 作用 | 建议值 |
|------|------|--------|
| `max_iterations` | 最大工具调用轮数 | 生产环境 5-10，过长浪费 token |
| `handle_parsing_errors` | 模型输出格式不对时自动重试 | 开发环境 True，生产应记录 |
| `verbose` | 打印中间步骤 | 开发 True，生产 False |
| `temperature` | 模型随机性 | 工具调用场景建议 0-0.3 |

## 自定义 Callback：记录 Token 和工具调用

LangChain 的 Callback 机制可以在 Agent 每一步执行前后插入逻辑。下面实现一个记录 token 消耗和工具调用的 Callback。

```python
"""token_logging_callback.py —— 自定义 Callback"""
import time
from langchain.callbacks.base import BaseCallbackHandler


class TokenAndToolLogger(BaseCallbackHandler):
    """记录每次 LLM 调用的 token 消耗和工具调用"""

    def __init__(self):
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.tool_calls_log: list[dict] = []
        self.steps: list[dict] = []

    def on_llm_start(self, serialized: dict, prompts: list[str], **kwargs):
        self._current_step_start = time.time()
        self._current_prompt_len = sum(len(p) for p in prompts)

    def on_llm_end(self, response, **kwargs):
        elapsed = time.time() - self._current_step_start

        # 提取 token 用量
        usage = response.llm_output.get("token_usage", {}) if response.llm_output else {}
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)

        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens

        # 记录工具调用
        tool_calls = []
        if response.generations and response.generations[0]:
            msg = response.generations[0][0].message
            if hasattr(msg, "tool_calls") and msg.tool_calls:
                tool_calls = [
                    {"name": tc["name"], "args": tc["args"]}
                    for tc in msg.tool_calls
                ]

        self.steps.append({
            "step": len(self.steps) + 1,
            "elapsed_ms": round(elapsed * 1000),
            "prompt_len": self._current_prompt_len,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "tool_calls": tool_calls,
        })

    def on_tool_start(self, serialized: dict, input_str: str, **kwargs):
        self._tool_name = serialized.get("name", "unknown")

    def on_tool_end(self, output: str, **kwargs):
        self.tool_calls_log.append({
            "tool": self._tool_name,
            "output_len": len(output),
            "success": "错误" not in output and "error" not in output.lower(),
        })

    def get_summary(self) -> str:
        """生成消耗摘要"""
        total_tokens = self.total_prompt_tokens + self.total_completion_tokens
        return (
            f"=== Agent 调用摘要 ===\n"
            f"总步骤: {len(self.steps)}\n"
            f"Prompt tokens: {self.total_prompt_tokens}\n"
            f"Completion tokens: {self.total_completion_tokens}\n"
            f"总 tokens: {total_tokens}\n"
            f"工具调用次数: {len(self.tool_calls_log)}\n"
            f"工具列表: {[t['tool'] for t in self.tool_calls_log]}"
        )

    def get_timeline(self) -> list[dict]:
        """返回按步骤的时间线和 token 消耗"""
        return self.steps


# ========== 使用方式 ==========
if __name__ == "__main__":
    logger = TokenAndToolLogger()

    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,
        max_iterations=5,
        callbacks=[logger],  # 注入 Callback
    )

    result = executor.invoke({"input": "查询 U001 的余额，然后查看他的交易记录"})
    print(logger.get_summary())
    print("\n时间线:")
    for step in logger.get_timeline():
        print(f"  Step {step['step']}: {step['elapsed_ms']}ms, "
              f"prompt={step['prompt_tokens']}t, completion={step['completion_tokens']}t, "
              f"tools={[t['name'] for t in step['tool_calls']]}")
```

### 为什么要自己写 Callback

| 现成方案 | 局限 |
|----------|------|
| LangSmith / LangFuse | 需要外部服务、网络依赖、可能收费 |
| `verbose=True` | 仅控制台输出，无法结构化分析 |
| 自定义 Callback | 可写入本地日志、数据库、监控系统 |

即使是开发环境，也建议用自定义 Callback 替代 `verbose=True`——它能产生结构化日志，方便后续分析和告警。

## 常见问题排查速查表

| 现象 | 可能原因 | 排查方法 |
|------|---------|---------|
| Agent 不调用工具，直接回答 | prompt 里角色定义太强，模型认为自己就该直接答 | 在 system prompt 中加入"遇到查询类问题必须调用工具" |
| Agent 反复调用同一个工具 | 工具返回值不够明确，模型认为信息不足 | 检查工具返回值是否结构化，是否包含"未找到"等兜底信息 |
| `max_iterations` 耗尽 | 工具死循环或模型无法完成目标 | 打印每轮的 tool_calls 和 tool_results，定位卡在哪一步 |
| 工具参数传错（如 str 传成 None） | docstring 描述不够精确 | 在 docstring 中明确每个参数的类型、示例和必填性 |
| `handle_parsing_errors=True` 仍报错 | 模型输出格式严重错误 | 降级处理：捕获异常后手动构造 tool response |
| 多轮对话后 prompt 暴涨 | `agent_scratchpad` 未清理历史 tool 消息 | 在 AgentExecutor 外手动管理 `chat_history` 长度 |
| 工具函数抛出未捕获异常 | 工具内缺少 try/except | 给每个 `@tool` 函数添加顶层 try/except，返回标准错误格式 |
| Agent 拒绝执行高风险操作 | prompt 约束生效，正常行为 | 如果需要放松，在 prompt 中加入"转账前展示详情并请用户确认"代替直接拒绝 |

### 最小调试流程

```text
1. 检查工具 docstring → 每个工具描述要包含"什么时候用"和"什么时候不用"
2. 打印 system prompt → 确认角色职责清晰
3. 开启 verbose 跑一遍 → 观察每一步的 tool_call 参数和 tool_result
4. 检查 token 日志 → 确认没有暴涨
5. 用硬编码查询跑一遍 → 排除 API 和网络问题
```
