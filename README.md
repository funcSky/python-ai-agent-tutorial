# Python AI Agent 中文开发教程

这是一套面向 Python 开发者的 AI Agent 中文教程。除代码、API 名称和关键专业名词外，正文尽量使用中文。

## 学习目标

- 理解 AI Agent、tool calling、memory、RAG、planning、multi-agent 的核心概念。
- 使用纯 Python 从零实现一个最小 Agent。
- 使用 DeepSeek API 构建工具调用 Agent。
- 使用 LangChain 构建框架式 Agent。
- 使用 LangGraph 构建可控、可恢复的工作流 Agent。
- 学会调试、评估、安全控制和部署 Agent 应用。
- 掌握 Prompt 工程与结构化输出的生产级用法。
- 实现流式处理，提升用户交互体验。
- 理解 Embedding 与向量数据库在 Agent 中的应用。
- 建立可观测性体系：日志、追踪与指标监控。
- 设计健壮的错误处理、重试与降级机制。
- 掌握成本优化策略：缓存、模型分级、token 控制。
- 了解 Agent 协议标准（MCP、A2A）与主流框架全景。

## 教程完整度分析

这套教程的章节覆盖面比较完整，已经包含 Agent 开发的主干知识：Agent loop、工具调用、记忆、RAG、多 Agent、评估、安全和部署。原始版本更适合作为学习提纲；补充后的版本进一步加入了生产开发需要考虑的内容，例如需求边界、模型选择、上下文工程、状态管理、权限分级、可观测性、评估集、成本控制和上线检查。

学习时请把 Agent 当作一个普通软件系统来设计，而不是只把它看成一次模型调用。可靠 Agent 的关键不只是模型能力，还包括清晰的工具协议、可恢复的状态、可审计的日志、可回放的测试和失败时的控制边界。

## 在线学习版

本项目提供一个静态在线课程入口。它不是 Markdown 下载页，而是可以直接在浏览器里学习的零基础课程：每个模块包含白话解释、跟做步骤、命令、预期结果、常见错误、练习和进阶方向。

如果你完全没有代码基础，先学习网页版里的 `00A` 到 `00E` 编程预备篇：电脑和命令行、Python 最小基础、JSON/API key、读懂报错、修改代码。完成后再进入 Agent 正课。

## 适合谁

- **绝对零基础**：从网页版 `00A` 到 `00G` 开始，先学命令行、Python、JSON/API Key、报错阅读和第一次调用 AI。
- **Python 基础学习者**：从 `docs/00-学习路线.md` 的阶段 1 开始，边读边运行示例。
- **Agent 初学者**：可跳过编程预备篇，重点完成模型工具调用、RAG、评估、安全和部署路线。

## 五阶段学习路线

1. **阶段 0：编程预备**：命令行、Python 最小基础、JSON/API Key、读懂报错、修改代码。
2. **阶段 1：Agent 基础**：Agent loop、工具注册、统一返回格式、停止条件。
3. **阶段 2：模型与工具调用**：DeepSeek Chat Completions、tool schema、LangChain、LangGraph、框架选型。
4. **阶段 3：知识库与 RAG**：文档摄取、chunk、embedding、向量检索、引用、RAG 评估和调试。
5. **阶段 4：生产级 Agent**：memory、多 Agent、评估、安全、观测、成本、限流、部署、CI/CD、Capstone。

示例分三类使用：**无 API Key** 示例先跑通核心原理；**需要 API Key** 示例接入 DeepSeek；**可选外部服务** 示例用于 ChromaDB、Redis、Slack、Docker 等生产化扩展。

完整阶段目标、课程能力地图、自测问题、评分 Rubric 和 Capstone 验收清单见 [学习路线](docs/00-学习路线.md)。

## 本地验证

```bash
python -m unittest tests/test_deepseek_migration.py tests/test_examples.py tests/test_course_integrity.py -v
find examples tests -name '*.py' -print0 | xargs -0 python -m py_compile
```

需要真实模型的可选验证请先配置 `DEEPSEEK_API_KEY`，再运行 DeepSeek、LangChain、LangGraph、评估、FastAPI 等示例。ChromaDB、Redis、Slack 属于可选外部服务，按对应示例 README 准备环境。

```bash
python -m http.server 8000
```

然后打开：

```text
http://localhost:8000/index.html
```

也可以直接用浏览器打开 `index.html`。网页版不需要构建步骤，不依赖外部 CDN，优先兼容 PC 端阅读，同时保留移动端基本可用性。

## 目录

1. [学习路线](docs/00-学习路线.md)
2. [AI Agent 基础概念](docs/01-AI-Agent基础概念.md)
3. [纯 Python 从零实现 Agent](docs/02-纯Python从零实现Agent.md)
4. [DeepSeek Agent 实战](docs/03-DeepSeek-Agent实战.md)
5. [LangChain Agent 实战](docs/04-LangChain-Agent实战.md)
6. [LangGraph 工作流 Agent](docs/05-LangGraph工作流Agent.md)
7. [工具调用与函数设计](docs/06-工具调用与函数设计.md)
8. [记忆系统](docs/07-记忆系统.md)
9. [RAG 知识库 Agent](docs/08-RAG知识库Agent.md)
10. [多 Agent 协作](docs/09-多Agent协作.md)
11. [评估调试与安全](docs/10-评估调试与安全.md)
12. [部署与工程化](docs/11-部署与工程化.md)
13. [Prompt 工程入门](docs/12-Prompt工程入门.md)
14. [结构化输出](docs/13-结构化输出.md)
15. [流式处理](docs/14-流式处理.md)
16. [Embedding 与向量数据库](docs/15-Embedding与向量数据库.md)
17. [可观测性与追踪](docs/16-可观测性与追踪.md)
18. [错误处理与重试](docs/17-错误处理与重试.md)
19. [成本优化](docs/18-成本优化.md)
20. [Agent 协议与标准](docs/19-Agent协议与标准.md)
21. [Agent 框架全景](docs/20-Agent框架全景.md)
22. [Docker部署实战](docs/21-Docker部署实战.md)
23. [综合实战](docs/22-综合实战：从零构建智能客服Agent.md)
24. [CI-CD与自动化测试](docs/23-CI-CD与自动化测试.md)
25. [Python异步编程](docs/24-Python异步编程：Agent必备.md)
26. [Token与上下文窗口管理](docs/25-Token与上下文窗口管理.md)
27. [API限流与配额管理](docs/26-API限流与配额管理.md)
28. [Prompt注入防御](docs/27-Prompt Injection 防护实战.md)
29. [故障排查指南](docs/28-Agent故障排查手册.md)
30. [术语表与速查手册](docs/29-术语表与速查手册.md)
31. [Agent自我反思与优化](docs/30-Agent自我反思与优化.md)
32. [国产大模型生态与选型](docs/31-国产大模型生态与选型.md)

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

如果运行 DeepSeek、LangChain 或 LangGraph 示例，需要在 `.env` 中配置：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## 示例项目

- `examples/01_pure_python_agent`：不依赖模型 API 的最小 Agent loop。
- `examples/02_deepseek_sdk_agent`：DeepSeek 工具调用 Agent。
- `examples/03_langchain_agent`：LangChain 工具 Agent。
- `examples/04_langgraph_agent`：LangGraph 状态图 Agent。
- `examples/05_rag_agent`：本地文本知识库 RAG Agent。
- `examples/06_multi_agent`：多 Agent 协作示例（已升级为真实 LLM 多 Agent，含 Supervisor/Pipeline/Debate 模式）。
- `examples/07_streaming_agent`：流式输出 + 工具调用，展示打字机效果的实时交互 Agent。
- `examples/08_structured_output`：结构化输出实战，JSON 模式分类器与 Schema 约束。
- `examples/09_rag_with_embeddings`：真 RAG 实现，结合 Embedding 与向量数据库的知识检索 Agent。
- `examples/10_human_in_loop`：人工确认流程，在关键操作前暂停等待人工审批。
- `examples/11_logging_tracing`：日志与追踪，完整记录每次模型调用和工具执行的链路。
- `examples/12_error_retry`：错误处理与重试机制，含指数退避和优雅降级策略。
- `examples/13_evaluation`：评估框架，批量测试用例与自动化评分。
- `examples/14_customer_service`：综合客服 Agent，整合多轮对话、知识库与工单系统。
- `examples/15_async_agent`：异步 Agent 实战，使用 asyncio 实现并发工具调用与超时控制。
- `examples/16_fastapi_agent`：FastAPI Agent 服务，将 Agent 封装为 REST API 并支持流式 SSE 推送。
- `examples/17_chromadb_rag`：ChromaDB RAG 实战，使用向量数据库构建持久化知识检索 Agent。
- `examples/18_model_router`：模型路由器，根据任务复杂度动态选择不同模型，优化成本与效果。
- `examples/19_sqlite_memory`：SQLite 记忆系统，用关系数据库实现持久化长期记忆管理。
- `examples/20_prompt_ab_test`：Prompt A/B 测试框架，对比不同提示词效果的自动化评估工具。
- `examples/21_token_management`：Token 管理与成本控制实战，预算追踪、自动裁剪与用量告警。
- `examples/22_rate_limiter`：API 限流器实战，令牌桶算法、并发控制与配额管理。
- `examples/23_langgraph_checkpoint`：LangGraph 检查点，实现工作流状态的持久化保存与断点恢复。
- `examples/24_websocket_agent`：WebSocket Agent，实时双向通信的流式 Agent 交互。
- `examples/25_model_fallback`：模型降级与回退，主模型不可用时自动切换到备用模型。
- `examples/26_langchain_callbacks`：LangChain 回调系统，自定义回调实现日志、监控与成本追踪。
- `examples/27_slack_bot`：Slack Bot Agent，将 AI Agent 接入 Slack 工作区实现智能消息回复。

## 生产开发地图

真正上线前，建议按这个顺序检查：

1. 明确任务边界：Agent 能做什么，不能做什么，什么时候交给人工。
2. 设计工具协议：工具名、参数 schema、返回结构、错误格式和权限级别。
3. 管理上下文：系统指令、用户输入、工具结果、记忆和外部文档要分层处理。
4. 固定停止条件：最大步骤数、最大耗时、最大成本、最大工具调用次数。
5. 建立评估集：覆盖正常、边界、对抗、权限和失败恢复样例。
6. 接入可观测性：记录每一步模型输入输出、工具调用、耗时、成本和错误。
7. 做安全控制：密钥隔离、工具白名单、人工确认、沙箱和审计日志。
8. 灰度发布：先离线回放，再内部试用，最后小流量上线。

## 官方资料

- DeepSeek API 文档：https://api-docs.deepseek.com/
- DeepSeek function calling 文档：https://api-docs.deepseek.com/guides/function_calling
- LangChain 文档：https://python.langchain.com/docs/
- LangGraph 文档：https://langchain-ai.github.io/langgraph/
