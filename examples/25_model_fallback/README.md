# Model Fallback — 主模型→备用模型自动切换

当主模型不可用（超时/429/熔断）时，自动降级到备用模型，确保服务连续性。

## 功能

- **Fallback 链**: 主模型 → 备用模型，依次尝试
- **熔断器**: 连续失败 N 次后自动熔断，冷却后半开试探
- **自动切换**: 超时 (Timeout) / 限流 (429) 自动 fallback
- **统计面板**: 调用次数、失败率、平均延迟、fallback 触发次数
- **Mock 模式**: 无需 API Key 即可演示，输入 "timeout" 或 "429" 触发切换

## 安装依赖

```bash
pip install openai python-dotenv
```

## 运行

```bash
# Mock 模式（无需 API Key）
MOCK_MODE=1 python examples/25_model_fallback/main.py

# 真实 API 模式
DEEPSEEK_API_KEY=sk-xxx python examples/25_model_fallback/main.py
```

## 关键点

1. **CircuitBreaker**: 连续 3 次失败熔断，30 秒冷却后半开试探 2 次
2. **ModelFallback.call()**: 按顺序遍历端点，找到第一个成功的立即返回
3. **统计**: 每个端点独立记录调用次数/失败/延迟，便于监控
4. **Mock 模式**: 输入包含 "timeout" 或 "429" 分别触发对应错误
5. **生产就绪**: 熔断 + 指数退避 + fallback 三位一体，适合 API 网关场景
