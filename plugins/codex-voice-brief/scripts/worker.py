from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

from notifier import notify
from runtime import load_config, log_error, plugin_root
from speech_refiner import refine_speech
from tts import speak


def resolve_speech(job: dict, config: dict) -> str:
    fallback = str(job.get("speech_text", ""))
    return refine_speech(job, config) or fallback


def main() -> int:
    if len(sys.argv) != 2:
        return 2
    job_path = Path(sys.argv[1])
    try:
        with job_path.open("r", encoding="utf-8") as fh:
            job = json.load(fh)
        config = load_config()
        if not config.get("enabled", True):
            return 0
        title = str(job.get("title", "Codex Voice Brief"))
        body = str(job.get("notification_body", "任务已结束。"))
        notify_thread = None
        if job.get("notify", True):
            notify_thread = threading.Thread(
                target=notify,
                args=(title, body, config, plugin_root()),
                daemon=False,
            )
            notify_thread.start()
        if job.get("speak", True):
            speech = resolve_speech(job, config)
            speak(speech, config, plugin_root())
        if notify_thread is not None:
            notify_thread.join(timeout=30)
        return 0
    except Exception as exc:
        log_error("worker", exc)
        return 1
    finally:
        try:
            job_path.unlink(missing_ok=True)
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
