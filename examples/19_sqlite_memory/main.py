from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

import db

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
SESSION_ID = os.getenv("AGENT_SESSION_ID", "default_user")
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)

SYSTEM_PROMPT = (
    "你是一个带持久化记忆的 AI 助手。"
    "你可以记住用户的偏好和之前聊过的内容。"
    "回答要简洁友好。"
)

# ── 记忆关键词检测 ────────────────────────────────────────────────
def detect_preference_command(text: str) -> dict[str, str] | None:
    """检测「记住我xxx」格式的偏好设置命令，返回 {key: value} 或 None。"""
    patterns = [
        r"记住我[的]?名字[是叫]?\s*(.+)",
        r"记住我[的]?爱好[是]?\s*(.+)",
        r"记住我[喜欢]?\s*(.+)",
        r"记住我[的]?(.+?)[是是为]\s*(.+)",
        r"我叫\s*(.+?)[，,]?\s*记住",
        r"记住[：:]\s*(.+?)\s*[=＝]\s*(.+)",
    ]
    for pattern in patterns:
        m = re.match(pattern, text)
        if m:
            groups = m.groups()
            if len(groups) == 1:
                return {"name": groups[0].strip()}
            return {groups[0].strip(): groups[1].strip()}
    return None


def parse_key_value(text: str) -> dict[str, str] | None:
    """从文本中解析 key=value 或 key:value 格式。"""
    m = re.match(r"(.+?)\s*[=＝:：]\s*(.+)", text)
    if m:
        return {m.group(1).strip(): m.group(2).strip()}
    return None


# ── 对话上下文构建 ────────────────────────────────────────────────
def build_context(session_id: str) -> list[dict[str, Any]]:
    """从 SQLite 加载历史和偏好，构建初始消息列表。"""
    messages: list[dict[str, Any]] = []

    # 加载用户偏好
    prefs = db.get_preferences(session_id)
    if prefs:
        pref_lines = "\n".join(f"- {k}: {v}" for k, v in prefs.items())
        system_extra = f"\n\n已知用户信息：\n{pref_lines}"
        messages.append({"role": "system", "content": SYSTEM_PROMPT + system_extra})
    else:
        messages.append({"role": "system", "content": SYSTEM_PROMPT})

    # 加载最近对话历史
    recent = db.get_recent_messages(session_id, limit=10)
    if recent:
        messages.extend(recent)

    return messages


# ── Agent 对话 ────────────────────────────────────────────────────
def chat(user_input: str, messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """发送消息并获取回复，自动维护 messages 列表。"""
    messages.append({"role": "user", "content": user_input})

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
    )
    content = response.choices[0].message.content or ""
    messages.append({"role": "assistant", "content": content})
    return content, messages


# ── 主流程 ────────────────────────────────────────────────────────
def main() -> None:
    print("=== SQLite 持久化记忆 Agent ===\n")

    # 1. 初始化数据库
    db.create_tables()
    print(f"[数据库] {db.DB_PATH}")
    print(f"[Session] {SESSION_ID}")
    print(f"[模型] {MODEL}\n")

    # 2. 加载已有记忆
    prefs = db.get_preferences(SESSION_ID)
    msg_count = db.get_message_count(SESSION_ID)
    print(f"[加载记忆] {msg_count} 条历史消息, {len(prefs)} 项偏好")
    if prefs:
        for k, v in prefs.items():
            print(f"  - {k}: {v}")

    # 3. 构建初始上下文
    messages = build_context(SESSION_ID)

    print("\n" + "=" * 60)
    print("开始对话。输入 exit 退出。")
    print("试试说：记住我名字叫小明 / 记住我爱好是编程 / 我叫什么？")
    print("=" * 60)

    # 4. 对话循环
    while True:
        try:
            user_input = input("\n你: ").strip()
            if user_input.lower() in {"exit", "quit", "q"}:
                break
            if not user_input:
                continue

            # 保存用户消息
            db.save_message(SESSION_ID, "user", user_input)

            # 检测偏好设置命令
            pref_cmd = detect_preference_command(user_input)
            if pref_cmd:
                for k, v in pref_cmd.items():
                    db.set_preference(SESSION_ID, k, v)
                    print(f"[已记住] {k} = {v}")
                    # 将偏好注入到当前 messages 中
                    if messages:
                        existing_system = messages[0]["content"]
                        if f"{k}: {v}" not in existing_system:
                            messages[0]["content"] += f"\n- {k}: {v}"
                # 生成确认回复
                keys = list(pref_cmd.keys())
                reply = f"好的，我已经记住了你的{keys[0]}是{pref_cmd[keys[0]]}！"
            else:
                # 正常对话
                reply, messages = chat(user_input, messages)

            # 保存助手回复
            db.save_message(SESSION_ID, "assistant", reply)

            # 检查回复中是否包含偏好信息
            for line in reply.split("\n"):
                kv = parse_key_value(line.strip())
                if kv:
                    for k, v in kv.items():
                        if k not in ("name", "名字", "爱好", "偏好") and len(k) < 20:
                            db.set_preference(SESSION_ID, k, v)

            print(f"\n助手: {reply}")

        except (KeyboardInterrupt, EOFError):
            break

    # 5. 显示会话统计
    final_count = db.get_message_count(SESSION_ID)
    print(f"\n[会话结束] 共 {final_count} 条消息已持久化到 {db.DB_PATH}")


if __name__ == "__main__":
    main()
