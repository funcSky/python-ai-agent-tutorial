# SQLite 持久化记忆

使用 SQLite 持久化对话历史和用户偏好，Agent 启动时自动加载记忆，每轮对话自动保存。

## 功能

- **db.py** 封装数据库操作：
  - `create_tables()` — 创建 messages 和 preferences 表（幂等）
  - `save_message()` / `get_recent_messages()` — 消息存取
  - `set_preference()` / `get_preferences()` / `delete_preference()` — 偏好管理
  - `clear_session_messages()` / `get_message_count()` — 会话管理
- Agent 启动时从 SQLite 加载历史和偏好到上下文
- 每轮对话自动保存 user/assistant 消息
- 用户说「记住我xxx」时自动解析并写入偏好表

## 依赖

标准库 `sqlite3`，无需额外安装。

## 运行

```bash
python examples/19_sqlite_memory/main.py
```

首次运行会创建 `agent_memory.db` 文件。重启后自动加载之前的对话历史和偏好。

## 使用示例

```
你: 你好，我是小明
助手: 你好小明！有什么可以帮你的？

你: 记住我爱好是编程
[已记住] 爱好 = 编程
助手: 好的，我已经记住了你的爱好是编程！

你: 记住我名字叫小明
[已记住] name = 小明
助手: 好的，我已经记住了你的名字是小明！

你: 我叫什么名字？
助手: 根据我的记忆，你的名字是小明。你的爱好是编程。
```

## 关键点

1. WAL 模式提升并发读写性能
2. `ON CONFLICT ... DO UPDATE` 实现偏好 upsert
3. 消息按 `created_at DESC` 取最近 N 条再正序，保证上下文顺序正确
4. 偏好通过 `detect_preference_command` 正则检测，支持多种中文表达
5. 加载时偏好注入 system prompt，让 LLM 每次都能感知
6. 可通过 `AGENT_SESSION_ID` 环境变量区分不同用户会话
