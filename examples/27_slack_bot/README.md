# Slack Bot — DeepSeek Agent 接入 Slack

使用 Slack Bolt 框架 + Socket Mode，监听 @mention 事件，调用 DeepSeek Agent 处理并自动回复。

## 功能

- 监听 Slack 中的 @机器人 提及事件
- 提取用户问题文本，去掉 mention 标记
- 调用 DeepSeek Agent（支持工具调用：查天气、计算）
- 在对应消息的 thread 中回复
- 无需公网端口（Socket Mode 直接连接 Slack）

## 工具

- `get_weather(city)` — 查询城市天气（模拟数据：北京/上海/深圳/东京/纽约）
- `calculate(expression)` — 执行安全数学计算

## 安装依赖

```bash
pip install slack-bolt openai python-dotenv
```

## 申请 Slack Token

### 1. 创建 Slack App

1. 打开 https://api.slack.com/apps
2. 点击 **Create New App** → **From scratch**
3. 输入 App Name，选择目标 Workspace

### 2. 启用 Socket Mode

1. 进入 **Socket Mode** 页面
2. 开启 **Enable Socket Mode**
3. 记下生成的 **App-Level Token**（以 `xapp-` 开头）→ 即 `SLACK_APP_TOKEN`

### 3. 配置权限 (OAuth & Permissions)

进入 **OAuth & Permissions** → **Scopes** → **Bot Token Scopes**，添加：

| Scope               | 说明               |
|---------------------|--------------------|
| `app_mentions:read` | 读取 @mention 事件  |
| `chat:write`        | 发送消息            |

### 4. 安装到工作区

1. 点击 **Install to Workspace**
2. 授权后获取 **Bot User OAuth Token**（以 `xoxb-` 开头）→ 即 `SLACK_BOT_TOKEN`

### 5. 配置事件订阅 (Event Subscriptions)

1. 进入 **Event Subscriptions** → 开启 **Enable Events**
2. 在 **Subscribe to bot events** 中添加 `app_mention`
3. 保存

## 运行

```bash
# 设置环境变量
export DEEPSEEK_API_KEY=sk-your-key
export SLACK_BOT_TOKEN=xoxb-your-bot-token
export SLACK_APP_TOKEN=xapp-your-app-token

# 启动 Bot
python examples/27_slack_bot/main.py
```

启动后，在 Slack 中 @机器人 即可对话：

```
@MyAgent 北京天气怎么样？
@MyAgent 帮我算一下 123 * 456
```

## 无需真 Token 也能测试 Agent

即使没有 Slack token，也可以直接测试 Agent 功能：

```bash
python -c "
from examples.twentyseven_slack_bot.main import ask_agent
print(ask_agent('北京天气怎么样？'))
print(ask_agent('计算 123 * 456'))
"
```

> 注意：Python 导入路径用下划线 `twentyseven_slack_bot` 而非 `27_slack_bot`

## 部署建议

### Docker

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "examples/27_slack_bot/main.py"]
```

### 环境变量文件 (.env)

```bash
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
SLACK_BOT_TOKEN=xoxb-xxx
SLACK_APP_TOKEN=xapp-xxx
```

## 关键点

1. **Socket Mode** 不需要公网可访问的 URL，开发调试更方便
2. Agent 最多 5 轮工具调用循环，防止死循环
3. 计算工具使用正则白名单 + 受限 `eval`，防止代码注入
4. 回复使用 `thread_ts` 参数，保持在原消息的线程中
5. 所有错误都有 try/except 兜底，不会让用户看到 traceback
6. 生产环境建议增加速率限制和用户权限校验
