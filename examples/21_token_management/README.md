# Token 管理与上下文预算

基于 tiktoken 的精确 token 计数与上下文预算管理，在长对话/大工具结果场景自动截断以确保在模型上下文窗口内。

## 功能

- `TokenCounter` — 封装 tiktoken，支持单文本和 OpenAI 消息格式 token 计数
- `ContextBudget` — 预算管理器，超限时自动逐条裁剪消息（保留 system + 最近消息）
- `_truncate_text()` — 单条消息截断，保留前 N 个 token
- `check()` — 预算状态检查，返回使用量/剩余/超限标志/百分比

## 安装依赖

```bash
pip install tiktoken
```

## 运行

```bash
python examples/21_token_management/main.py
```

## 关键点

1. 使用 `cl100k_base` 编码（与 GPT-4/DeepSeek 一致），可通过 `TIKTOKEN_ENCODING` 环境变量覆盖
2. `count_messages()` 按 OpenAI 计费规则估算（每条消息 +4 token 开销）
3. 截断策略：保留 system → 从新到旧保留其他消息 → 最后一条消息内容截断
4. `reserve_for_reply` 参数为模型回复预留下 token 空间
