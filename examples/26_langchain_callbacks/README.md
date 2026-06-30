# LangChain Callbacks — 全链路可观测 + Token/工具/耗时统计

自定义 Callback 系统，实时打印 Agent 执行过程并记录 JSON 日志。不依赖 LangChain 也可独立运行。

## 功能

- **LLM 回调**: `on_llm_start` / `on_llm_end` / `on_llm_error` — 记录 model、prompt、token 消耗、耗时、成本估算
- **工具回调**: `on_tool_start` / `on_tool_end` / `on_tool_error` — 记录工具名、参数、结果、耗时
- **Chain 回调**: `on_chain_start` / `on_chain_end` — 记录整个 Agent 链的边界
- **实时打印**: 终端彩色输出每一步的执行状态
- **JSON 日志**: 每个事件追加一行 JSON Lines，便于后续分析
- **统计面板**: 执行完毕后输出累计统计（调用次数、总耗时、token、成本）
- **成本估算**: 基于 DeepSeek 价格自动计算 ~$0.14/1M input, ~$0.28/1M output
- **兼容 LangChain**: 可传入 `AgentExecutor(callbacks=[callback])`

## 安装依赖

```bash
pip install python-dotenv
```

独立运行无需 langchain。如需集成 LangChain AgentExecutor，额外安装 `pip install langchain langchain-openai`。

## 运行

```bash
# 直接运行模拟演示
python examples/26_langchain_callbacks/main.py

# 关闭实时打印，只看统计
VERBOSE=0 python examples/26_langchain_callbacks/main.py

# 自定义日志目录
CALLBACK_LOG_DIR=/tmp/agent_logs python examples/26_langchain_callbacks/main.py
```

## 集成到 LangChain Agent

```python
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_openai import ChatOpenAI

callback = TelemetryCallback()

llm = ChatOpenAI(model="deepseek-chat", ...)
executor = AgentExecutor(
    agent=create_tool_calling_agent(llm, tools, prompt),
    tools=[...],
    callbacks=[callback],  # ← 注入回调
)

result = executor.invoke({"input": "..."})
callback.print_summary()
```

## 关键点

1. **零依赖**: 独立实现 Callback 接口，不依赖 langchain 即可运行演示
2. **JSON Lines**: 每行一条 JSON，方便 `jq` / `grep` / Python 分析
3. **成本估算**: 实时计算每步 LLM 调用成本
4. **生产扩展**: 可接 LangSmith / LangFuse 等外部追踪平台
