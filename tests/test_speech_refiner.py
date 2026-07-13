import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1]
SCRIPTS = PACKAGE / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from speech_refiner import refine_speech, validate_refinement


def candidate_package(status="partial"):
    return {
        "status": status,
        "facts": [
            {"id": "F1", "type": "status", "text": "任务仅部分完成，仍有未解决事项。"},
            {"id": "F2", "type": "test", "text": "47 项测试中有 1 项未通过。"},
            {"id": "F3", "type": "next", "text": "建议先修复失败测试。"},
        ],
    }


def config(cache_enabled=False):
    return {
        "speech_refinement": {
            "enabled": True,
            "base_url": "https://api.example.test/v1",
            "model": "small-model",
            "api_key_env": "CODEX_VOICE_BRIEF_TEST_KEY",
            "timeout_seconds": 5,
            "candidate_max_chars": 2000,
            "speech_min_chars": 20,
            "speech_max_chars": 120,
            "cache_enabled": cache_enabled,
        }
    }


class RefinementValidationTests(unittest.TestCase):
    def test_accepts_exact_grounded_response(self):
        result = validate_refinement(
            {
                "speech": "主要功能已经完成，不过 47 项测试中还有 1 项未通过。建议先修复这项测试。",
                "fact_ids": ["F1", "F2", "F3"],
            },
            candidate_package(),
            config(),
        )
        self.assertIn("47", result)

    def test_rejects_extra_fields_unknown_ids_and_unsupported_numbers(self):
        base = {
            "speech": "主要功能已经完成，不过 47 项测试中还有 1 项未通过。",
            "fact_ids": ["F1", "F2"],
        }
        self.assertIsNone(validate_refinement({**base, "reason": "long explanation"}, candidate_package(), config()))
        self.assertIsNone(validate_refinement({**base, "fact_ids": ["F99"]}, candidate_package(), config()))
        self.assertIsNone(validate_refinement({**base, "speech": "还有 99 项测试未通过。"}, candidate_package(), config()))

    def test_rejects_erased_failure_and_unsafe_markup(self):
        success_only = {"speech": "任务已经全部顺利完成。", "fact_ids": ["F1"]}
        self.assertIsNone(validate_refinement(success_only, candidate_package("failure"), config()))
        negated_failure = {"speech": "任务没有问题，已经全部完成。", "fact_ids": ["F1"]}
        self.assertIsNone(validate_refinement(negated_failure, candidate_package("failure"), config()))
        unsafe = {"speech": "结果见 C:\\private\\result.md。", "fact_ids": ["F1"]}
        self.assertIsNone(validate_refinement(unsafe, candidate_package(), config()))
        markdown = {"speech": "**任务部分完成**。", "fact_ids": ["F1"]}
        self.assertIsNone(validate_refinement(markdown, candidate_package(), config()))


class SpeechRefinerTests(unittest.TestCase):
    def setUp(self):
        self.old_key = os.environ.get("CODEX_VOICE_BRIEF_TEST_KEY")
        os.environ["CODEX_VOICE_BRIEF_TEST_KEY"] = "test-secret-key"

    def tearDown(self):
        if self.old_key is None:
            os.environ.pop("CODEX_VOICE_BRIEF_TEST_KEY", None)
        else:
            os.environ["CODEX_VOICE_BRIEF_TEST_KEY"] = self.old_key

    def job(self):
        return {
            "source_hash": "abc123",
            "brief_status": "partial",
            "candidate_facts": candidate_package(),
            "speech_text": "本地降级播报。",
        }

    def test_calls_compatible_endpoint_and_reuses_cache(self):
        calls = []

        def transport(url, headers, payload, timeout, max_response_bytes):
            calls.append((url, headers, payload, timeout, max_response_bytes))
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "speech": "主要功能已经完成，不过 47 项测试中还有 1 项未通过。建议先修复这项测试。",
                            "fact_ids": ["F1", "F2", "F3"],
                        }, ensure_ascii=False)
                    }
                }]
            }

        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            try:
                cfg = config(cache_enabled=True)
                first = refine_speech(self.job(), cfg, transport=transport)
                second = refine_speech(self.job(), cfg, transport=transport)
                self.assertEqual(first, second)
                self.assertEqual(len(calls), 1)
                url, headers, payload, timeout, max_bytes = calls[0]
                self.assertEqual(url, "https://api.example.test/v1/chat/completions")
                self.assertEqual(headers["Authorization"], "Bearer test-secret-key")
                self.assertNotIn("test-secret-key", json.dumps(payload))
                self.assertEqual(timeout, 5)
                self.assertLessEqual(max_bytes, 65536)
                cache_text = "".join(path.read_text(encoding="utf-8") for path in Path(temp).rglob("*.json"))
                self.assertNotIn("test-secret-key", cache_text)
            finally:
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

    def test_missing_key_and_transport_error_return_none(self):
        os.environ.pop("CODEX_VOICE_BRIEF_TEST_KEY", None)
        called = False

        def transport(*_args):
            nonlocal called
            called = True
            raise TimeoutError("offline")

        self.assertIsNone(refine_speech(self.job(), config(), transport=transport))
        self.assertFalse(called)
        os.environ["CODEX_VOICE_BRIEF_TEST_KEY"] = "test-secret-key"
        self.assertIsNone(refine_speech(self.job(), config(), transport=transport))
        self.assertTrue(called)


if __name__ == "__main__":
    unittest.main()
