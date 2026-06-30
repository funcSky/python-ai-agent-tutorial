from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import tiktoken
from dotenv import load_dotenv

load_dotenv()

# ── 编码器选择 ────────────────────────────────────────────────────
ENCODING_NAME = os.getenv("TIKTOKEN_ENCODING", "cl100k_base")


# ═══════════════════════════════════════════════════════════════════
# TokenCounter
# ═══════════════════════════════════════════════════════════════════
@dataclass
class TokenCounter:
    """基于 tiktoken 的 token 计数器。"""

    encoding: tiktoken.Encoding = field(default_factory=lambda: tiktoken.get_encoding(ENCODING_NAME))

    def count(self, text: str) -> int:
        """统计单段文本的 token 数。"""
        return len(self.encoding.encode(text))

    def count_messages(self, messages: list[dict[str, str]]) -> int:
        """统计 OpenAI 格式消息列表的 token 数。

        按每条消息 4 token 基础开销 + content token 估算。
        """
        total = 0
        for msg in messages:
            total += 4  # 每条消息的基础开销
            content = msg.get("content", "")
            if isinstance(content, str):
                total += self.count(content)
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and "text" in block:
                        total += self.count(block["text"])
        total += 2  # 回复引导开销
        return total


# ═══════════════════════════════════════════════════════════════════
# ContextBudget
# ═══════════════════════════════════════════════════════════════════
@dataclass
class ContextBudget:
    """上下文预算管理器：管理 token 预算，超限自动截断。"""

    max_tokens: int
    counter: TokenCounter = field(default_factory=TokenCounter)

    def _truncate_text(self, text: str, available: int) -> str:
        """将文本截断到可用 token 数以内。"""
        tokens = self.counter.encoding.encode(text)
        if len(tokens) <= available:
            return text
        # 保留前 available 个 token，末尾加省略标记
        truncated = self.counter.encoding.decode(tokens[:available])
        return truncated + "\n\n[截断：内容过长已裁剪]"

    def trim_messages(
        self, messages: list[dict[str, str]], reserve_for_reply: int = 500
    ) -> list[dict[str, str]]:
        """裁剪消息列表以适应预算。

        策略：
        1. 保留系统消息（system role）
        2. 保留最近的用户消息
        3. 从旧到新丢弃中间消息
        4. 最后一条用户消息内容截断
        """
        available = self.max_tokens - reserve_for_reply
        result: list[dict[str, str]] = []
        system_msgs = [m for m in messages if m.get("role") == "system"]
        other_msgs = [m for m in messages if m.get("role") != "system"]

        # 系统消息优先保留
        for msg in system_msgs:
            used = self.counter.count(msg.get("content", "")) + 4
            if used <= available:
                result.append(msg)
                available -= used

        # 从后往前添加消息（保留最近的）
        kept: list[dict[str, str]] = []
        for msg in reversed(other_msgs):
            content = msg.get("content", "")
            if not isinstance(content, str):
                content = str(content)
            used = self.counter.count(content) + 4
            if used <= available:
                kept.insert(0, msg)
                available -= used
            elif available > 0:
                # 截断此消息
                truncated_content = self._truncate_text(content, available)
                kept.insert(0, {**msg, "content": truncated_content})
                available = 0
                break
            else:
                break

        result.extend(kept)
        return result

    def check(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """检查消息列表是否在预算内，返回统计信息。"""
        used = self.counter.count_messages(messages)
        return {
            "used_tokens": used,
            "max_tokens": self.max_tokens,
            "remaining": self.max_tokens - used,
            "over_budget": used > self.max_tokens,
            "usage_pct": round(used / self.max_tokens * 100, 1),
        }


# ═══════════════════════════════════════════════════════════════════
# 演示
# ═══════════════════════════════════════════════════════════════════
def demo() -> None:
    print("=" * 60)
    print("Token 管理与上下文预算演示")
    print("=" * 60)

    counter = TokenCounter()
    budget = ContextBudget(max_tokens=1000)

    # ── 构造长对话 + 大工具结果 ──────────────────────────────────
    messages: list[dict[str, str]] = [
        {"role": "system", "content": "你是一个有帮助的助手。"},
        {"role": "user", "content": "分析以下全部对话记录："},
        {
            "role": "assistant",
            "content": "好的，我正在调用工具获取数据。" + " 逐步处理中..." * 20,
        },
        {
            "role": "tool",
            "content": "日志内容:\n" + ("[INFO] 请求处理中...\n" * 50),
        },
        {"role": "user", "content": "请总结上述日志的关键问题。"},
    ]

    # ── 截断前 ───────────────────────────────────────────────────
    print(f"\n[原始消息] 共 {len(messages)} 条")
    before = budget.check(messages)
    print(f"  使用 token: {before['used_tokens']} / {before['max_tokens']}")
    print(f"  超预算: {before['over_budget']} (使用率 {before['usage_pct']}%)")

    # ── 截断后 ───────────────────────────────────────────────────
    print(f"\n[截断后消息]")
    trimmed = budget.trim_messages(messages, reserve_for_reply=200)
    after = budget.check(trimmed)
    print(f"  保留 {len(trimmed)} 条消息 (丢弃 {len(messages) - len(trimmed)} 条)")
    print(f"  使用 token: {after['used_tokens']} / {after['max_tokens']}")
    print(f"  超预算: {after['over_budget']} (使用率 {after['usage_pct']}%)")

    # ── 对比展示 ─────────────────────────────────────────────────
    print(f"\n[内容对比]")
    for i, (orig, trim) in enumerate(zip(messages, trimmed)):
        orig_len = len(orig["content"])
        trim_len = len(trim["content"])
        status = "✓ 完整保留" if orig_len == trim_len else f"✗ 截断 {orig_len}→{trim_len} 字符"
        print(f"  [{orig['role']}] {status}")

    # ── 单文本计数演示 ───────────────────────────────────────────
    text = "Hello, how are you? 你好吗？这是一个测试。"
    print(f"\n[单文本计数]「{text}」")
    print(f"  token 数: {counter.count(text)}")


if __name__ == "__main__":
    demo()
