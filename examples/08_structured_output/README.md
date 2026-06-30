# 结构化输出（Structured Output / JSON Mode）

使用 OpenAI 兼容的 `response_format={"type": "json_object"}` 实现结构化输出，将用户消息分类为咨询/投诉/售后/闲聊四类。

## 功能

- Pydantic 模型：`ClassificationResult` 包含分类、置信度、关键词、摘要
- 枚举类型：`Category` 四种分类 + 路由映射
- 内置 4 个测试用例自动运行
- 支持交互式输入自定义消息

## 运行

```bash
python examples/08_structured_output/main.py
```

## 关键点

1. 使用 `response_format={"type": "json_object"}` 要求模型输出严格 JSON
2. `temperature=0` 保证分类结果确定性
3. Pydantic 模型在 Python 侧做类型校验和标准化
4. 分类结果可用于下游路由、告警、工单分配等场景
