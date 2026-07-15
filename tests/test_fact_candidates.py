import json
import sys
import unittest
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1]
SCRIPTS = PACKAGE / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from brief import build_brief
from fact_candidates import build_candidate_package


class FactCandidateTests(unittest.TestCase):
    def build(self, message: str, max_chars: int = 2000):
        brief = build_brief(
            message,
            duration_seconds=12,
            cwd="C:/private/project",
            session_id="s",
            turn_id="t",
        )
        return build_candidate_package(message, brief, max_chars=max_chars)

    def test_priority_budget_and_stable_ids(self):
        filler = "\n".join(f"补充背景说明 {index}：这是一段普通描述。" for index in range(100))
        package = self.build(
            "已完成主要功能。\n"
            "47 项测试中有 1 项未通过。\n"
            "构建失败，当前版本无法发布。\n"
            "下一步：先修复失败测试。\n" + filler,
            max_chars=800,
        )
        encoded = json.dumps(package, ensure_ascii=False, separators=(",", ":"))
        self.assertLessEqual(len(encoded), 800)
        self.assertEqual(
            [fact["id"] for fact in package["facts"]],
            [f"F{index}" for index in range(1, len(package["facts"]) + 1)],
        )
        joined = " ".join(fact["text"] for fact in package["facts"])
        self.assertIn("47 项测试中有 1 项未通过", joined)
        self.assertIn("构建失败", joined)
        priorities = {fact["type"] for fact in package["facts"][:4]}
        self.assertTrue(priorities & {"status", "failure", "test", "metric"})

    def test_deduplicates_and_removes_sensitive_or_noisy_content(self):
        package = self.build(
            """
            已完成登录模块修复。
            已完成登录模块修复。
            8 项测试全部通过。
            文件位于 C:\\Users\\PS\\secret\\config.json。
            详情见 https://example.com/private。
            API_KEY=sk-this-is-a-secret-value-1234567890
            ```python
            print('do not send this code')
            ```
            """
        )
        encoded = json.dumps(package, ensure_ascii=False)
        self.assertEqual(encoded.count("已完成登录模块修复"), 1)
        self.assertNotIn("C:\\Users", encoded)
        self.assertNotIn("https://", encoded)
        self.assertNotIn("sk-this", encoded)
        self.assertNotIn("print", encoded)
        self.assertIn("8 项测试全部通过", encoded)

    def test_package_contains_only_expected_fact_fields(self):
        package = self.build("任务已经完成。测试全部通过。")
        self.assertEqual(set(package), {"status", "facts"})
        self.assertTrue(package["facts"])
        for fact in package["facts"]:
            self.assertEqual(set(fact), {"id", "type", "text"})

    def test_hard_limit_cannot_exceed_two_thousand_characters(self):
        message = "\n".join(f"第 {index} 项详细事实：包含需要保留的测量结果 {index}。" for index in range(300))
        package = self.build(message, max_chars=4000)
        encoded = json.dumps(package, ensure_ascii=False, separators=(",", ":"))
        self.assertLessEqual(len(encoded), 2000)


if __name__ == "__main__":
    unittest.main()
