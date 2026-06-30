# 模型路由（成本优化）

两级模型路由：简单问题直答，复杂问题走 Agent 循环 + 工具调用。每次对话打印路由决策和 token 消耗对比。

## 功能

- `classify_complexity` 分类器：基于关键词 + 长度判断问题复杂度（简单/中等/复杂）
- 简单问题：`deepseek-chat` + temperature=0.3，无工具直接回答
- 复杂问题：可配置不同模型（默认同模型但低 temperature），走 Agent 循环 + 工具调用
- 每轮打印路由决策、token 消耗、预估成本
- 内置 5 个测试用例覆盖简单到复杂场景

## 环境配置

```bash
# .env 中配置
DEEPSEEK_API_KEY=你的_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat         # 简单问题模型
# DEEPSEEK_COMPLEX_MODEL=deepseek-reasoner  # 生产环境：复杂问题用推理模型
```

## 运行

```bash
python examples/18_model_router/main.py
```

## 关键点

1. 分类器目前用规则匹配，生产环境建议用轻量模型做语义分类
2. 简单路由不传 `tools` 参数，减少 prompt token 消耗和延迟
3. 复杂路由使用 `tool_choice="auto"`，让模型自主决定是否调用工具
4. 生产环境建议简单问题用 `deepseek-chat`，复杂问题用 `deepseek-reasoner`
5. 成本按 DeepSeek V3 价格估算（输入 $0.27/M tokens, 输出 $1.10/M tokens）

## 输出示例

```
问题: 帮我查一下订单 A10086 的状态
分类结果: 复杂
路由决策: 复杂路由 (Agent 循环 + 工具调用)
执行步数: 2
Token 消耗: 输入=852 输出=156 合计=1008
预估成本: $0.000402
回答: 您的订单 A10086 已发货，物流承运商为 DHL...
```
