from __future__ import annotations

import json
import os
import sqlite3
from typing import Any

DB_PATH = os.path.join(os.path.dirname(__file__), "agent_memory.db")


def get_connection() -> sqlite3.Connection:
    """获取数据库连接，启用 WAL 模式和外键约束。"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def create_tables() -> None:
    """创建对话历史和用户偏好表（幂等）。"""
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system', 'tool')),
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_messages_session
            ON messages(session_id, created_at);

        CREATE TABLE IF NOT EXISTS preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(session_id, key)
        );

        CREATE INDEX IF NOT EXISTS idx_preferences_session
            ON preferences(session_id);
    """)
    conn.commit()
    conn.close()


def save_message(session_id: str, role: str, content: str) -> int:
    """保存一条消息，返回消息 ID。"""
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
        (session_id, role, content),
    )
    conn.commit()
    msg_id = cursor.lastrowid
    conn.close()
    return msg_id


def get_recent_messages(session_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """获取指定 session 的最近 N 条消息（按时间倒序再正序）。"""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT role, content FROM (
            SELECT role, content FROM messages
            WHERE session_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        ) ORDER BY created_at ASC
        """,
        (session_id, limit),
    ).fetchall()
    conn.close()
    return [{"role": row["role"], "content": row["content"]} for row in rows]


def set_preference(session_id: str, key: str, value: str) -> bool:
    """写入或更新一条用户偏好。"""
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO preferences (session_id, key, value, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(session_id, key) DO UPDATE SET
            value = excluded.value,
            updated_at = CURRENT_TIMESTAMP
        """,
        (session_id, key, value),
    )
    conn.commit()
    conn.close()
    return True


def get_preferences(session_id: str) -> dict[str, str]:
    """获取指定 session 的所有偏好，返回 {key: value} 字典。"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT key, value FROM preferences WHERE session_id = ?",
        (session_id,),
    ).fetchall()
    conn.close()
    return {row["key"]: row["value"] for row in rows}


def delete_preference(session_id: str, key: str) -> bool:
    """删除一条用户偏好。"""
    conn = get_connection()
    conn.execute(
        "DELETE FROM preferences WHERE session_id = ? AND key = ?",
        (session_id, key),
    )
    conn.commit()
    deleted = conn.total_changes > 0
    conn.close()
    return deleted


def clear_session_messages(session_id: str) -> int:
    """清空指定 session 的对话历史，返回删除条数。"""
    conn = get_connection()
    cursor = conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
    conn.commit()
    count = cursor.rowcount
    conn.close()
    return count


def get_message_count(session_id: str) -> int:
    """获取指定 session 的消息总数。"""
    conn = get_connection()
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM messages WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    conn.close()
    return row["cnt"] if row else 0
