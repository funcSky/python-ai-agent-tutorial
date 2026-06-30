from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class DeepSeekMigrationTest(unittest.TestCase):
    def test_docs_use_deepseek_environment_names(self) -> None:
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
        )

        self.assertIn("DEEPSEEK_API_KEY", combined)
        self.assertIn("DEEPSEEK_MODEL", combined)
        self.assertNotIn("OPENAI_API_KEY", combined)
        self.assertNotIn("OPENAI_MODEL", combined)
        self.assertNotIn("Responses API", combined)

    def test_deepseek_sdk_example_uses_chat_completions(self) -> None:
        source = read("examples/02_deepseek_sdk_agent/main.py")

        self.assertIn("DEEPSEEK_BASE_URL", source)
        self.assertIn("DEEPSEEK_API_KEY", source)
        self.assertIn("client.chat.completions.create", source)
        self.assertNotIn("client.responses.create", source)

    def test_langchain_example_uses_deepseek_config(self) -> None:
        source = read("examples/03_langchain_agent/main.py")

        self.assertIn("DEEPSEEK_BASE_URL", source)
        self.assertIn("DEEPSEEK_API_KEY", source)
        self.assertIn("DEEPSEEK_MODEL", source)


if __name__ == "__main__":
    unittest.main()
