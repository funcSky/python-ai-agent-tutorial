# AGENTS.md — Python AI Agent 中文开发教程

> **给 AI 助手的项目说明。** 每次在此项目目录下工作时，请先阅读此文件。

## 项目概述

这是一个面向 Python 开发者的 **AI Agent 中文开发教程**，包含文档、示例代码和在线学习网页。

- **目标用户**：会 Python 基础、想系统学习 AI Agent 开发的人
- **语言**：正文中文，代码/API/术语保留英文
- **类型**：教程项目（文档 + 可运行示例 + 静态网站）

## 技术栈

- **Python 3.12+**（代码使用 `from __future__ import annotations`）
- **LLM API**：DeepSeek（OpenAI-compatible SDK）
- **框架**：LangChain ≥ 0.3.0, LangGraph ≥ 0.2.0
- **前端**：纯静态 HTML/CSS/JS（无构建步骤，无外部 CDN）
- **测试**：Python `unittest`
- **依赖管理**：`requirements.txt` + venv

## 项目结构

```
agent-score/                    # 目录名（注意：README 中未使用此名称）
├── README.md                   # 项目说明和目录
├── index.html                  # 在线课程入口（浏览器直接打开）
├── requirements.txt            # Python 依赖
├── assets/
│   ├── styles.css              # 网页样式
│   └── app.js                  # 网页交互脚本
├── docs/
│   ├── 00-学习路线.md           # 学习路线图
│   ├── 01-AI-Agent基础概念.md
│   ├── 02-纯Python从零实现Agent.md
│   ├── 03-DeepSeek-Agent实战.md
│   ├── 04-LangChain-Agent实战.md
│   ├── 05-LangGraph工作流Agent.md
│   ├── 06-工具调用与函数设计.md
│   ├── 07-记忆系统.md
│   ├── 08-RAG知识库Agent.md
│   ├── 09-多Agent协作.md
│   ├── 10-评估调试与安全.md
│   ├── 11-部署与工程化.md
│   └── superpowers/            # 项目自身的开发计划和设计文档
├── examples/
│   ├── 01_pure_python_agent/   # 纯 Python，不依赖模型 API
│   ├── 02_deepseek_sdk_agent/  # DeepSeek SDK 工具调用
│   ├── 03_langchain_agent/     # LangChain 框架
│   ├── 04_langgraph_agent/     # LangGraph 状态图
│   ├── 05_rag_agent/           # 本地 RAG 检索
│   └── 06_multi_agent/         # 多 Agent 协作（模拟）
├── tests/
│   └── test_deepseek_migration.py  # 验证 DeepSeek 环境变量一致性
└── plans/                      # 开发计划（历史记录）
```

## 核心命令

```bash
# 环境搭建
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 运行示例
python examples/01_pure_python_agent/main.py
python examples/02_deepseek_sdk_agent/main.py
python examples/03_langchain_agent/main.py
python examples/04_langgraph_agent/main.py
python examples/05_rag_agent/main.py
python examples/06_multi_agent/main.py

# 启动在线课程网页
python -m http.server 8000
# 然后打开 http://localhost:8000/index.html

# 运行测试
python -m pytest tests/ -v
# 或
python -m unittest tests/test_deepseek_migration.py
```

## 编码规范

1. **所有 Python 文件**必须以 `from __future__ import annotations` 开头
2. **环境变量**统一使用 `DEEPSEEK_` 前缀（`DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `DEEPSEEK_MODEL`），不使用 `OPENAI_` 前缀
3. **API 调用**使用 `client.chat.completions.create`（Chat Completions API），不使用 Responses API
4. **文档和注释**使用中文，代码标识符使用英文
5. **工具函数**返回统一格式：`{"ok": bool, "data": Any, "error": str | None}`
6. **网页**不依赖外部 CDN，不引入构建步骤，`index.html` 可直接在浏览器打开

## 重要注意事项

### LLM API 配置
运行 DeepSeek/LangChain/LangGraph 示例前需要创建 `.env` 文件：
```
DEEPSEEK_API_KEY=你的_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

### 不要修改的文件
- `tests/test_deepseek_migration.py` — 确保所有文档和示例统一使用 DeepSeek 环境变量名
- `docs/superpowers/` — 项目自身的设计文档和开发历史

### 已知问题
1. **缺 `.env.example`**：README 引用了但文件不存在，新开发者需手动创建
2. **缺 `.gitignore`**：`__pycache__/` 和 `.venv/` 未被忽略
3. **目录名不匹配**：目录名为 `agent-score`，但项目实际是 Agent 教程，README 未提及 "agent-score"
4. **残留 `__pycache__`**：`examples/02_openai_sdk_agent/__pycache__/` 为旧示例残留
5. **无关文件**：根目录有若干中文学习市场调研文件（`research_report.md`, `market-research-chinese-learning.md` 等），与 Agent 教程主题无关

## 学习路线

教程按以下顺序组织：
1. 基础概念 → 2. 纯 Python Agent → 3. DeepSeek 实战 → 4. LangChain → 5. LangGraph → 6-11. 进阶主题

每条路线有独立的技术栈：纯 Python（无框架）、DeepSeek SDK（OpenAI 兼容）、LangChain/LangGraph（框架式）。
