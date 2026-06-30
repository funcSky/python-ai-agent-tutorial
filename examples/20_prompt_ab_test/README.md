# Prompt A/B Test — 多 Prompt 变体对比评测

用 3 种不同的 system prompt 变体 + 10 条测试问题，自动运行并统计答案长度、工具调用次数、Token 消耗、耗时、成本等指标，生成终端表格和 JSON 报告。

## 功能

- **3 个 Prompt 变体**:
  - `concise` — 极简风格，要求 3 句话内回复
  - `detailed` — 专业客服风格，含职责任务、规则、工具说明，要求完整回复
  - `roleplay` — 拟人化小精灵风格，活泼可爱，使用 emoji
- **10 条测试问题**: 覆盖订单查询、物流查询、政策咨询、模糊输入、英文输入等场景
- **模拟工具**: `get_order_status`（查订单）、`search_policy`（查政策），内置假数据
- **统计指标**: 平均答案长度、平均工具调用次数、平均耗时、平均 Token 消耗、10 问总成本估算
- **双格式报告**: 终端彩色对比表格 + JSON 文件（`ab_test_report.json`）

## Prompt 变体详情

| 变体名    | 风格       | 特点                              |
|-----------|------------|-----------------------------------|
| concise   | 极简指令   | 一句话角色 + 工具提示 + 3句限制   |
| detailed  | Markdown 分层 | 角色/职责/规则/工具 分节说明      |
| roleplay  | 角色扮演   | 活泼小精灵人设 + emoji + 温暖语气 |

## 测试问题列表

| #   | 问题                                          |
|-----|-----------------------------------------------|
| 1   | 帮我查一下订单 A10086 的状态                   |
| 2   | 订单 B20001 怎么样了？                        |
| 3   | 退货政策是什么？                              |
| 4   | 我的订单号是 A10086，帮我看看物流              |
| 5   | 查订单 X99999                                 |
| 6   | hello                                        |
| 7   | 帮我看一下                                   |
| 8   | 保修政策是怎样的？                            |
| 9   | A10086 什么时候到货？                         |
| 10  | 如果收到的商品有质量问题怎么办？              |

## 安装依赖

```bash
pip install openai python-dotenv
```

## 运行

```bash
# 设置环境变量
export DEEPSEEK_API_KEY=sk-your-key-here
export DEEPSEEK_BASE_URL=https://api.deepseek.com  # 可选，默认值
export DEEPSEEK_MODEL=deepseek-chat                 # 可选，默认值

python examples/20_prompt_ab_test/main.py
```

运行后会：
1. 依次用 3 个变体各跑 10 个问题（共 30 次 API 调用）
2. 在终端打印对比表格（指标 × 变体）
3. 生成 `examples/20_prompt_ab_test/ab_test_report.json`

## 输出说明

终端表格示例：

```
==================== Prompt A/B Test 对比报告 ====================

指标                   | concise              | detailed             | roleplay
----------------------------------------------------------------------
平均答案长度(字符)       | 78                   | 215                  | 156
平均工具调用次数         | 1.20                 | 1.30                 | 1.10
平均耗时(秒)             | 2.341                | 3.012                | 2.687
平均 Token 消耗          | 1,023                | 1,456                | 1,201
估算成本(USD/10问)       | $0.000321            | $0.000456            | $0.000389

🏆 最快：concise (2.341s)
🏆 最省 Token：concise (1,023 tokens)
🏆 最省钱：concise ($0.000321)
```

JSON 报告结构：

```json
{
  "test_time": "2026-06-03 10:30:00",
  "model": "deepseek-chat",
  "total_questions": 10,
  "variants": {
    "concise": {
      "avg_answer_length": 78.3,
      "avg_tool_calls": 1.2,
      "avg_elapsed_seconds": 2.341,
      "avg_total_tokens": 1023.5,
      "total_cost_estimate_usd": 0.000321,
      "details": [
        {"question": "...", "answer_len": 45, "tool_calls": 1, "tools": ["get_order_status"], "elapsed": 1.234, "tokens": 567}
      ]
    }
  }
}
```

## 适用场景

1. **Prompt 工程调优**: 对比不同 system prompt 对回答质量/成本的影响
2. **成本预算**: 不同 prompt 风格下 10 问/100 问的成本差异
3. **延迟优化**: 复杂 prompt 是否显著增加了推理耗时
4. **工具调用率**: 不同 prompt 表述对 tool calling 正确率的影响
5. **A/B 决策**: 数据驱动选择最优 prompt 上线

## 关键点

1. 每个问题后 `sleep(0.3s)` 避免触发 API 速率限制
2. 成本估算按 DeepSeek 价格（输入 $0.27/1M tokens, 输出 $1.10/1M tokens）
3. 最多 3 轮工具调用循环，第 4 轮强制获取文本回复
4. 工具调用统计包含每步调用了几次、哪些工具
5. JSON 报告可导入 Excel/Python 做进一步可视化分析
6. 可在 `PROMPTS` 字典中增加更多变体，自动参与对比
