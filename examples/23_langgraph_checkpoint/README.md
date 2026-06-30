# LangGraph Checkpoint — 客服流程 + 人工审核

基于 LangGraph StateGraph + SQLite checkpoint 的客服工单流程，演示 interrupt() 暂停人工审核与 checkpoint 持久化恢复。

## 功能

- 客服流程四步：分类（classify）→ 处理建议（triage）→ 人工审核（human_review）→ 回复（generate_reply）
- `interrupt_before=["human_review"]` — 在人工审核节点前自动暂停
- `SqliteSaver` — SQLite checkpoint 持久化，支持中断恢复
- `app.update_state()` — 模拟人工审核审批后继续执行
- `app.get_state()` — 查询任意工单的当前状态和进度

## 安装依赖

```bash
pip install langgraph
```

SQLite 为 Python 内置，无需额外安装。

## 运行

```bash
python examples/23_langgraph_checkpoint/main.py
```

## 关键点

1. **条件路由**：billing/technical 类工单进入人工审核，general 类直接回复
2. **interrupt_before**：编译时指定 `human_review` 节点前暂停，运行到此处时 `get_state().next` 返回待执行节点
3. **update_state**：外部注入审批结果后，`invoke(None, config)` 从暂停点继续
4. **thread_id**：每个工单独立的 thread_id，checkpoint 按 thread 隔离
5. **checkpoint 持久化**：SQLite 文件 `checkpoint.db` 存储所有状态，进程重启后可恢复
