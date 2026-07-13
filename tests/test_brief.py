import importlib.util
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief"
sys.path.insert(0, str(PLUGIN / "scripts"))

from brief import build_brief, speech_text


class BriefTests(unittest.TestCase):
    def test_extracts_success_and_tests(self):
        message = """
        已完成登录模块重构。
        - 新增 JWT 校验
        - 修改登录表单
        - 8 项测试全部通过
        注意：生产环境密钥尚未配置。
        下一步：接入密码找回。
        """
        brief = build_brief(message, duration_seconds=42, cwd="C:/repo", session_id="s", turn_id="t")
        self.assertEqual(brief.status, "success")
        self.assertIn("测试", brief.test_status)
        self.assertTrue(brief.risks)
        self.assertTrue(brief.next_action)
        spoken = speech_text(brief, 260)
        self.assertLessEqual(len(spoken), 260)
        self.assertTrue(spoken.startswith("已经处理好了"), spoken)
        self.assertNotIn("Codex任务完成", spoken)
        self.assertNotIn("测试情况：", spoken)
        self.assertNotIn("下一步：", spoken)
        self.assertIn("8 项测试全部通过", spoken)
        self.assertIn("生产环境密钥尚未配置", spoken)
        self.assertLessEqual(spoken.count("。"), 3)
        self.assertTrue(spoken.endswith("。"), spoken)

    def test_code_blocks_are_removed(self):
        message = "已完成配置。\n```python\nprint('do not speak')\n```\n测试通过。"
        brief = build_brief(message, duration_seconds=None, cwd="", session_id="", turn_id="")
        self.assertNotIn("print", brief.summary)

    def test_failed_test_is_not_marked_success(self):
        brief = build_brief(
            "测试未通过，构建失败。",
            duration_seconds=5,
            cwd="",
            session_id="",
            turn_id="",
        )
        self.assertEqual(brief.status, "failure")

    def test_completed_work_with_failed_tests_is_partial(self):
        brief = build_brief(
            "已完成接口开发，但测试未通过。",
            duration_seconds=5,
            cwd="",
            session_id="",
            turn_id="",
        )
        self.assertEqual(brief.status, "partial")
        spoken = speech_text(brief, 120)
        self.assertTrue(spoken.startswith("主要工作已经完成，不过还有问题"), spoken)
        self.assertIn("测试未通过", spoken)

    def test_failure_speech_keeps_the_problem_explicit(self):
        brief = build_brief(
            "构建失败，当前版本无法启动。建议先检查依赖。",
            duration_seconds=5,
            cwd="",
            session_id="",
            turn_id="",
        )
        spoken = speech_text(brief, 120)
        self.assertTrue(spoken.startswith("这次还没有处理成功"), spoken)
        self.assertIn("构建失败", spoken)
        self.assertIn("建议先检查依赖", spoken)
        self.assertNotIn("下一步：", spoken)

    def test_unknown_speech_has_a_safe_natural_fallback(self):
        brief = build_brief(
            "这是本次处理结果。",
            duration_seconds=None,
            cwd="",
            session_id="",
            turn_id="",
        )
        spoken = speech_text(brief, 80)
        self.assertTrue(spoken.startswith("这次处理已经结束"), spoken)
        self.assertLessEqual(spoken.count("。"), 3)


if __name__ == "__main__":
    unittest.main()
