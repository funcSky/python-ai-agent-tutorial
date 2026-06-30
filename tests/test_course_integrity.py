from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CourseIntegrityTest(unittest.TestCase):
    def test_markdown_local_links_exist(self) -> None:
        docs = [
            ROOT / "README.md",
            *sorted((ROOT / "docs").glob("*.md")),
            *sorted((ROOT / "examples").glob("*/README.md")),
        ]
        broken: list[str] = []
        for path in docs:
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
                target = match.group(1).split("#", 1)[0]
                if (
                    not target
                    or re.match(r"^[a-z]+://", target)
                    or target.startswith(("mailto:", "*"))
                ):
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    broken.append(f"{path.relative_to(ROOT)} -> {target}")

        self.assertEqual(broken, [])

    def test_web_course_example_entrypoints_exist(self) -> None:
        text = (ROOT / "index.html").read_text(encoding="utf-8")
        commands = sorted(set(re.findall(r"python\s+(examples/[^\s<]+\.py)", text)))
        missing = [command for command in commands if not (ROOT / command).exists()]
        self.assertEqual(missing, [])

    def test_learning_path_has_beginner_to_master_structure(self) -> None:
        combined = "\n".join(
            [
                (ROOT / "README.md").read_text(encoding="utf-8"),
                (ROOT / "docs/00-学习路线.md").read_text(encoding="utf-8"),
                (ROOT / "index.html").read_text(encoding="utf-8"),
            ]
        )
        required = [
            "绝对零基础",
            "Python 基础学习者",
            "Agent 初学者",
            "阶段 0：编程预备",
            "阶段 1：Agent 基础",
            "阶段 2：模型与工具调用",
            "阶段 3：知识库与 RAG",
            "阶段 4：生产级 Agent",
            "无 API Key",
            "需要 API Key",
            "可选外部服务",
        ]
        missing = [phrase for phrase in required if phrase not in combined]
        self.assertEqual(missing, [])

    def test_curriculum_assessment_and_capstone_are_documented(self) -> None:
        combined = "\n".join(
            path.read_text(encoding="utf-8")
            for path in [
                ROOT / "docs/00-学习路线.md",
                ROOT / "docs/08-RAG知识库Agent.md",
                ROOT / "docs/22-综合实战：从零构建智能客服Agent.md",
                ROOT / "README.md",
            ]
        )
        required = [
            "课程能力地图",
            "RAG 深度路线",
            "文档摄取",
            "chunk",
            "向量检索",
            "引用",
            "RAG 评估",
            "自测问题",
            "评分 Rubric",
            "Capstone",
            "验收清单",
            "DEEPSEEK_API_KEY",
        ]
        missing = [phrase for phrase in required if phrase not in combined]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
