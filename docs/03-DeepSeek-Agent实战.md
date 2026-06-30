# DeepSeek Agent 实战

本章使用 `openai` Python 包连接 DeepSeek 的 OpenAI-compatible API，构建工具调用 Agent。

官方资料：

- DeepSeek API 文档：https://api-docs.deepseek.com/
- DeepSeek function calling 文档：https://api-docs.deepseek.com/guides/function_calling

## 文件位置

```text
examples/02_deepseek_sdk_agent/main.py
```

## 核心概念

DeepSeek 支持 OpenAI-compatible 的 `chat.completions` 调用方式。程序把工具 schema 传给模型。模型需要工具时，会在消息中返回 `tool_calls`。程序执行本地函数后，再把工具结果作为 `tool` 消息传回模型，模型继续生成最终回答。

流程如下：

```text
用户问题
  -> client.chat.completions.create(...)
  -> 模型返回 tool_calls
  -> Python 执行对应函数
  -> 把工具结果追加为 role=tool 的消息
  -> client.chat.completions.create(...)
  -> 模型输出最终答案
```

## 工具 schema

工具 schema 描述函数名、用途、参数类型和必填字段。模型根据这些说明决定是否调用工具。

好的工具说明应该：

- 明确工具能做什么。
- 明确什么时候不要调用。
- 参数尽量少。
- 参数类型具体。
- 返回值稳定。

## 运行

```bash
python examples/02_deepseek_sdk_agent/main.py
```

先确保 `.env` 中设置了：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

## 生产建议

- 给每个工具加参数校验。
- 给外部 API 工具加超时。
- 给写操作工具加人工确认。
- 记录每次工具调用的参数、结果和耗时。
- 不要把敏感密钥、完整数据库记录直接放进模型上下文。

## 常见错误

### 工具描述太模糊

模型不知道什么时候调用工具，或者频繁调用错误工具。

### 工具参数太复杂

嵌套太深的 JSON 会增加模型出错概率。能拆就拆。

### 忘记处理工具异常

工具执行失败时，不要让程序崩溃。应该把错误包装成结构化结果，再交给模型决定如何向用户解释。

## 配置建议

生产项目不要把模型配置写死在代码中。建议统一从环境变量读取：

```bash
DEEPSEEK_API_KEY=你的_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

同时在应用层配置：

- `timeout`：单次请求超时时间。
- `max_retries`：只重试网络抖动和 5xx 错误。
- `temperature`：工具型 Agent 通常设置为 0 或较低值。
- `max_steps`：一次任务允许的最大模型轮次。

## Tool calling 流程

完整流程是：

```text
用户输入
  -> 发送 messages + tools
  -> 模型返回普通文本或 tool_calls
  -> 程序校验 tool name
  -> 程序解析 arguments
  -> 程序执行本地函数
  -> 把 tool result 作为 tool 消息加入 messages
  -> 再次调用模型生成最终回复
```

注意：模型不会执行工具，它只提出调用意图。所有权限、参数校验、异常处理都必须由你的程序完成。

## 参数校验

不要直接相信 `tool_call.function.arguments`。至少要检查：

- JSON 是否能解析。
- 必填字段是否存在。
- 字段类型是否正确。
- 字段值是否在允许范围内。
- 当前用户是否有权限调用这个工具。

如果校验失败，可以把错误作为工具结果返回：

```json
{
  "ok": false,
  "data": null,
  "error": "order_id 不能为空"
}
```

## 流式输出

聊天式应用常需要流式输出。流式输出和工具调用一起使用时要注意：

- 普通文本 token 可以边生成边显示。
- 工具调用参数需要等结构完整后再解析。
- 工具执行期间应给用户展示“正在查询”之类的状态。
- 工具结果返回后，再继续流式生成最终答案。

教学示例为了简单没有开启流式输出。生产项目中可以把“模型生成”“工具执行”“最终回答”拆成三个可观测阶段。

## 结构化输出

如果业务要求固定格式，例如工单分类、风险等级、订单字段，优先使用结构化输出或严格 JSON schema。不要只靠自然语言提示“请返回 JSON”，因为模型可能混入解释文本。

结构化输出适合：

- 分类。
- 信息抽取。
- 表单填充。
- 工具参数生成前的预处理。
- 评估结果打分。

## 故障排查清单

- 模型没有调用工具：检查工具描述是否具体，用户问题是否真的需要工具。
- 模型调用错工具：检查工具命名是否相似，描述边界是否重叠。
- 参数缺失：减少参数数量，给参数添加示例。
- 工具执行失败：检查 JSON 解析、业务函数异常和权限。
- 最终回答胡说：检查工具结果是否进入 messages，以及角色是否为 `tool`。

工具失败时，应该返回结构化错误，让模型知道失败原因，而不是直接让程序崩溃。

## 完整错误处理模板

以下模板把工具调用中所有可能的失败点都覆盖到，可以直接嵌入你的 Agent loop：

```python
import json, logging
from typing import Any

logger = logging.getLogger(__name__)

def safe_execute_tool(tool_call, tools_map: dict) -> dict:
    """安全执行工具，覆盖所有失败场景，返回统一结构"""
    tool_id = tool_call.id
    tool_name = tool_call.function.name
    raw_args = tool_call.function.arguments

    # 1. 白名单检查
    if tool_name not in tools_map:
        msg = f"工具不在白名单中: {tool_name}"
        logger.warning(msg)
        return tool_result(tool_id, ok=False, error=msg)

    # 2. JSON 解析
    try:
        args = json.loads(raw_args)
    except json.JSONDecodeError as e:
        msg = f"参数 JSON 解析失败: {e}"
        logger.warning(msg)
        return tool_result(tool_id, ok=False, error=msg)

    # 3. 参数校验（示例：必填字段检查）
    tool = tools_map[tool_name]
    required = tool.get("required", [])
    missing = [f for f in required if f not in args]
    if missing:
        msg = f"缺少必填参数: {missing}"
        logger.warning(msg)
        return tool_result(tool_id, ok=False, error=msg)

    # 4. 权限检查（示例：仅检查标志）
    if tool.get("require_auth") and not tool.get("_user_authorized", False):
        msg = f"用户未授权调用 {tool_name}"
        logger.warning(msg)
        return tool_result(tool_id, ok=False, error=msg)

    # 5. 执行工具（带超时和异常捕获）
    try:
        # 这里用 signal 或 concurrent.futures 实现真超时，示例用 try/except
        result = tool["fn"](**args)
    except Exception as e:
        msg = f"工具执行异常: {type(e).__name__}: {e}"
        logger.error(msg, exc_info=True)
        return tool_result(tool_id, ok=False, error=msg)

    # 6. 检查返回值是否合法
    if not isinstance(result, dict):
        return tool_result(tool_id, ok=False, error=f"工具返回值不是 dict 而是 {type(result)}")
    if "ok" not in result:
        return tool_result(tool_id, ok=False, error="工具返回值缺少 'ok' 字段")

    return tool_result(tool_id, ok=result.get("ok", False),
                       data=result.get("data"), error=result.get("error"))


def tool_result(tool_id: str, ok: bool, data: Any = None, error: str = None) -> dict:
    """构建标准的 tool 响应消息"""
    content = json.dumps({"ok": ok, "data": data, "error": error}, ensure_ascii=False)
    return {
        "role": "tool",
        "tool_call_id": tool_id,
        "content": content,
    }
```

使用方式（在 Agent loop 中）：

```python
for tc in response.choices[0].message.tool_calls:
    result_msg = safe_execute_tool(tc, tools_map)
    messages.append(result_msg)
```

## 多轮工具调用示例

下面是一个完整的多轮工具调用场景：用户问“北京今天天气怎么样？然后推荐合适的服装”。

### 场景说明

这个场景需要 Agent 连续调用 2 个工具：
1. `get_weather`：查询天气数据。
2. `recommend_clothing`：根据天气推荐服装。

两个工具串行执行，第一个结果作为第二个的输入。

### 完整代码

```python
"""multi_tool_demo.py —— 多轮工具调用演示"""
import json, os
from openai import OpenAI

client = OpenAI(
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    api_key=os.getenv("DEEPSEEK_API_KEY"),
)

# 工具函数
def get_weather(city: str) -> dict:
    weather_db = {"北京": {"temp": 18, "weather": "阴", "wind": "3级"}}
    d = weather_db.get(city)
    return {"ok": True, "data": d} if d else {"ok": False, "error": "未知城市"}

def recommend_clothing(temp: int, weather: str) -> dict:
    if temp < 10:
        tip = "厚外套、围巾"
    elif temp < 20:
        tip = "夹克、长袖衬衫"
    elif temp < 30:
        tip = "短袖、薄长裤"
    else:
        tip = "短袖短裤、防晒帽"
    if "雨" in weather:
        tip += "；带伞"
    return {"ok": True, "data": {"tip": tip}}

# 工具 schema 和映射
tools_schema = [
    {"type": "function", "function": {"name": "get_weather", "description": "查询城市天气", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}},
    {"type": "function", "function": {"name": "recommend_clothing", "description": "根据天气推荐服装", "parameters": {"type": "object", "properties": {"temp": {"type": "integer"}, "weather": {"type": "string"}}, "required": ["temp", "weather"]}}},
]
tools_map = {"get_weather": get_weather, "recommend_clothing": recommend_clothing}

# Agent loop
messages = [{"role": "user", "content": "北京今天天气怎么样？然后推荐合适的服装。"}]
MAX_STEPS = 5

for step in range(MAX_STEPS):
    resp = client.chat.completions.create(model="deepseek-chat", messages=messages, tools=tools_schema)
    msg = resp.choices[0].message

    if not msg.tool_calls:
        print(f"\n最终答案: {msg.content}")
        break

    for tc in msg.tool_calls:
        name = tc.function.name
        args = json.loads(tc.function.arguments)
        print(f"[Step {step+1}] 调用工具: {name}({json.dumps(args, ensure_ascii=False)})")
        result = tools_map[name](**args)
        print(f"[Step {step+1}] 工具结果: {json.dumps(result, ensure_ascii=False)}")
        messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result, ensure_ascii=False)})
    messages.append({"role": "assistant", "content": None, "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
else:
    print("达到最大步数，任务中止。")
```

### 执行流程

```text
Step 1: 调用 get_weather({"city": "北京"})
        返回: {"temp": 18, "weather": "阴", "wind": "3级"}
Step 2: 调用 recommend_clothing({"temp": 18, "weather": "阴"})
        返回: {"tip": "夹克、长袖衬衫"}
最终答案: 北京今天阴天，气温18度，风力3级。建议穿夹克、长袖衬衫。
```

关键点：两个工具调用是**串行**的——第二个工具的参数依赖于第一个工具的结果。如果你的工具之间没有依赖关系（比如同时查北京和上海天气），可以并行执行。文档里用串行是因为这是最常见的情况。
