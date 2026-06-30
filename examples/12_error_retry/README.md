# Error Handling & Retry

错误处理和重试示例：模拟一个 30% 失败率的 API 工具，展示：

- **Exponential backoff + jitter** 重试策略
- 不同错误类型（TransientError / RateLimitError / FatalError）的差异化处理
- 最大重试后降级到 fallback 答案

运行前设置 `.env`：

```bash
DEEPSEEK_API_KEY=你的_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

运行：

```bash
python examples/12_error_retry/main.py
```

多次运行观察不同随机失败模式下的重试和降级行为。
