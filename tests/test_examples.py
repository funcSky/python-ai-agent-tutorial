from __future__ import annotations

import importlib
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Pre-mock openai to allow importing modules that use it at module level
# ---------------------------------------------------------------------------
_mock_openai = MagicMock()
_mock_openai.OpenAI = MagicMock()
sys.modules["openai"] = _mock_openai


def _import_example(name: str):
    """Import an example module by its directory name using importlib."""
    base = Path(__file__).resolve().parent.parent / "examples"
    mod_path = base / name / "main.py"
    spec = importlib.util.spec_from_file_location(f"examples.{name}", mod_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"examples.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


# ══════════════════════════════════════════════════════════════════
# Tests for examples/01_pure_python_agent
# ══════════════════════════════════════════════════════════════════
class TestPurePythonAgent(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("01_pure_python_agent")

    def test_calculator_valid_expression(self):
        result = self.module.calculator("3 * (4 + 5)")
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"], 27)
        self.assertIsNone(result["error"])

    def test_calculator_invalid_expression(self):
        result = self.module.calculator("__import__('os').system('ls')")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["data"])
        self.assertIsNotNone(result["error"])

    def test_search_docs_found(self):
        result = self.module.search_docs("agent")
        self.assertTrue(result["ok"])
        self.assertIn("agent", result["data"])

    def test_search_docs_not_found(self):
        result = self.module.search_docs("xyzzy_nonexistent")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "没有找到相关文档")

    def test_agent_loop_calc(self):
        answer = self.module.run_agent("calc 10 + 20")
        self.assertIn("30", answer)

    def test_agent_loop_doc(self):
        answer = self.module.run_agent("doc agent")
        self.assertIn("Agent", answer)

    def test_agent_loop_max_steps(self):
        answer = self.module.run_agent("unknown_command_xyz", max_steps=1)
        self.assertIn("我可以处理", answer)

    def test_search_docs_multiple_matches(self):
        """搜索通用关键词 'a' 应匹配所有 3 篇文档（agent/tool/rag 都含 'a'）"""
        result = self.module.search_docs("a")
        self.assertTrue(result["ok"])
        self.assertIsInstance(result["data"], dict)
        self.assertEqual(len(result["data"]), 3)
        self.assertIn("agent", result["data"])
        self.assertIn("tool", result["data"])
        self.assertIn("rag", result["data"])

    def test_unknown_tool(self):
        """验证 TOOLS 注册表完整性：不存在未知工具，所有已注册工具可调用"""
        self.assertNotIn("nonexistent_tool", self.module.TOOLS)
        self.assertEqual(len(self.module.TOOLS), 2)
        for name, func in self.module.TOOLS.items():
            self.assertTrue(callable(func), f"工具 {name} 必须是可调用的")
            result = func("test")
            self.assertIn("ok", result)
            self.assertIn("data", result)
            self.assertIn("error", result)


# ══════════════════════════════════════════════════════════════════
# Tests for examples/05_rag_agent
# ══════════════════════════════════════════════════════════════════
class TestRagAgent(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("05_rag_agent")

    def test_retrieve_finds_docs(self):
        docs = self.module.retrieve("Agent 记忆")
        self.assertGreater(len(docs), 0)
        self.assertTrue(any("记忆" in doc.text for doc in docs))

    def test_retrieve_no_match(self):
        # Use a query with all uncommon characters to avoid loose matching
        docs = self.module.retrieve("qqqqqqqqqqqqqqqqqq")
        self.assertEqual(len(docs), 0)

    def test_answer_with_context_no_docs(self):
        result = self.module.answer_with_context("test", [])
        self.assertIn("没有检索到相关资料", result)

    def test_answer_with_context_has_docs(self):
        Document = self.module.Document
        docs = [Document(source="test.md", text="这是一个测试文档")]
        result = self.module.answer_with_context("test", docs)
        self.assertIn("根据检索资料", result)
        self.assertIn("测试文档", result)

    def test_retrieve_partial_match(self):
        """单字查询 '记忆' 应命中 memory.md（含部分匹配逻辑）"""
        docs = self.module.retrieve("记忆")
        self.assertGreater(len(docs), 0)
        memories = [doc for doc in docs if "记忆" in doc.text]
        self.assertGreater(len(memories), 0,
                           "应至少有一个文档包含 '记忆'")


# ══════════════════════════════════════════════════════════════════
# Tests for examples/10_human_in_loop
# ══════════════════════════════════════════════════════════════════
class TestHumanInLoop(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("10_human_in_loop")

    def test_low_risk_auto_executes(self):
        agent = self.module.HumanInTheLoop(auto_confirm=False)
        action = self.module.PendingAction(
            action_id="low_001",
            name="查询用户信息",
            description="读取用户基本信息",
            risk_level="low",
            executor=lambda: {"ok": True, "data": {"name": "张三"}, "error": None},
        )
        result = agent.execute(action)
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["name"], "张三")
        self.assertEqual(len(agent.get_history()), 1)

    def test_high_risk_auto_confirm(self):
        agent = self.module.HumanInTheLoop(auto_confirm=True)
        action = self.module.PendingAction(
            action_id="high_001",
            name="发送邮件",
            description="群发营销邮件",
            risk_level="high",
            executor=lambda: {"ok": True, "data": {"sent": True}, "error": None},
        )
        result = agent.execute(action)
        self.assertTrue(result["ok"])
        history = agent.get_history()
        # request_approval adds 1, execute adds 1 => 2
        self.assertGreaterEqual(len(history), 1)
        approved_entries = [h for h in history if h.get("approved")]
        self.assertTrue(any(h.get("approved") for h in history))

    def test_high_risk_denied_by_user(self):
        agent = self.module.HumanInTheLoop(auto_confirm=False)
        action = self.module.PendingAction(
            action_id="high_002",
            name="删除文件",
            description="清理日志文件",
            risk_level="high",
            executor=lambda: {"ok": True, "data": {}, "error": None},
        )
        with patch("builtins.input", side_effect=["n", "no"]):
            result = agent.execute(action)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "用户取消操作")

    def test_history_tracks_all_actions(self):
        agent = self.module.HumanInTheLoop(auto_confirm=True)
        for i in range(3):
            action = self.module.PendingAction(
                action_id=f"act_{i}",
                name=f"任务{i}",
                description="测试",
                risk_level="low",
                executor=lambda: {"ok": True, "data": {}, "error": None},
            )
            agent.execute(action)
        self.assertGreaterEqual(len(agent.get_history()), 3)


# ══════════════════════════════════════════════════════════════════
# Tests for examples/11_logging_tracing
# ══════════════════════════════════════════════════════════════════
class TestLoggingTracing(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("11_logging_tracing")

    def test_estimate_tokens(self):
        result = self.module._estimate_tokens("hello world")
        self.assertEqual(result, 11)

    def test_truncate_short(self):
        result = self.module._truncate("short", max_len=10)
        self.assertEqual(result, "short")

    def test_truncate_long(self):
        result = self.module._truncate("this is a long text that should be truncated", max_len=10)
        self.assertEqual(len(result), 13)
        self.assertTrue(result.endswith("..."))

    def test_log_step_writes_json(self):
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".jsonl") as f:
            log_path = f.name

        try:
            import logging
            logger = logging.getLogger("test_tracer")
            logger.setLevel(logging.DEBUG)
            fh = logging.FileHandler(log_path, encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(message)s"))
            logger.addHandler(fh)

            with patch.object(self.module, "logger", logger):
                self.module.log_step(
                    run_id="test123",
                    step=1,
                    event="model_call",
                    model_input_summary="测试输入",
                    elapsed_ms=150.5,
                    token_estimate=42,
                    model_output="测试输出",
                )

            logger.removeHandler(fh)
            fh.close()

            with open(log_path, encoding="utf-8") as f:
                content = f.read().strip()
            self.assertTrue(content, "Log file should not be empty")
            entry = json.loads(content)
            self.assertEqual(entry["run_id"], "test123")
            self.assertEqual(entry["step"], 1)
            self.assertEqual(entry["event"], "model_call")
            self.assertEqual(entry["token_estimate"], 42)
            self.assertEqual(entry["elapsed_ms"], 150.5)
        finally:
            os.unlink(log_path)

    def test_search_knowledge_base_found(self):
        result = self.module.search_knowledge_base("退货政策")
        self.assertTrue(result["ok"])
        self.assertIn("30 天", result["data"]["result"])

    def test_calculate_price(self):
        result = self.module.calculate_price("widget", 3)
        self.assertTrue(result["ok"])
        self.assertAlmostEqual(result["data"]["total"], 29.7)
        self.assertAlmostEqual(result["data"]["unit_price"], 9.9)


# ══════════════════════════════════════════════════════════════════
# Tests for examples/12_error_retry
# ══════════════════════════════════════════════════════════════════
class TestErrorRetry(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("12_error_retry")

    def test_transient_error_type(self):
        err = self.module.TransientError("网络超时")
        self.assertIsInstance(err, Exception)

    def test_rate_limit_error_type(self):
        err = self.module.RateLimitError("限流")
        self.assertIsInstance(err, Exception)

    def test_fatal_error_type(self):
        err = self.module.FatalError("权限不足")
        self.assertIsInstance(err, Exception)

    def test_execute_tool_success(self):
        result = self.module._execute_tool("get_order_status", {"order_id": "A10086"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["data"]["status"], "shipped")

    def test_get_fallback_order(self):
        result = self.module._get_fallback("get_order_status", {"order_id": "A10086"})
        self.assertIn("data", result)
        self.assertEqual(result["data"]["status"], "unknown")
        self.assertIn("暂无法查询", result["data"]["message"])

    def test_get_fallback_policy(self):
        result = self.module._get_fallback("search_policy", {"keyword": "退货"})
        self.assertIn("data", result)
        self.assertIn("系统繁忙", result["data"]["result"])


# ══════════════════════════════════════════════════════════════════
# Tests for examples/22_rate_limiter
# ══════════════════════════════════════════════════════════════════
class TestRateLimiter(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("22_rate_limiter")

    def test_token_bucket_initial_capacity(self):
        bucket = self.module.TokenBucket(capacity=10, refill_rate=2.0)
        self.assertAlmostEqual(bucket.available, 10.0, places=1)

    def test_token_bucket_consume_all(self):
        bucket = self.module.TokenBucket(capacity=5, refill_rate=100.0)
        for _ in range(5):
            self.assertTrue(bucket.consume())
        self.assertFalse(bucket.consume())
        self.assertLess(bucket.available, 1.0)

    def test_token_bucket_refill(self):
        bucket = self.module.TokenBucket(capacity=5, refill_rate=10.0)
        for _ in range(5):
            bucket.consume()
        self.assertLess(bucket.available, 1.0)
        time.sleep(0.3)
        self.assertGreater(bucket.available, 1.0)

    def test_token_bucket_wait_and_consume(self):
        bucket = self.module.TokenBucket(capacity=3, refill_rate=10.0)
        for _ in range(3):
            bucket.consume()
        result = bucket.wait_and_consume(timeout=2.0)
        self.assertTrue(result)

    def test_sliding_window_initial_state(self):
        window = self.module.SlidingWindow(max_requests=5, window_seconds=1.0)
        self.assertEqual(window.current_count, 0)

    def test_sliding_window_allows_up_to_limit(self):
        window = self.module.SlidingWindow(max_requests=5, window_seconds=60.0)
        for i in range(5):
            self.assertTrue(window.allow(), f"Request {i+1} should be allowed")
        self.assertFalse(window.allow())
        self.assertEqual(window.current_count, 5)

    def test_sliding_window_trim_old(self):
        window = self.module.SlidingWindow(max_requests=3, window_seconds=0.1)
        for _ in range(3):
            window.allow()
        self.assertEqual(window.current_count, 3)
        time.sleep(0.2)
        self.assertEqual(window.current_count, 0)
        self.assertTrue(window.allow())

    def test_rate_limited_agent_bucket_rejection(self):
        bucket = self.module.TokenBucket(capacity=0, refill_rate=0.0)
        agent = self.module.RateLimitedAgent("test", bucket=bucket)
        result = agent.call(lambda: "ok")
        self.assertIsNone(result)
        self.assertEqual(agent._stats["rejected"], 1)

    def test_rate_limited_agent_window_rejection(self):
        window = self.module.SlidingWindow(max_requests=0, window_seconds=60.0)
        agent = self.module.RateLimitedAgent("test", window=window)
        result = agent.call(lambda: "ok")
        self.assertIsNone(result)
        self.assertEqual(agent._stats["rejected"], 1)

    def test_rate_limited_agent_success(self):
        agent = self.module.RateLimitedAgent("test")
        call_count = {"n": 0}

        def work():
            call_count["n"] += 1
            return "success"

        result = agent.call(work)
        self.assertEqual(result, "success")
        self.assertEqual(call_count["n"], 1)
        self.assertEqual(agent._stats["calls"], 1)

    def test_sliding_window_edge(self):
        """边界测试：窗口刚满时立即过期一个旧请求，新请求应立即通过"""
        window = self.module.SlidingWindow(max_requests=2, window_seconds=0.05)
        # 先用满窗口
        self.assertTrue(window.allow())
        self.assertTrue(window.allow())
        self.assertFalse(window.allow())
        # 等待窗口过期
        time.sleep(0.1)
        self.assertEqual(window.current_count, 0)
        self.assertTrue(window.allow())


# ══════════════════════════════════════════════════════════════════
# Tests for calculator eval security (deep safety checks)
# ══════════════════════════════════════════════════════════════════
class TestCalculatorEvalSecurity(unittest.TestCase):
    """深入测试 safe_eval_math 的安全性：阻止各种注入攻击"""

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("01_pure_python_agent")

    def test_import_blocked(self):
        """__import__ 和 import 语句必须被阻止"""
        dangerous = [
            "__import__('os').system('ls')",
            "__import__('subprocess').check_output('ls')",
            "import os; os.system('ls')",
        ]
        for expr in dangerous:
            result = self.module.calculator(expr)
            self.assertFalse(result["ok"], f"表达式应被阻止: {expr}")

    def test_builtin_attack_blocked(self):
        """eval 相关和内置函数注入必须被阻止"""
        dangerous = [
            "eval('1+1')",
            "exec('print(1)')",
            "open('/etc/passwd').read()",
            "__builtins__",
        ]
        for expr in dangerous:
            result = self.module.calculator(expr)
            self.assertFalse(result["ok"], f"表达式应被阻止: {expr}")

    def test_code_execution_blocked(self):
        """compile/globals 语法应被 AST 解析拒绝"""
        dangerous = [
            "compile('print(1)', '', 'exec')",
            "globals()",
            "locals()",
            "__loader__",
        ]
        for expr in dangerous:
            result = self.module.calculator(expr)
            self.assertFalse(result["ok"], f"表达式应被阻止: {expr}")

    def test_attribute_access_blocked(self):
        """对象属性访问应被 safe_eval_math 拒绝"""
        dangerous = [
            "().__class__.__bases__[0].__subclasses__()",
            "(1).__class__",
            "''.__class__.__mro__",
        ]
        for expr in dangerous:
            result = self.module.calculator(expr)
            self.assertFalse(result["ok"], f"表达式应被阻止: {expr}")

    def test_safe_expressions_still_work(self):
        """正常数学表达式应继续工作"""
        cases = [
            ("2 + 3 * 4", 14),
            ("(10 - 3) * 2", 14),
            ("-5 + 3", -2),
            ("2 ** 8", 256),
            ("10 / 4", 2.5),
        ]
        for expr, expected in cases:
            result = self.module.calculator(expr)
            self.assertTrue(result["ok"], f"正常表达式应通过: {expr}")
            self.assertEqual(result["data"], expected,
                             f"{expr} 应等于 {expected}，实际 {result['data']}")


# ══════════════════════════════════════════════════════════════════
# Tests for tool result structure consistency
# ══════════════════════════════════════════════════════════════════
class TestToolResultFormat(unittest.TestCase):
    """验证所有示例的工具返回格式一致性"""

    @classmethod
    def setUpClass(cls):
        cls.mod_pure = _import_example("01_pure_python_agent")
        cls.mod_logging = _import_example("11_logging_tracing")
        cls.mod_retry = _import_example("12_error_retry")

    def _assert_tool_result_structure(self, result, msg=""):
        self.assertIsInstance(result, dict, f"{msg}: 返回值必须是 dict")
        self.assertIn("ok", result, f"{msg}: 必须包含 'ok'")
        self.assertIn("data", result, f"{msg}: 必须包含 'data'")
        self.assertIn("error", result, f"{msg}: 必须包含 'error'")
        self.assertIsInstance(result["ok"], bool, f"{msg}: 'ok' 必须是 bool")

    def test_pure_python_tool_structure(self):
        """01 示例所有工具必须返回统一结构"""
        for name in self.mod_pure.TOOLS:
            result = self.mod_pure.TOOLS[name]("test")
            self._assert_tool_result_structure(result, name)

    def test_logging_tool_structure(self):
        """11 示例 search_knowledge_base 和 calculate_price 返回统一结构"""
        r1 = self.mod_logging.search_knowledge_base("退货")
        self._assert_tool_result_structure(r1, "search_knowledge_base")

        r2 = self.mod_logging.calculate_price("widget", 1)
        self._assert_tool_result_structure(r2, "calculate_price")

    def test_retry_tool_structure(self):
        """12 示例 _execute_tool 返回统一结构"""
        result = self.mod_retry._execute_tool("get_order_status", {"order_id": "A10086"})
        self._assert_tool_result_structure(result, "_execute_tool")

    def test_retry_fallback_structure(self):
        """12 示例 _get_fallback 返回结构含 data"""
        result = self.mod_retry._get_fallback("search_policy", {"keyword": "退货"})
        self.assertIn("data", result)
        self.assertIn("result", result["data"])


# ══════════════════════════════════════════════════════════════════
# Tests for OpenAI-compatible tool-call message ordering
# ══════════════════════════════════════════════════════════════════
class TestToolCallingMessageOrder(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.module = _import_example("14_customer_service")

    def test_customer_service_appends_assistant_tool_call_before_tool_result(self):
        tool_call = SimpleNamespace(
            id="call_1",
            type="function",
            function=SimpleNamespace(
                name="get_order_status",
                arguments='{"order_id": "A10086"}',
            ),
        )
        first_message = SimpleNamespace(content=None, tool_calls=[tool_call])
        final_message = SimpleNamespace(content="订单已发货", tool_calls=None)
        first_response = SimpleNamespace(choices=[SimpleNamespace(message=first_message)])
        final_response = SimpleNamespace(choices=[SimpleNamespace(message=final_message)])

        fake_client = MagicMock()
        fake_client.chat.completions.create.side_effect = [first_response, final_response]

        with patch.object(self.module, "OpenAI", return_value=fake_client):
            answer = self.module.run_agent("帮我查一下订单 A10086")

        self.assertEqual(answer, "订单已发货")
        second_messages = fake_client.chat.completions.create.call_args_list[1].kwargs["messages"]
        roles = [message["role"] for message in second_messages]
        assistant_index = roles.index("assistant")
        tool_index = roles.index("tool")
        self.assertLess(assistant_index, tool_index)


if __name__ == "__main__":
    unittest.main()
