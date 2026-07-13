import json
import sys
import unittest
from pathlib import Path
from unittest import mock


PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

from brief import build_brief
import hook
import worker


class RefinementIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
        self.config["speech_refinement"] = {
            "enabled": True,
            "base_url": "https://api.example.test/v1",
            "model": "small-model",
            "api_key_env": "TEST_KEY",
            "timeout_seconds": 5,
            "candidate_max_chars": 2000,
            "speech_min_chars": 60,
            "speech_max_chars": 120,
            "cache_enabled": True,
        }

    def test_hook_builds_grounded_job_without_network(self):
        message = "已完成播报优化。47 项测试全部通过。下一步：安装验证。"
        brief = build_brief(message, duration_seconds=20, cwd="", session_id="s", turn_id="t")
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("Hook must not call network")):
            job = hook.build_delivery_job(
                brief,
                message,
                self.config,
                should_speak=True,
                should_notify=False,
            )
        self.assertEqual(job["brief_status"], "success")
        self.assertEqual(job["source_hash"], brief.source_hash)
        self.assertTrue(job["candidate_facts"]["facts"])
        encoded = json.dumps(job["candidate_facts"], ensure_ascii=False, separators=(",", ":"))
        self.assertLessEqual(len(encoded), 2000)
        self.assertTrue(job["speech_text"])

    def test_worker_prefers_valid_refinement_and_falls_back(self):
        job = {"speech_text": "本地规则播报。", "candidate_facts": {"status": "success", "facts": []}}
        with mock.patch.object(worker, "refine_speech", return_value="云端精简播报。") as called:
            self.assertEqual(worker.resolve_speech(job, self.config), "云端精简播报。")
            called.assert_called_once_with(job, self.config)
        with mock.patch.object(worker, "refine_speech", return_value=None):
            self.assertEqual(worker.resolve_speech(job, self.config), "本地规则播报。")


if __name__ == "__main__":
    unittest.main()
