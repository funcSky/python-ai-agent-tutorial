# Agent 故障排查手册

> 目标：建立系统化诊断流程，覆盖 Agent 开发中最常见的 12 类故障，每个问题都提供症状→原因→排查→修复的完整路径。

## 1. 诊断流程

```
┌──────────────────────────────────────────────┐
│  1. 观察症状 → 复现问题                      │
│  2. 开启详细日志 → 定位错误来源              │
│  3. 隔离变量 → 确认根因                      │
│  4. 应用修复 → 验证                          │
│  5. 添加回归测试 → 防止复发                  │
└──────────────────────────────────────────────┘
```

### 通用诊断开关

```python
import logging
import os

# 开启详细日志
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
os.environ["LANGCHAIN_VERBOSE"] = "true"
os.environ["LANGCHAIN_TRACING_V2"] = "true"
```

---

## 2. 十二个常见问题

### 问题 1: Agent 不调用工具 — "一直空谈不干活"

**症状**: LLM 一直输出文本，不调用任何 tool。即使问题明确需要工具。

**原因**:
- tool 描述不够清晰，LLM 不知道有这个能力
- tool 的 function name 或参数 schema 有误
- system prompt 没有说明何时应该使用工具
- 模型 temperature 过高导致输出不稳定

**排查**:
```python
# 打印发给 LLM 的完整 messages
for i, msg in enumerate(messages):
    print(f"[MSG {i}] role={msg['role']}")
    if msg.get("tool_calls"):
        print(f"  tool_calls: {msg['tool_calls']}")
    if msg.get("content"):
        print(f"  content: {msg['content'][:200]}")
```

**修复**:
```python
# ✅ 清晰、具体的工具描述
TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_orders",
        "description": "根据用户ID查询最近的订单列表。当用户询问订单状态、物流、退款时必须调用此工具。",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "string",
                    "description": "用户ID（必填），通常为6位数字"
                }
            },
            "required": ["user_id"]
        }
    }
}

# ✅ System prompt 明确工具使用时机
SYSTEM_PROMPT = """你是一个客服助手。
规则：
- 查询订单 → 必须用 search_orders
- 查询天气 → 必须用 get_weather
- 计算 → 必须用 calculate
- 只有问候/闲聊可以不用工具直接回复"""
```

### 问题 2: Agent 调错工具 — "张冠李戴"

**症状**: 每次都调了工具，但参数不对或调了错误工具，导致反复重试。

**原因**:
- 两个工具的 description 过于相似
- 参数名语义模糊（如 `query` vs `keyword`）
- 工具太多（>10），LLM 选择困难

**排查**:
```python
# 打印每个工具调用的参数
def log_tool_call(name: str, args: dict) -> None:
    print(f"🔧 {name}({json.dumps(args, ensure_ascii=False)})")

# 分析是否总是调错某个工具
# 统计 tool_call 分布
```

**修复**:
```python
# ✅ 区分相似工具
TOOLS = [
    {"function": {"name": "search_by_keyword",   # 全文搜索
                  "description": "全文搜索知识库文章，用于概念模糊的查询"}},
    {"function": {"name": "search_by_order_id",  # 精确查询
                  "description": "通过订单号精确查找，需要完整订单号如 'A12345'"}},
]

# ✅ 给 system prompt 加路由规则
ROUTING = """工具选择规则：
- 收到完整订单号(如A10086) → search_by_order_id
- 收到模糊关键词(如"最近的订单") → search_by_keyword
- 不确定时 → 先 search_by_keyword 缩小范围"""
```

### 问题 3: Agent 循环不停 — "永远跑不完"

**症状**: Agent 在工具调用循环中无限迭代，直到 max_steps 耗尽或 API 配额用光。

**原因**:
- 工具返回结果模糊，LLM 反复尝试不同参数
- tool result 与 LLM 预期不符，LLM 认为"失败了需要重试"
- 缺少终止条件判断

**排查**:
```python
step_log: list[str] = []

for step in range(MAX_STEPS):
    step_info = f"[Step {step}] tool={tool_name}, args={args}, result={result[:80]}"
    step_log.append(step_info)

    # 循环检测
    recent = step_log[-5:]
    if len(recent) >= 3 and len(set(recent)) <= 2:
        print("⚠️ 检测到重复调用模式，强制终止")
        break
```

**修复**:
```python
# ✅ 1. 加入 step 限制
MAX_STEPS = 8  # 宁可少而快

# ✅ 2. 循环检测提前终止
seen_calls: dict[str, int] = {}  # f"{tool}:{args}" → count

call_key = f"{tool_name}:{json.dumps(args, sort_keys=True)}"
seen_calls[call_key] = seen_calls.get(call_key, 0) + 1
if seen_calls[call_key] >= 3:
    print("⛔ 同一调用重复3次，强制退出")
    break

# ✅ 3. system prompt 给明确的"够了"信号
SYSTEM_PROMPT = """当你收集到足够信息后，必须直接给出最终答案。
如果工具返回相同结果两次，不要再重试——基于已有信息回答。"""
```

### 问题 4: 答案编造 (Hallucination) — "一本正经瞎说"

**症状**: LLM 给出的答案中包含不存在的函数、虚构的数据、编造的 URL。

**原因**:
- 回答依赖 LLM 参数化知识而非工具返回结果
- system prompt 没有要求"不知道就说不知道"
- temperature 设置过高

**排查**:
```python
# 对比工具返回 vs LLM 最终回复
assert tool_returned_data is not None
final_answer = llm_response.content
# 人工抽查：答案中的数据是否来自工具返回值？
```

**修复**:
```python
# ✅ 明确的知识边界
SYSTEM_PROMPT = """规则：
- 只能基于工具返回的数据回答
- 工具没有返回的信息，回复"我目前没有这个数据"
- 不要推测、不要编造、不要猜测
- 如果数据看起来有问题，请求用户确认"""

# ✅ 低温度
TEMPERATURE = 0.0  # 事实型任务用 0

# ✅ 答案溯源
def verify_answer(tool_results: list[str], answer: str) -> bool:
    """检查答案中的关键数据是否来自工具结果。"""
    # 提取答案中的数字/ID/日期
    import re
    nums = set(re.findall(r'\b\d+\b', answer))
    tool_nums = set()
    for tr in tool_results:
        tool_nums.update(re.findall(r'\b\d+\b', tr))
    # 答案中的数字如果在工具返回中没有 → 可能是编造
    extra = nums - tool_nums
    if extra:
        print(f"⚠️ 答案中包含工具未返回的数据: {extra}")
    return len(extra) == 0
```

### 问题 5: 请求超时 — "Request Timeout"

**症状**: 长时间等待后抛出 TimeoutError，连接中断。

**原因**:
- 默认超时（30-60s）对于流式调用不够
- 网络抖动
- 服务端处理慢（复杂推理 / 长上下文）

**排查**:
```python
import time
start = time.monotonic()
try:
    response = client.chat.completions.create(
        model=MODEL, messages=messages,
        timeout=120.0  # 先加大超时看是否解决问题
    )
except Exception as e:
    elapsed = time.monotonic() - start
    print(f"超时: {elapsed:.1f}s, 错误: {e}")
```

**修复**:
```python
# ✅ 生产级超时 + 重试
from openai import OpenAI, APITimeoutError

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    timeout=120.0,       # 总超时
    max_retries=2,       # 自动重试
)

# ✅ 分段超时
def call_with_timeout(messages, total_timeout=120, step_timeout=30):
    deadline = time.monotonic() + total_timeout
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("总超时")
        try:
            return client.chat.completions.create(
                model=MODEL, messages=messages,
                timeout=min(step_timeout, remaining),
            )
        except APITimeoutError:
            print(f"  单次超时，重试 {attempt + 1}/3...")
            continue
```

### 问题 6: HTTP 429 — "Too Many Requests"

**症状**: API 返回 429，响应 `Rate limit exceeded`。

**原因**:
- 超过 RPM (Requests Per Minute) 限制
- 超过 TPM (Tokens Per Minute) 限制
- 并发请求过多

**排查**:
```python
from openai import RateLimitError

try:
    response = client.chat.completions.create(...)
except RateLimitError as e:
    print(f"429 详情: {e.response.status_code}")
    print(f"  Retry-After: {e.response.headers.get('Retry-After', 'unknown')}s")
    print(f"  Limit: {e.response.headers.get('x-ratelimit-limit-requests', 'unknown')}")
    print(f"  Remaining: {e.response.headers.get('x-ratelimit-remaining-requests', 'unknown')}")
```

**修复**:
```python
# ✅ 指数退避 + 抖动
import random

def exponential_backoff(attempt: int, base: float = 1.0, max_wait: float = 60.0) -> float:
    wait = min(base * (2 ** attempt), max_wait)
    jitter = random.uniform(0, wait * 0.1)
    return wait + jitter

# ✅ 请求节流（见 docs/26-API限流与配额管理.md）
class TokenBucket:
    # ... (完整实现在 examples/22_rate_limiter)
    pass

# ✅ 配合限流器的 Agent 调用
bucket = TokenBucket(capacity=10, refill_rate=2.0)  # 10 RPM
for step in range(MAX_STEPS):
    if not bucket.wait_and_consume(timeout=60):
        print("⛔ 限流等待超时")
        break
    response = client.chat.completions.create(model=MODEL, messages=messages)
```

### 问题 7: 工具返回空结果 — "明明有数据，返回了个寂寞"

**症状**: 工具执行成功但返回空/None，LLM 认为"没有结果"。

**原因**:
- 工具函数忘记 return
- 返回格式不统一（有时 dict 有时 None 有时 str）
- 查询逻辑有 bug 但被 `try/except` 吞了

**排查**:
```python
# 统一结果包装器
from dataclasses import dataclass
from typing import Any

@dataclass
class ToolResult:
    ok: bool
    data: Any = None
    error: str = ""
    count: int = 0

    def to_message(self) -> str:
        if not self.ok:
            return f"❌ 工具执行失败: {self.error}"
        if self.count == 0:
            return "查询成功，但未找到匹配结果（共 0 条）"
        return f"✅ 找到 {self.count} 条结果: {json.dumps(self.data, ensure_ascii=False)}"
```

**修复**:
```python
# ✅ 每个工具都用 ToolResult 包装
def search_products(keyword: str) -> ToolResult:
    try:
        results = db.query("SELECT * FROM products WHERE name LIKE ?",
                           (f"%{keyword}%",))
        items = list(results)
        return ToolResult(ok=True, data=items, count=len(items))
    except Exception as e:
        return ToolResult(ok=False, error=str(e))

# ✅ System prompt 告知空结果的语义
"工具返回 '未找到匹配结果（共 0 条）' 时，告知用户没有结果，不要重试。"
```

### 问题 8: 输出乱码 / JSON 解析失败

**症状**: LLM 输出的 JSON 格式不对、中文乱码、字符串被截断。

**原因**:
- LLM 原生输出不是严格 JSON
- 编码问题（API 返回 Latin-1 而非 UTF-8）
- `max_tokens` 太小导致 JSON 被截断

**修复**:
```python
# ✅ 用 JSON mode / Structured Output
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    response_format={"type": "json_object"},  # 强制 JSON
    max_tokens=4096,  # 确保足够大
)

# ✅ 安全 JSON 解析
def safe_json_parse(text: str) -> dict:
    """尝试多种方式解析 JSON。"""
    import json

    # 1. 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. 提取 ```json ... ``` 块
    m = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if m:
        return json.loads(m.group(1))

    # 3. 提取最外层 { ... }
    m = re.search(r'\{.*\}', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            pass

    raise ValueError(f"无法解析 JSON: {text[:200]}")

# ✅ 中文编码检查
# 如果返回 \\uXXXX，确认 API 不是 old JSON 模式
```

### 问题 9: 记忆系统错误 — "刚说完就忘" / "记错了"

**症状**: Agent 不记得上轮对话内容，或者记忆了错误的信息。

**原因**:
- 忘记把 assistant/tool 消息追加到 messages 列表
- 消息列表超过最大长度，被截断
- 记忆存储和检索逻辑有 bug

**排查**:
```python
# 打印当前消息列表大小
print(f"消息数: {len(messages)}")
print(f"估算 token: {sum(len(json.dumps(m, ensure_ascii=False))//3 for m in messages)}")

# 检查是否被截断
if len(messages) > 40:
    print("⚠️ 消息列表过长，可能需要压缩")
```

**修复**:
```python
# ✅ 消息管理
class MemoryManager:
    def __init__(self, max_tokens: int = 60000):
        self.max_tokens = max_tokens

    def estimate_tokens(self, messages: list[dict]) -> int:
        return sum(len(json.dumps(m, ensure_ascii=False)) // 3 for m in messages)

    def trim(self, messages: list[dict]) -> list[dict]:
        """裁剪消息列表，保留 system + 最近 N 轮。"""
        system_msgs = [m for m in messages if m["role"] == "system"]
        others = [m for m in messages if m["role"] != "system"]

        kept = list(system_msgs)
        current_tokens = self.estimate_tokens(kept)

        # 从后往前保留
        for msg in reversed(others):
            msg_tokens = len(json.dumps(msg, ensure_ascii=False)) // 3
            if current_tokens + msg_tokens > self.max_tokens:
                break
            kept.insert(len(system_msgs), msg)
            current_tokens += msg_tokens

        return kept

    def summarize_and_trim(self, messages: list[dict]) -> list[dict]:
        """总结旧消息后裁剪。"""
        # 保留 system + 摘要 + 最近 10 条
        pass
```

### 问题 10: RAG 检索不准 — "鸡同鸭讲"

**症状**: 用户问的是 A，检索出的是 B，Agent 基于错误文档回答。

**原因**:
- embedding 模型不匹配查询语言
- chunk 切分不合理（太大/太小/切断了语义）
- 检索策略单一（只有向量检索，缺少关键词检索）
- 没有 rerank

**排查**:
```python
# 打印检索到的文档
results = vectorstore.similarity_search_with_score(query, k=5)
for doc, score in results:
    print(f"Score: {score:.4f} | Source: {doc.metadata.get('source', '?')}")
    print(f"  {doc.page_content[:150]}")
```

**修复**:
```python
# ✅ 混合检索
def hybrid_search(query: str, vectorstore, keyword_index, k: int = 5):
    # 向量检索
    vec_results = vectorstore.similarity_search_with_score(query, k=k)

    # 关键词检索（BM25）
    kw_results = keyword_index.search(query, k=k)

    # 融合 (Reciprocal Rank Fusion)
    scores: dict[str, float] = {}
    for rank, (doc, score) in enumerate(vec_results):
        scores[doc.metadata["id"]] = scores.get(doc.metadata["id"], 0) + 1/(rank + 60)
    for rank, doc in enumerate(kw_results):
        scores[doc.metadata["id"]] = scores.get(doc.metadata["id"], 0) + 1/(rank + 60)

    return sorted(scores.items(), key=lambda x: x[1], reverse=True)[:k]

# ✅ Chunk 优化
# 推荐: 500-800 字符 + overlap 100 字符
# 使用 RecursiveCharacterTextSplitter 按段落边界切割
from langchain.text_splitter import RecursiveCharacterTextSplitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=600, chunk_overlap=100,
    separators=["\n\n", "\n", "。", ".", " ", ""]
)
```

### 问题 11: 多 Agent 混乱 — "各说各话"

**症状**: 多个 Agent 相互冲突、信息传递断裂、死锁。

**原因**:
- Agent 间消息格式不统一
- 缺少协调者 (Orchestrator)
- 共享状态没有锁

**排查**:
```python
# 为每个 Agent 加唯一 ID 的日志
agent_id = "analyst-1"
print(f"[{agent_id}] 收到消息: {msg[:80]}")
print(f"[{agent_id}] 调用工具: {tool}")
print(f"[{agent_id}] 回复: {result[:80]}")
```

**修复**:
```python
# ✅ 统一消息格式
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Role(Enum):
    ORCHESTRATOR = "orchestrator"
    ANALYST = "analyst"
    CODER = "coder"
    REVIEWER = "reviewer"
    USER = "user"

@dataclass
class AgentMessage:
    sender: Role
    receiver: Role
    msg_type: str  # "task", "result", "question", "error"
    content: Any

# ✅ Orchestrator 调度模式
class Orchestrator:
    def route(self, msg: AgentMessage) -> list[AgentMessage]:
        """根据消息类型分发任务。"""
        if msg.msg_type == "task" and msg.receiver == Role.ORCHESTRATOR:
            # 分析任务 → 分发给 ANALYST
            return [AgentMessage(Role.ORCHESTRATOR, Role.ANALYST,
                                 "task", msg.content)]
        elif msg.sender == Role.ANALYST and msg.msg_type == "result":
            # 分析结果 → 交给 CODER 实现
            return [AgentMessage(Role.ORCHESTRATOR, Role.CODER,
                                 "task", msg.content)]
        return []
```

### 问题 12: 部署失败 — "本地跑得好，上线就炸"

**症状**: 本地一切正常，Docker/生产环境报错。

**原因**:
- 环境变量未正确传递
- Python 版本不一致
- 缺少系统依赖（如 `libsqlite3`）
- CORS 配置错误
- WebSocket 代理配置错误

**排查**:
```bash
# Docker 内诊断
docker run --rm -it my-agent python -c "
import os; print(os.environ.get('DEEPSEEK_API_KEY', 'NOT SET')[:10] + '...')
import sys; print(f'Python {sys.version}')
import openai; print(f'openai {openai.__version__}')
"
```

**修复**:
```dockerfile
# ✅ Dockerfile 最佳实践
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libsqlite3-dev && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# ✅ docker-compose.yml 环境变量
services:
  agent:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
      - DEEPSEEK_MODEL=deepseek-chat
    env_file:
      - .env
```

## 3. 快速排查命令速查

```bash
# 环境检查
python -c "import openai; print(openai.__version__)"

# API 连通性
curl -s -H "Authorization: Bearer $DEEPSEEK_API_KEY" \
  "https://api.deepseek.com/v1/models" | python -m json.tool | head -20

# Token 估算
python -c "
import tiktoken
enc = tiktoken.get_encoding('cl100k_base')
tokens = enc.encode('你的 prompt 内容')
print(f'Token count: {len(tokens)}')
"

# 日志分析
grep -n "ERROR\|Traceback\|429\|Timeout" agent.log
```

## 4. 预防 Checklist

- [ ] 所有 API 调用都有 try/except + 详细日志
- [ ] 工具都有 ToolResult 统一包装
- [ ] 消息列表有 max_tokens 保护
- [ ] Agent 循环有 step 上限 + 重复检测
- [ ] 工具描述有 `required` 字段
- [ ] System prompt 明确了"不知道就说不知道"
- [ ] 429 有指数退避
- [ ] 超时使用合理值（>=120s 或分阶段）
- [ ] JSON 解析有 fallback
- [ ] 环境变量有 `os.getenv("KEY", "default")`
- [ ] 部署有 `.env.example` 和 Dockerfile
