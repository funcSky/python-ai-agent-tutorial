# Agent 协议与标准

Agent 需要和模型通信、调用工具、与其他 Agent 协作。没有标准协议，每个框架各自实现一套，迁移成本极高。

## OpenAI Function Calling 规范

这是目前最广泛使用的工具调用协议。定义了模型如何声明工具和发起调用。

### 工具声明

```json
{
  "type": "function",
  "function": {
    "name": "get_weather",
    "description": "获取指定城市的天气信息",
    "parameters": {
      "type": "object",
      "properties": {
        "city": {
          "type": "string",
          "description": "城市名称，例如 北京、上海"
        },
        "unit": {
          "type": "string",
          "enum": ["celsius", "fahrenheit"],
          "description": "温度单位，默认 celsius"
        }
      },
      "required": ["city"]
    }
  }
}
```

### 模型返回工具调用

```json
{
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_abc123",
      "type": "function",
      "function": {
        "name": "get_weather",
        "arguments": "{\"city\": \"北京\"}"
      }
    }
  ]
}
```

### 工具结果返回给模型

```json
{
  "role": "tool",
  "tool_call_id": "call_abc123",
  "content": "{\"temperature\": 28, \"condition\": \"晴\"}"
}
```

### 关键规则

- 参数 schema 使用 JSON Schema 标准。
- `required` 字段明确标记必需参数。
- `description` 要清晰——模型靠它理解参数含义。
- 工具调用和结果通过 `tool_call_id` 关联。
- 一次响应可以包含多个 `tool_calls`。

### 多框架支持

几乎所有主流 LLM 都兼容或可映射到 OpenAI function calling 格式：

| 提供商 | 兼容方式 |
|--------|---------|
| OpenAI | 原生支持 |
| DeepSeek | 原生支持 |
| Anthropic（Claude） | 工具使用格式不同，需要适配 |
| Google（Gemini） | 原生支持 function calling |
| 开源模型 | 通过 prompt 注入或 fine-tune |

## MCP 协议简介

MCP（Model Context Protocol）是 Anthropic 开源的标准协议，用于模型与外部工具和数据源的交互。

核心理念：把工具和资源抽象为统一接口，让任何 MCP 兼容的模型都能使用任何 MCP 兼容的服务。

### 架构

```text
MCP Client（你的 Agent）
    |
    +--> MCP Server A（文件系统）
    +--> MCP Server B（数据库）
    +--> MCP Server C（API 网关）
```

### 核心概念

- **Tools**：模型可以调用的函数。类似 OpenAI function calling。
- **Resources**：模型可以读取的数据。类似 REST GET。
- **Prompts**：预定义的 prompt 模板。

### 传输层

MCP 支持两种传输：

- **stdio**：通过标准输入输出通信，适合本地工具。
- **Streamable HTTP**：通过 HTTP + SSE 通信，适合远程服务。

### MCP 示例

```json
// 列出可用工具
{
  "jsonrpc": "2.0",
  "method": "tools/list",
  "id": 1
}

// 调用工具
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "read_file",
    "arguments": {"path": "/data/config.json"}
  },
  "id": 2
}
```

### 为什么关注 MCP

- 开放标准，不绑定任何厂商。
- 工具生态在快速成长（文件系统、数据库、浏览器、GitHub 等）。
- 一次编写 MCP Server，所有兼容框架都能用。
- 已有 LangChain、LlamaIndex 等框架的适配器。

## A2A 协议简介

A2A（Agent-to-Agent）是 Google 提出的 Agent 间通信协议。

### 核心概念

- **Agent Card**：描述 Agent 的元数据（能力、端点、认证方式）。
- **Task**：Agent 间传递的工作单元。
- **Message**：Agent 间的消息交换。

### Agent Card 示例

```json
{
  "name": "Research Agent",
  "description": "执行网络搜索和信息收集",
  "url": "https://agent.example.com/a2a",
  "capabilities": {
    "streaming": true,
    "pushNotifications": false
  },
  "skills": [
    {
      "id": "web_search",
      "name": "网络搜索",
      "description": "搜索互联网获取最新信息"
    }
  ]
}
```

### 任务生命周期

```text
submitted -> working -> completed / failed / canceled
                   \-> input-required（需要人工输入）
```

### A2A vs MCP

| | MCP | A2A |
|---|-----|-----|
| 目的 | 模型 <-> 工具 | Agent <-> Agent |
| 发起者 | Anthropic | Google |
| 核心 | 工具调用 | 任务委派 |
| 场景 | 单 Agent + 工具 | 多 Agent 协作 |

## LangChain Tool 规范

LangChain 有自己的工具抽象，但可以桥接到 OpenAI format。

### BaseTool 基类

```python
from langchain_core.tools import tool

@tool
def get_order_status(order_id: str) -> str:
    """查询订单状态。参数 order_id 为订单号。"""
    return f"订单 {order_id}：已发货"
```

关键属性：

- `name`：从函数名自动生成。
- `description`：从 docstring 自动生成。
- `args_schema`：从类型注解自动生成 Pydantic model。

## 工具 Schema 设计标准

无论用哪个框架，好的工具 schema 有一些通用原则。

### 命名规范

- 使用 `snake_case`，动词 + 名词：`search_users`、`create_order`。
- 避免缩写：`get_customer_address` 而不是 `get_cust_addr`。
- 不要和内置函数重名（`list`、`open`、`exec`）。

### 描述与参数

- 第一句说明功能，接着说明参数含义、格式和返回值结构。
- 参数优先用简单类型（string、number、boolean），避免深层嵌套对象。
- 用 `enum` 限制选项，给每个参数写 `description`，明确标记 `required`。

### 返回值设计

统一返回结构：`{"success": true, "data": {...}, "error": null}`，让模型更容易理解。

## 跨框架兼容性

把框架工具转为 OpenAI format：

```python
def tool_to_openai_format(tool):
    return {"type": "function", "function": {
        "name": tool.name, "description": tool.description,
        "parameters": tool.args_schema.model_json_schema(),
    }}
```

跨框架注册时维护一个 schema 映射表，同一工具注册多种格式。实际建议：

- 主要用 OpenAI/DeepSeek API -> 直接用 OpenAI function calling 格式。
- 工具需多框架共享 -> 考虑 MCP。
- 多 Agent 协作 -> 关注 A2A。
- 不要过早抽象——先跑通原生的，再适配。

## 总结

- OpenAI function calling 是事实标准，优先使用。
- MCP 是工具共享的开放协议，值得关注。
- A2A 是多 Agent 通信的新标准，还在早期。
- 工具 schema 设计好就是最好的文档。
- 跨框架兼容性不需要一开始就做——先在单个框架上跑通，再考虑适配。
