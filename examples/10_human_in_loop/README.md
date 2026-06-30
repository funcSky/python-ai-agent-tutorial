# Human-in-the-Loop（人工确认）

模拟 LangGraph `interrupt` 机制：Agent 在执行高风险操作（发邮件、删文件）前暂停并展示操作预览，等待用户输入 yes/no 后再执行或取消。

## 功能

- `PendingAction`：封装待确认操作（名称、风险等级、详情、执行器）
- `HumanInTheLoop`：确认控制器，支持 auto_confirm 模式
- 三级风险：low（自动执行）、medium（需确认）、high（需确认）
- 操作历史记录
- 模拟发邮件和删文件两个真实高风险场景

## 运行

```bash
python examples/10_human_in_loop/main.py
```

交互式确认：输入 `yes`/`no` 决定是否执行高风险操作。

## 关键点

1. 风险等级路由：low 直接执行，medium/high 需要人工确认
2. `request_approval()` 展示操作预览并等待用户输入
3. 所有操作记录到 history，可审计追溯
4. 模式与 LangGraph `interrupt()` 一致：暂停 → 外部确认 → 继续
