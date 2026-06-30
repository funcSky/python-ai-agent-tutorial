# 纯 Python 从零实现 Agent

本章用不依赖大模型 API 的方式实现一个最小 Agent。它用规则模拟模型选择工具，目的是让你看清 Agent loop。

## 文件位置

示例在：

```text
examples/01_pure_python_agent/main.py
```

## 核心思路

最小 Agent 需要三件事：

- 工具注册表：把工具名映射到 Python 函数。
- 决策器：根据用户输入决定是否调用工具。
- 循环控制：执行工具，把结果返回给用户。

真实 Agent 中，决策器通常是大模型。这里先用普通 Python 逻辑代替。

## 工具注册

工具注册表本质上是一个字典：

```python
tools = {
    "calculator": calculator,
    "search_docs": search_docs,
}
```

每个工具都应该有明确的输入和输出。不要让工具偷偷读取全局状态，否则后续很难测试和调试。

## Agent loop

核心循环是：

```python
while step < max_steps:
    action = planner(user_input)
    if action["type"] == "final":
        return action["answer"]
    result = run_tool(action)
    user_input = enrich_context(user_input, result)
```

真实开发中，要特别注意 `max_steps`。没有最大步数的 Agent 很容易进入无限循环。

## 运行

```bash
python examples/01_pure_python_agent/main.py
```

你可以输入：

```text
calc 3 * (4 + 5)
doc agent
hello
```

## 你应该观察什么

- Agent 如何把用户输入变成工具调用。
- 工具结果如何进入下一轮上下文。
- 为什么要限制最大步骤数。
- 为什么工具返回值最好是结构化数据。

理解这个示例后，再看 DeepSeek API、LangChain 和 LangGraph 会容易很多，因为它们都没有改变 Agent 的本质。

## 代码结构拆解

最小 Agent 通常有四层：

1. 工具层：普通 Python 函数，例如查询、计算、搜索。
2. 注册层：把工具名映射到函数和描述。
3. 控制层：读取用户输入、选择工具、执行工具、更新状态。
4. 输出层：把最终结果展示给用户。

纯 Python 版本故意不依赖模型 API，是为了让你先看清楚 Agent loop。真实模型只是把“选择工具”这一步从手写规则替换成模型推理。

## 扩展一个工具

新增工具时，按这个顺序做：

1. 写一个普通函数。
2. 明确参数类型。
3. 给出稳定返回值。
4. 加入工具注册表。
5. 在 loop 中允许它被调用。
6. 准备正常和异常输入测试。

推荐返回结构：

```python
{
    "ok": True,
    "data": {"answer": "结果"},
    "error": None,
}
```

失败时：

```python
{
    "ok": False,
    "data": None,
    "error": "参数缺失",
}
```

## Loop 控制

即使是教学示例，也应该理解这些控制点：

- `max_steps`：避免无限循环。
- `timeout`：避免单个工具阻塞。
- `allowed_tools`：避免调用未注册工具。
- `state`：保存当前任务的中间结果。
- `final_answer`：明确什么时候结束。

如果模型连续要求调用同一个工具，或者工具结果已经足够回答但模型仍继续循环，控制器应该停止并返回可解释错误。

## 错误处理

常见错误：

- 工具名不存在。
- 参数缺失。
- 参数类型错误。
- 工具执行异常。
- 工具返回空结果。
- 用户请求超出能力范围。

不要把 Python 异常堆栈直接塞给用户。更好的方式是记录详细日志，同时给模型或用户返回结构化错误。

## 从教学版走向真实版

纯 Python 版可以逐步升级：

1. 把规则选择工具替换成模型 tool calling。
2. 把内存列表替换成结构化 state。
3. 给工具增加 schema 校验。
4. 给每一步增加日志和耗时。
5. 给高风险工具增加人工确认。
6. 增加测试集，验证工具选择和最终答案。

## 调试Agent：print大法 + 状态变化追踪

Agent 调试比普通程序难，因为决策逻辑在模型内部。以下方法能帮你快速定位问题。

### print 大法：每步都打日志

```python
import json, time

def debug_step(step: int, action: dict, result: dict, state: dict):
    """每一步都打印关键信息"""
    print(f"\n{'='*60}")
    print(f"Step {step} | 时间: {time.strftime('%H:%M:%S')}")
    print(f"动作类型: {action.get('type')} | 工具: {action.get('name', 'N/A')}")
    print(f"参数: {json.dumps(action.get('args', {}), ensure_ascii=False)}")
    print(f"结果 ok={result.get('ok')}: {json.dumps(result.get('data', result.get('error')), ensure_ascii=False)[:200]}")
    print(f"当前状态: {json.dumps(state, ensure_ascii=False)[:300]}")

# 在 agent loop 中调用：
# debug_step(step, action, result, {"messages_count": len(messages), "tools_called": step})
```

### 状态变化追踪表

在每次循环中记录一个结构化字典，任务结束后统一查看：

```python
trace: list[dict] = []
# 每次循环中：
trace.append({
    "step": step,
    "model_raw": json.dumps(action, ensure_ascii=False),  # 模型原始输出
    "tool_name": action.get("name"),
    "tool_args": action.get("args"),
    "tool_ok": result.get("ok"),
    "tool_error": result.get("error"),
    "msgs_before": len(messages) - 2,  # 本轮前的消息数
    "msgs_after": len(messages),       # 本轮后的消息数
    "elapsed": round(time.time() - step_start, 3),
})
# 任务结束后：
print(json.dumps(trace, ensure_ascii=False, indent=2))
```

### 常见debug场景速查

| 现象 | 先看什么 |
|------|---------|
| 模型不调工具 | 工具描述是否包含触发条件 |
| 一直调同一个工具 | 工具结果是否让模型误以为任务未完成 |
| 参数总是错 | 打印 tool_call.function.arguments 看原始 JSON |
| 循环超步数 | 检查 max_steps 和每次循环后的状态变化 |
| 最终答案奇怪 | 打印完整 messages，看工具结果是否被正确追加 |

### 最小调试脚本

如果你只想快速验证一个工具调用流程，用这个独立脚本：

```python
"""debug_tool_call.py —— 单独调试工具调用"""
import json
from openai import OpenAI

client = OpenAI(base_url="https://api.deepseek.com", api_key="your-key")
tools = [{"type": "function", "function": {"name": "get_weather", "description": "查询城市天气", "parameters": {"type": "object", "properties": {"city": {"type": "string", "description": "城市名"}}, "required": ["city"]}}}]
msgs = [{"role": "user", "content": "北京天气怎么样"}]

response = client.chat.completions.create(model="deepseek-chat", messages=msgs, tools=tools)
tc = response.choices[0].message.tool_calls
print(f"tool_calls: {json.dumps([{'name': t.function.name, 'args': t.function.arguments} for t in (tc or [])], ensure_ascii=False, indent=2)}")
```

## 扩展练习：添加第3个工具（天气查询）

目标：在现有 `calculator` 和 `search_docs` 之外，添加一个 `get_weather` 工具。

### 第1步：写工具函数

```python
def get_weather(city: str) -> dict:
    """模拟天气查询（真实项目替换为 API 调用）"""
    weather_db = {
        "北京": {"temp": 28, "weather": "晴", "humidity": "45%"},
        "上海": {"temp": 32, "weather": "多云", "humidity": "65%"},
        "深圳": {"temp": 30, "weather": "阵雨", "humidity": "80%"},
    }
    data = weather_db.get(city)
    if data is None:
        return {"ok": False, "data": None, "error": f"未找到城市: {city}"}
    return {"ok": True, "data": {"city": city, **data}, "error": None}
```

### 第2步：加入注册表

```python
tools["get_weather"] = get_weather
```

### 第3步：扩展决策器

```python
# 在 planner 函数中增加分支：
if user_input.startswith("weather "):
    return {"type": "tool", "name": "get_weather", "args": {"city": user_input[8:].strip()}}
```

### 第4步：测试

```python
tests.append("weather 北京")
tests.append("weather Mars")  # 测试城市不存在的错误处理
```

### 第5步：思考——如果是大模型版怎么做

真实 Agent 中不需要在 planner 里手写分支。你只需要：

1. 在 tools 列表中增加 `get_weather` 的 schema。
2. 模型会自动判断用户问题是否需要查天气并生成 `tool_calls`。
3. 你的控制器收到 `tool_calls` 后执行 `get_weather` 函数即可。

也就是说，手写版扩展修改的是 `planner` 规则，大模型版扩展修改的是 `tools` schema。两者的工具函数本身完全一样。
