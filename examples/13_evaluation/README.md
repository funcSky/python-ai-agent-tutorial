# Agent 评估框架

定义 10 条测试用例（正常/边界/对抗），每个用例有期望的工具调用和答案要点。运行评估并生成 Markdown 报告。

运行前设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行：

```bash
python examples/13_evaluation/main.py
```

评估报告以 Markdown 格式输出到 `examples/13_evaluation/eval_report.md`，包含：

- 总览表（总通过率、工具准确率、答案匹配率）
- 分用例详情（每项的通过状态）
- 样例回答
