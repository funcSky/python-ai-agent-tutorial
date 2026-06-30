# Customer Service Agent

综合客服 Agent 完整实战骨架，组合 DeepSeek API + 3 个工具（查订单、查政策、人工转接）。

特性：

- **工具白名单校验**：只允许白名单内的工具执行
- **参数校验**：订单号格式、关键词长度、转接原因等
- **日志记录**：会话 ID、步骤追踪、工具调用详情
- **敏感词过滤**：拒绝包含密码、注入、绕过等危险词的输入
- **最大步骤限制**：防止无限循环，最多 5 步
- **异常处理**：API 调用失败和工具执行异常的优雅降级

运行前设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行：

```bash
python examples/14_customer_service/main.py
```

日志输出到 `examples/14_customer_service/cs_agent.log`。
