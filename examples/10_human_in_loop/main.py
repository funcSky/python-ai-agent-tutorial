from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Literal


# ── 操作定义 ────────────────────────────────────────────────────
@dataclass
class PendingAction:
    """等待人工确认的待执行操作。"""

    action_id: str
    name: str
    description: str
    risk_level: Literal["low", "medium", "high"]
    details: dict[str, Any] = field(default_factory=dict)
    executor: Callable[[], dict[str, Any]] | None = None


# ── 模拟高风险操作 ──────────────────────────────────────────────
def send_email(to: str, subject: str, body: str) -> dict[str, Any]:
    """模拟发送邮件（实际不发送，仅打印预览）。"""
    print(f"\n  收件人：{to}")
    print(f"  主题：{subject}")
    print(f"  正文：{body[:100]}{'...' if len(body) > 100 else ''}")
    return {"ok": True, "data": {"message_id": f"msg_{int(time.time())}", "to": to}, "error": None}


def delete_file(path: str) -> dict[str, Any]:
    """模拟删除文件（实际不删除，仅打印警告）。"""
    if not os.path.exists(path):
        return {"ok": False, "data": None, "error": f"文件不存在：{path}"}
    size = os.path.getsize(path)
    print(f"\n  文件路径：{path}")
    print(f"  文件大小：{size} 字节")
    return {"ok": True, "data": {"path": path, "size": size, "deleted": True}, "error": None}


# ── 人工确认控制器 ──────────────────────────────────────────────
class HumanInTheLoop:
    """模拟 LangGraph interrupt 机制：高风险操作暂停并等待人工确认。

    真实 LangGraph 中通过 graph.interrupt() 暂停执行，
    这里我们用 input() 模拟交互确认流程。"""

    def __init__(self, auto_confirm: bool = False):
        self.auto_confirm = auto_confirm
        self.history: list[dict[str, Any]] = []

    def request_approval(self, action: PendingAction) -> bool:
        """展示操作预览，等待用户确认。返回 True/False。"""
        print("\n" + "=" * 50)
        print(f"⚠️  高风险操作需要确认")
        print(f"操作 ID：{action.action_id}")
        print(f"操作名称：{action.name}")
        print(f"风险等级：{action.risk_level.upper()}")
        print(f"操作描述：{action.description}")
        if action.details:
            print("操作详情：")
            for key, value in action.details.items():
                print(f"  - {key}: {value}")
        print("=" * 50)

        if self.auto_confirm:
            print("[自动确认模式] 已自动批准。")
            self.history.append({"action_id": action.action_id, "approved": True})
            return True

        while True:
            choice = input("确认执行此操作？(yes/no): ").strip().lower()
            if choice in {"yes", "y"}:
                self.history.append({"action_id": action.action_id, "approved": True})
                return True
            elif choice in {"no", "n"}:
                self.history.append({"action_id": action.action_id, "approved": False})
                return False
            else:
                print("请输入 yes 或 no")

    def execute(self, action: PendingAction) -> dict[str, Any]:
        """完整的执行流程：确认 → 执行 → 记录。"""
        # 低风险操作直接执行
        if action.risk_level == "low":
            print(f"\n[低风险操作] {action.name} → 直接执行")
            result = action.executor() if action.executor else {"ok": False, "data": None, "error": "无执行器"}
            self.history.append({"action_id": action.action_id, "executed": True, "result": result})
            return result

        # 中高风险操作需要确认
        approved = self.request_approval(action)
        if not approved:
            print(f"\n✗ 用户取消了操作「{action.name}」")
            return {"ok": False, "data": None, "error": "用户取消操作"}

        print(f"\n✓ 正在执行「{action.name}」...")
        result = action.executor() if action.executor else {"ok": False, "data": None, "error": "无执行器"}
        if result["ok"]:
            print(f"✓ 操作完成：{result['data']}")
        else:
            print(f"✗ 操作失败：{result['error']}")
        self.history.append({"action_id": action.action_id, "executed": True, "result": result})
        return result

    def get_history(self) -> list[dict[str, Any]]:
        return list(self.history)


# ── 演示流程 ────────────────────────────────────────────────────
def main() -> None:
    print("=== Human-in-the-Loop 人工确认 ===\n")
    print("Agent 在执行高风险操作前会暂停并请求确认。\n")

    agent = HumanInTheLoop()

    # 场景 1：高风险操作 - 发送邮件
    action1 = PendingAction(
        action_id="act_001",
        name="发送营销邮件",
        description="向 1000 个用户发送促销邮件",
        risk_level="high",
        details={
            "收件人数": 1000,
            "邮件主题": "618大促来袭，全场5折起",
            "预估成本": "0.10 元/封 ≈ 100 元",
        },
        executor=lambda: send_email(
            to="users@list.internal",
            subject="618大促来袭，全场5折起",
            body="亲爱的用户，618年中大促..." + "更多内容" * 50,
        ),
    )
    result1 = agent.execute(action1)
    print(f"\n最终结果：{result1['ok']}")

    # 场景 2：高风险操作 - 删除文件
    # 创建一个临时文件用于演示
    temp_path = "/tmp/human_in_loop_demo.txt"
    with open(temp_path, "w") as f:
        f.write("这是临时文件，用于演示人工确认删除操作。\n" * 10)

    action2 = PendingAction(
        action_id="act_002",
        name="删除日志文件",
        description="清理 30 天前的系统日志文件",
        risk_level="high",
        details={
            "文件路径": temp_path,
            "文件数量": 1,
            "影响范围": "系统日志归档",
        },
        executor=lambda: delete_file(temp_path),
    )
    result2 = agent.execute(action2)
    print(f"\n最终结果：{result2['ok']}")

    # 场景 3：低风险操作 - 无需确认
    action3 = PendingAction(
        action_id="act_003",
        name="查询用户信息",
        description="从数据库读取用户基本信息",
        risk_level="low",
        details={"用户 ID": "U12345", "查询字段": "姓名、邮箱"},
        executor=lambda: {"ok": True, "data": {"name": "张三", "email": "zhang@example.com"}, "error": None},
    )
    result3 = agent.execute(action3)
    print(f"\n最终结果：{result3['ok']}")

    # 打印历史
    print("\n" + "=" * 50)
    print("操作历史：")
    for entry in agent.get_history():
        print(f"  - {entry['action_id']}: {entry}")


if __name__ == "__main__":
    main()
