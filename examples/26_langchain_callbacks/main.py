from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid4

from dotenv import load_dotenv

load_dotenv()

# ── 配置 ──────────────────────────────────────────────────────────
LOG_DIR = Path(os.getenv("CALLBACK_LOG_DIR", Path(__file__).parent / "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Try importing LangChain's real LLMResult, fall back to dataclass
try:
    from langchain.schema import LLMResult  # type: ignore[import-untyped]
except ImportError:
    @dataclass
    class LLMResult:  # type: ignore[no-redef]
        generations: list[list[Any]]
        llm_output: dict[str, Any] = field(default_factory=dict)


# ═══════════════════════════════════════════════════════════════════
# 自定义 CallbackHandler（兼容 LangChain 接口）
# ═══════════════════════════════════════════════════════════════════
class TelemetryCallback:
    """全链路可观测 Callback：token、工具调用、耗时、实时打印 + JSON 日志。

    支持两种用法:
    1. 直接调用方法（独立使用，不依赖 LangChain）
    2. 继承 langchain.callbacks.base.BaseCallbackHandler（传入 AgentExecutor）
    """

    def __init__(self, log_file: Optional[Path] = None) -> None:
        self.log_file = log_file or LOG_DIR / f"trace_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.jsonl"
        self._chain_start_times: dict[str, float] = {}
        self._llm_start_times: dict[str, float] = {}
        self._tool_start_times: dict[str, float] = {}

        # 统计累加器
        self.total_llm_calls = 0
        self.total_tool_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_llm_time = 0.0
        self.total_tool_time = 0.0
        self.total_cost_estimate = 0.0

        # 实时打印开关
        self.verbose = os.getenv("VERBOSE", "1") == "1"

    # ── LLM 回调 ──────────────────────────────────────────────────

    def on_llm_start(
        self, serialized: dict[str, Any], prompts: list[str],
        *, run_id: Optional[UUID] = None,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id or uuid4())
        self._llm_start_times[rid] = time.monotonic()
        self.total_llm_calls += 1

        if self.verbose:
            print(f"\n🤖 [LLM #{self.total_llm_calls}] 调用开始")
            preview = str(prompts[0])[:120].replace("\n", " ")
            model = serialized.get("kwargs", {}).get("model", "?")
            print(f"   Model:  {model}")
            print(f"   Prompt: {preview}...")

    def on_llm_end(
        self, response: Any, *, run_id: Optional[UUID] = None, **kwargs: Any
    ) -> None:
        rid = str(run_id) if run_id else ""
        elapsed = self._get_elapsed(rid, self._llm_start_times)
        self.total_llm_time += elapsed

        # Token 统计 - 兼容 LangChain LLMResult 和 OpenAI response
        input_tokens = 0
        output_tokens = 0
        texts: list[str] = []

        if hasattr(response, "llm_output") and response.llm_output:
            token_usage = response.llm_output.get("token_usage", {})
            input_tokens = token_usage.get("prompt_tokens", 0)
            output_tokens = token_usage.get("completion_tokens", 0)
            for gen_list in response.generations:
                for g in gen_list:
                    texts.append(str(g.text)[:200])
        elif hasattr(response, "usage"):
            # OpenAI native response
            usage = response.usage
            input_tokens = usage.prompt_tokens
            output_tokens = usage.completion_tokens
            texts.append(str(response.choices[0].message.content)[:200])

        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens

        # 成本估算 (DeepSeek 价格: ~$0.14/1M input, ~$0.28/1M output)
        cost = (input_tokens / 1_000_000 * 0.14) + (output_tokens / 1_000_000 * 0.28)
        self.total_cost_estimate += cost

        if self.verbose:
            print(f"   ⏱  {elapsed:.2f}s | 输入 {input_tokens}t | 输出 {output_tokens}t | ~${cost:.6f}")
            for t in texts:
                print(f"   📝 回复: {t}")

        self._write_log({
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": "llm_end",
            "call_index": self.total_llm_calls,
            "elapsed": round(elapsed, 3),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_est": round(cost, 8),
            "texts": texts,
        })

    def on_llm_error(
        self, error: BaseException, *, run_id: Optional[UUID] = None, **kwargs: Any
    ) -> None:
        rid = str(run_id) if run_id else ""
        elapsed = self._get_elapsed(rid, self._llm_start_times)
        self.total_llm_time += elapsed

        print(f"   ❌ LLM 错误 ({elapsed:.2f}s): {error}")

        self._write_log({
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": "llm_error",
            "call_index": self.total_llm_calls,
            "elapsed": round(elapsed, 3),
            "error": str(error),
        })

    # ── 工具回调 ──────────────────────────────────────────────────

    def on_tool_start(
        self, serialized: dict[str, Any], input_str: str, *,
        run_id: Optional[UUID] = None,
        parent_run_id: Optional[UUID] = None,
        tags: Optional[list[str]] = None,
        metadata: Optional[dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id or uuid4())
        self._tool_start_times[rid] = time.monotonic()
        self.total_tool_calls += 1
        tool_name = serialized.get("name", "unknown")

        if self.verbose:
            print(f"\n🔧 [Tool #{self.total_tool_calls}] {tool_name}")
            print(f"   参数: {input_str[:200]}")

    def on_tool_end(
        self, output: str, *, run_id: Optional[UUID] = None, **kwargs: Any
    ) -> None:
        rid = str(run_id) if run_id else ""
        elapsed = self._get_elapsed(rid, self._tool_start_times)
        self.total_tool_time += elapsed

        if self.verbose:
            print(f"   ⏱  {elapsed:.2f}s")
            print(f"   结果: {output[:200]}")

        self._write_log({
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": "tool_end",
            "call_index": self.total_tool_calls,
            "elapsed": round(elapsed, 3),
            "output": output[:500],
        })

    def on_tool_error(
        self, error: BaseException, *, run_id: Optional[UUID] = None, **kwargs: Any
    ) -> None:
        rid = str(run_id) if run_id else ""
        elapsed = self._get_elapsed(rid, self._tool_start_times)
        self.total_tool_time += elapsed

        print(f"   ❌ 工具错误 ({elapsed:.2f}s): {error}")

        self._write_log({
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": "tool_error",
            "call_index": self.total_tool_calls,
            "elapsed": round(elapsed, 3),
            "error": str(error),
        })

    # ── Chain 回调 ────────────────────────────────────────────────

    def on_chain_start(
        self, serialized: dict[str, Any], inputs: dict[str, Any], *,
        run_id: Optional[UUID] = None, parent_run_id: Optional[UUID] = None,
        tags: Optional[list[str]] = None, **kwargs: Any,
    ) -> None:
        rid = str(run_id or uuid4())
        self._chain_start_times[rid] = time.monotonic()
        if self.verbose:
            chain = serialized.get("name", serialized.get("id", ["?"])[-1])
            print(f"\n🔗 [Chain] {chain} 开始")

    def on_chain_end(
        self, outputs: dict[str, Any], *, run_id: Optional[UUID] = None, **kwargs: Any
    ) -> None:
        rid = str(run_id) if run_id else ""
        elapsed = self._get_elapsed(rid, self._chain_start_times)
        if self.verbose:
            print(f"   ⏱  {elapsed:.2f}s")

    # ── 统计输出 ──────────────────────────────────────────────────

    def print_summary(self) -> None:
        """打印累积统计。"""
        print("\n" + "=" * 50)
        print("📊 Agent 执行统计")
        print("=" * 50)
        print(f"  LLM 调用次数:    {self.total_llm_calls}")
        print(f"  工具调用次数:    {self.total_tool_calls}")
        print(f"  LLM 总耗时:      {self.total_llm_time:.2f}s")
        print(f"  工具总耗时:      {self.total_tool_time:.2f}s")
        print(f"  输入 tokens:     {self.total_input_tokens}")
        print(f"  输出 tokens:     {self.total_output_tokens}")
        print(f"  预估成本:        ${self.total_cost_estimate:.6f}")
        print(f"  日志文件:        {self.log_file}")
        print("=" * 50)

    # ── 内部 ──────────────────────────────────────────────────────

    def _get_elapsed(self, key: str, store: dict[str, float]) -> float:
        start = store.pop(key, None)
        if start is None:
            return 0.0
        return time.monotonic() - start

    def _write_log(self, record: dict[str, Any]) -> None:
        """追加一行 JSON 到日志文件。"""
        with open(self.log_file, "a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ═══════════════════════════════════════════════════════════════════
# 演示：模拟 Agent 循环
# ═══════════════════════════════════════════════════════════════════
def simulate_agent_loop(callback: TelemetryCallback) -> None:
    """模拟一个 Agent 循环，触发所有 Callback 事件。"""

    # ── Chain 开始 ──
    chain_id = uuid4()
    callback.on_chain_start(
        {"name": "AgentExecutor", "id": ["AgentExecutor"]},
        {"input": "查询北京天气和计算 100*5"},
        run_id=chain_id,
    )

    # ── 第1次 LLM 调用：决定调用哪个工具 ──
    llm_id1 = uuid4()
    callback.on_llm_start(
        {"kwargs": {"model": "deepseek-chat"}},
        ["你是一个助手。用户: 查询北京天气"],
        run_id=llm_id1,
    )
    time.sleep(0.5)
    mock_result1 = LLMResult(
        generations=[[type("Gen", (), {
            "text": "我来查询天气和计算"
        })()]],
        llm_output={
            "token_usage": {"prompt_tokens": 240, "completion_tokens": 30},
            "model_name": "deepseek-chat",
        },
    )
    callback.on_llm_end(mock_result1, run_id=llm_id1)

    # ── 工具调用 1: get_weather ──
    tool_id1 = uuid4()
    callback.on_tool_start(
        {"name": "get_weather"}, '{"city": "北京"}', run_id=tool_id1,
    )
    time.sleep(0.3)
    callback.on_tool_end(
        '{"city":"北京","weather":"晴","temperature":22,"humidity":45}',
        run_id=tool_id1,
    )

    # ── 工具调用 2: calculate ──
    tool_id2 = uuid4()
    callback.on_tool_start(
        {"name": "calculate"}, '{"expression": "100*5"}', run_id=tool_id2,
    )
    time.sleep(0.1)
    callback.on_tool_end('{"expression":"100*5","result":500}', run_id=tool_id2)

    # ── 第2次 LLM 调用：生成最终回复 ──
    llm_id2 = uuid4()
    callback.on_llm_start(
        {"kwargs": {"model": "deepseek-chat"}},
        ["工具返回: 北京晴22°C, 100*5=500。请给用户最终答案。"],
        run_id=llm_id2,
    )
    time.sleep(0.8)
    mock_result2 = LLMResult(
        generations=[[type("Gen", (), {
            "text": "北京今天晴天，气温22°C，湿度45%。100乘以5等于500。"
        })()]],
        llm_output={
            "token_usage": {"prompt_tokens": 180, "completion_tokens": 32},
            "model_name": "deepseek-chat",
        },
    )
    callback.on_llm_end(mock_result2, run_id=llm_id2)

    # ── Chain 结束 ──
    callback.on_chain_end(
        {"output": "北京今天晴天，气温22°C。100乘以5等于500。"},
        run_id=chain_id,
    )


# ═══════════════════════════════════════════════════════════════════
# 集成到 LangChain 的辅助方法
# ═══════════════════════════════════════════════════════════════════
def integrate_with_langchain(callback: TelemetryCallback) -> Any:
    """演示如何将 TelemetryCallback 集成到 LangChain AgentExecutor。

    使用时解注释以下代码并确保已安装 langchain:

        from langchain.agents import AgentExecutor, create_tool_calling_agent
        from langchain_openai import ChatOpenAI

        callback = TelemetryCallback()
        llm = ChatOpenAI(
            model="deepseek-chat",
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url="https://api.deepseek.com",
        )
        executor = AgentExecutor(
            agent=create_tool_calling_agent(llm, tools, prompt),
            tools=tools,
            callbacks=[callback],  # ← 注入回调
        )
        executor.invoke({"input": "..."})
        callback.print_summary()
    """
    print("\n💡 集成提示:")
    print("   from langchain.agents import AgentExecutor")
    print("   executor = AgentExecutor(..., callbacks=[callback])")
    return None


# ═══════════════════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════════════════
def main() -> None:
    print("=" * 50)
    print("LangChain Callback — 全链路可观测演示")
    print("=" * 50)
    print(f"日志目录: {LOG_DIR}")
    print()

    callback = TelemetryCallback()
    simulate_agent_loop(callback)
    callback.print_summary()

    print(f"\n所有事件已记录到: {callback.log_file}")
    print(f"查看: cat {callback.log_file}")


if __name__ == "__main__":
    main()
