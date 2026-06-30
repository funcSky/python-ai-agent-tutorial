# 多 Agent 协作（真实 LLM 驱动）

基于 DeepSeek API 的多 Agent 协同系统，使用 Researcher / Writer / Reviewer / Supervisor 四角色架构，实现从调研、撰写、审校到最终交付的完整内容生产流水线。

## 角色架构

| 角色 | 职责 | 输入 | 输出 |
|------|------|------|------|
| **Researcher** | 主题深度调研 | 用户主题 | 结构化调研报告 |
| **Writer** | 内容创作与修订 | 调研报告 + 可选审校意见 | 面向读者的稿件 |
| **Reviewer** | 质量审校与评分 | 稿件 + 调研报告 | JSON 结构（通过/不通过 + 评分 + 问题 + 建议） |
| **Supervisor** | 流程协调与最终合并 | 各阶段产出 | 完整交付文档 + 协同统计 |

## 协同流程

```
用户输入主题
    │
    ▼
[Phase 1] Researcher 调研 ← DeepSeek API
    │
    ▼
[Phase 2] Writer 撰写初稿 ← DeepSeek API
    │
    ▼
[Phase 2] Reviewer 审校 ← DeepSeek API
    │                    ┌──────────────────┐
    ├── 通过 ──────────▶ │ 进入 Phase 3      │
    │                    └──────────────────┘
    │                    ┌──────────────────┐
    └── 不通过 ────────▶ │ Writer 修订       │
         (最多 3 轮)     │ Reviewer 再审     │──▶ 通过 或 达到上限
                         └──────────────────┘
    │
    ▼
[Phase 3] Supervisor 合并 → 最终交付物
```

## 前置条件

1. 项目根目录已配置 `.env` 文件，包含 DeepSeek API 配置：

```env
DEEPSEEK_API_KEY=sk-xxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

2. 已安装依赖：

```bash
pip install python-dotenv openai
```

## 运行

```bash
python examples/06_multi_agent/main.py
```

程序会提示输入任务主题（回车使用默认主题："如何构建一个高效可靠的 AI Agent 系统"），然后依次执行调研、撰写、审校（含可能的修订循环）、最终合并。

## 输出示例

运行结束后，程序会打印：

1. **完整协同过程日志** — 每个 Agent 的执行状态、输出长度、审校评分与问题列表
2. **最终交付物** — Supervisor 合并生成的完整文档
3. **协同统计** — 修订轮次、审校评分、各阶段字符数

## 配置参数

在 `main.py` 顶部可调整：

- `MAX_REVISION_ROUNDS = 3` — 最大修订轮次，防止无限循环
- `TEMPERATURE = 0.7` — LLM 生成温度（审校时自动降为 0.3）

## 设计要点

- 每个 Agent 有独立的 system prompt，精确定义角色职责和输出格式
- Supervisor 不参与内容生成，仅负责流程控制：分配任务 → 收集结果 → 判断是否需要重做 → 合并输出
- 最大轮次限制防止修订死循环，超限后使用当前版本继续
- 审校员使用结构化 JSON 输出保证评估结果可解析，回退机制处理 JSON 解析失败
- 所有 Agent 调用经过统一的 `call_llm` 封装，便于统一错误处理和日志
