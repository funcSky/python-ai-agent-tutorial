# Token 与上下文窗口管理

> 目标：搞懂 token 本质，学会用 tiktoken 精确计数，掌握上下文压缩策略，写出不超限的 Agent。

## 1. 什么是 Token

Token 是 LLM 阅读文本的基本单位，不是字符也不是词，而是 BPE（Byte Pair Encoding）子词。

### BPE 通俗解释

高频常见组合整词编码，罕见部分拆开：

```text
英文: "The agent is running quickly"
  The → 1t | agent → 1t | is → 1t | runn → 1t | ing → 1t | quick → 1t | ly → 1t
  总共 7 token

中文: "人工智能代理正在运行"
  人工 → 1t | 智能 → 1t | 代理 → 1t | 正在 → 1t | 运行 → 1t
  总共 5 token
```

关键规律：
- 常见词 token 更少（更省），罕见词/乱码暴涨。
- 空格、换行、特殊符号全占 token。
- 英文：1 token ≈ 0.75 词 ≈ 4 字符；中文：1 token ≈ 1-2 汉字。

### 为什么 Agent 必须关心 Token

普通聊天只关心单轮。Agent 每轮都把整段历史重发给模型：

```text
Round 1: System(500t) + User(50t)                           =  550 输入
Round 2: 上轮全部 + Assistant(200t) + Tool(300t) + User(30t) = 1080 输入
Round 3: ... 更多历史 ...                                    = 1800 输入
Round 5: 超限 ❌
```

每多一轮上下文翻倍，不管理就超限截断。

## 2. tiktoken 安装和使用

```bash
pip install tiktoken
```

### 基本用法

```python
import tiktoken

enc = tiktoken.encoding_for_model("gpt-4")
tokens = enc.encode("The AI agent is processing your request.")
print(len(tokens))  # 8
print(enc.decode(tokens))  # 原文还原
```

### 不同模型编码器

```python
enc = tiktoken.encoding_for_model("gpt-4")      # GPT-4/3.5
enc = tiktoken.encoding_for_model("gpt-4o")     # GPT-4o (o200k_base)
enc = tiktoken.get_encoding("cl100k_base")      # Claude / DeepSeek 近似

# 不支持时手动指定
enc = tiktoken.get_encoding("o200k_base")
```

### 精确计算消息 Token

```python
def count_message_tokens(messages: list[dict], model="gpt-4") -> int:
    enc = tiktoken.encoding_for_model(model)
    total = 0
    for msg in messages:
        total += 4  # 每条消息固定开销
        for key, value in msg.items():
            total += len(enc.encode(str(value)))
    total += 2  # 结束标记
    return total

msgs = [
    {"role": "system", "content": "你是客服助手。"},
    {"role": "user", "content": "订单到哪了？"},
]
print(count_message_tokens(msgs))
```

## 3. Token 消耗估算

### 单次 Agent 执行预算

```text
输入: System Prompt(800t) + 历史(600t) + 工具返回(400t) + 用户(50t) = 1850t
输出: 思考+tool_call(200t) + 最终回答(300t)                       =  500t
合计: 2350 token

成本 (DeepSeek V3: 输入 $0.27/M, 输出 $1.10/M):
  输入: 1850 / 1M × $0.27 = $0.0005
  输出:  500 / 1M × $1.10 = $0.00055
  单次: $0.00105 → 日 10K 次 = $10.5/天 ≈ $315/月
```

### Token 预算管理器

```python
from dataclasses import dataclass
import tiktoken

@dataclass
class TokenBudget:
    model: str
    input_price: float   # $/1M tokens
    output_price: float
    max_input: int
    used_input: int = 0
    used_output: int = 0

    def count(self, text: str) -> int:
        return len(tiktoken.encoding_for_model(self.model).encode(text))

    def can_fit(self, text: str) -> bool:
        return self.used_input + self.count(text) <= self.max_input

    def charge_input(self, t: int):  self.used_input += t
    def charge_output(self, t: int): self.used_output += t

    @property
    def cost(self) -> float:
        return (self.used_input/1e6*self.input_price
                + self.used_output/1e6*self.output_price)

    def summary(self) -> str:
        return (f"输入: {self.used_input}/{self.max_input}t | "
                f"输出: {self.used_output}t | 费用: ${self.cost:.5f}")
```

## 4. 各模型上下文窗口限制

| 模型 | 上下文窗口 | 输出上限 | 价格 (输入/输出 $/1M) |
|------|-----------|---------|----------------------|
| GPT-4o | 128K | 16K | $2.50 / $10.00 |
| GPT-4o-mini | 128K | 16K | $0.15 / $0.60 |
| Claude 3.5 Sonnet | 200K | 8K | $3.00 / $15.00 |
| Claude 3 Haiku | 200K | 4K | $0.25 / $1.25 |
| DeepSeek V3 | 128K | 8K | $0.27 / $1.10 |
| DeepSeek R1 | 128K | 8K | $0.55 / $2.19 |
| Gemini 2.0 Flash | 1M | 8K | $0.10 / $0.40 |
| Qwen-Max | 32K | 8K | $0.40 / $1.20 |
| Llama 3 70B | 8K | 4K | $0.59 / $0.79 |

注意：越接近窗口上限，模型注意力越分散（"lost in the middle"），答案质量下降。建议不超过窗口的 70-80%。

## 5. 上下文压缩策略

### 5.1 滑动窗口（最简单）

```python
def sliding_window(messages: list[dict], max_msgs=20) -> list[dict]:
    if len(messages) <= max_msgs:
        return messages
    system = [m for m in messages if m["role"] == "system"]
    others = [m for m in messages if m["role"] != "system"]
    return system + others[-(max_msgs - len(system)):]
```

优点零成本，缺点丢中间关键信息。

### 5.2 摘要压缩（长对话推荐）

```python
async def compress_history(messages: list[dict], llm_call) -> list[dict]:
    split = len(messages) * 2 // 3
    old, recent = messages[:split], messages[split:]

    text = "\n".join(f"[{m['role']}]: {m['content'][:300]}" for m in old)
    summary = await llm_call(
        "用不超过 200 字总结以下对话的关键信息（需求、操作、待解决问题）：\n" + text
    )
    return [{"role": "system", "content": f"历史摘要：{summary}"}] + recent
```

保留语义，但丢失精确细节。适合 > 20 轮对话。

### 5.3 工具结果截断

工具返回经常过大——搜索 20 条、日志数千行。

```python
MAX_TOOL_CHARS = 2000

def truncate_result(text: str, max_chars=MAX_TOOL_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n...(已截断，原始 {len(text)} 字符)"
```

### 5.4 分层上下文（最推荐）

分热/温/冷三层，不要全塞进 prompt：

```text
热存储（每次必带）：system prompt、当前任务、上一轮结果
温存储（有空间就带）：最近 3 轮详情、完整工具返回
冷存储（按需检索）：历史摘要、知识库片段、用户画像
```

```python
class LayeredContext:
    def __init__(self):
        self.hot: list[dict] = []
        self.warm: list[dict] = []

    def build_prompt(self, max_tokens: int) -> list[dict]:
        result = list(self.hot)
        remaining = max_tokens - count_tokens(result)
        for msg in self.warm:
            t = count_tokens([msg])
            if t <= remaining:
                result.append(msg); remaining -= t
            else:
                break
        return result
```

### 策略选择指南

| 场景 | 策略 | 原因 |
|------|------|------|
| < 10 轮 | 不压缩 | 上下文还小 |
| 10-30 轮 | 滑动窗口 | 简单可靠 |
| > 30 轮 | 摘要+滑动窗口 | 保留语义 |
| RAG 场景 | 分层上下文 | 知识库不能全塞 |
| 高频工具 | 工具结果截断 | 返回过大 |

## 6. 实战：完整 Token 管理器

```python
import tiktoken
from typing import Optional

class TokenManager:
    def __init__(self, model: str, max_context: int, safety_margin=0.8):
        self.encoder = tiktoken.encoding_for_model(model)
        self.max_context = max_context
        self.soft_limit = int(max_context * safety_margin)
        self.total_input = 0
        self.total_output = 0

    def count(self, text: str) -> int:
        return len(self.encoder.encode(text))

    def count_messages(self, messages: list[dict]) -> int:
        total = 0
        for msg in messages:
            total += 4
            for v in msg.values():
                total += len(self.encoder.encode(str(v)))
        return total + 2

    def can_add(self, messages: list[dict], new_text: str) -> bool:
        return self.count_messages(messages) + self.count(new_text) <= self.soft_limit

    def fit(self, messages: list[dict], max_tokens: Optional[int] = None) -> list[dict]:
        limit = max_tokens or self.soft_limit
        system = [m for m in messages if m["role"] == "system"]
        others = [m for m in messages if m["role"] != "system"]
        result = list(system)
        current = self.count_messages(result)
        for msg in reversed(others):
            t = self.count_messages([msg])
            if current + t > limit:
                break
            result.insert(len(system), msg)
            current += t
        return result

    def record(self, input_t: int, output_t: int):
        self.total_input += input_t
        self.total_output += output_t

    def status(self) -> str:
        return (f"📊 输入: {self.total_input}t | 输出: {self.total_output}t | "
                f"窗口: {self.max_context} (软限制: {self.soft_limit})")


# 使用
mgr = TokenManager("gpt-4", 128000)
msgs = [{"role": "system", "content": "你是客服。"},
        {"role": "user", "content": "查订单"}]
print(mgr.count_messages(msgs))
# 调用前检查
if mgr.can_add(msgs, "A10086"):
    msgs.append({"role": "user", "content": "A10086"})
else:
    msgs = mgr.fit(msgs + [{"role": "user", "content": "A10086"}])
```

## 7. 常见问题

### 问题 1：超限报错

```
Error: max context length is 128000, but your request has 135000 tokens.
```

解决：每次 LLM 调用前调用 `fit()`。

### 问题 2：截断丢失关键信息

用户在第 3 轮说了订单号，第 15 轮被截断后模型开始编造。

解决：关键信息提取到结构化变量，不要只依赖对话历史：

```python
ctx = {"order_id": "A10086", "step": "check_delivery"}
system = f"当前上下文: {json.dumps(ctx, ensure_ascii=False)}"
```

### 问题 3：tiktoken 不支持我的模型

```python
# DeepSeek / Qwen 用 cl100k_base 近似（误差 5-10%）
enc = tiktoken.get_encoding("cl100k_base")

# 或用 transformers（更准但更慢）
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("deepseek-ai/DeepSeek-V3")
count = len(tok.encode("你好"))
```

## 总结

- Token 是 BPE 子词，1 英文 token ≈ 4 字符，1 中文 ≈ 1-2 字。
- Agent 每轮重发全部历史 → token 指数增长 → 必须管理。
- tiktoken 离线快速精确计数。
- 压缩策略：滑动窗口（短）、摘要（长）、分层（RAG/多 Agent）。
- 关键信息提取到结构化变量，别只依赖对话历史。
- 留 20-30% 安全余量，避开 lost-in-the-middle。
