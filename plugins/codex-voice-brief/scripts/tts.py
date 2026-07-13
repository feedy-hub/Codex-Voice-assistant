from __future__ import annotations

import asyncio
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict


def _windows_process_options() -> Dict[str, Any]:
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": subprocess.CREATE_NO_WINDOW,
        "startupinfo": startup,
    }


def _run(args, *, text: str | None = None, timeout: int = 180, hidden: bool = False) -> bool:
    try:
        process_options = _windows_process_options() if hidden and os.name == "nt" else {}
        completed = subprocess.run(
            args,
            input=text,
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            **process_options,
        )
        return completed.returncode == 0
    except Exception:
        return False


def _system_speak(text: str, speech: Dict[str, Any], plugin_root: Path) -> bool:
    rate = int(speech.get("rate", 1))
    volume = int(speech.get("volume", 100))
    voice = str(speech.get("voice_contains", ""))
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return False
    script = plugin_root / "scripts" / "windows_speech.ps1"
    fd, text_file = tempfile.mkstemp(prefix="codex-voice-brief-", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return _run(
            [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
             "-Rate", str(max(-10, min(10, rate))),
             "-Volume", str(max(0, min(100, volume))),
             "-VoiceContains", voice,
             "-TextFile", text_file],
            hidden=True,
        )
    finally:
        try:
            os.unlink(text_file)
        except OSError:
            pass


async def _save_edge_audio(text: str, speech: Dict[str, Any], output: Path) -> None:
    import edge_tts

    rate_value = max(-10, min(10, int(speech.get("rate", 1)))) * 5
    volume_value = max(0, min(100, int(speech.get("volume", 100)))) - 100
    pitch_value = max(-50, min(50, int(speech.get("edge_pitch_hz", 2))))
    voice = str(speech.get("edge_voice") or "zh-CN-XiaoxiaoNeural")
    communicate = edge_tts.Communicate(
        text,
        voice,
        rate=f"{rate_value:+d}%",
        volume=f"{volume_value:+d}%",
        pitch=f"{pitch_value:+d}Hz",
    )
    await communicate.save(str(output))


def _edge_speak(text: str, speech: Dict[str, Any], plugin_root: Path) -> bool:
    if platform.system().lower() != "windows":
        return False
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return False
    fd, media_name = tempfile.mkstemp(prefix="codex-voice-brief-", suffix=".mp3")
    os.close(fd)
    media_path = Path(media_name)
    try:
        asyncio.run(_save_edge_audio(text, speech, media_path))
        if not media_path.is_file() or media_path.stat().st_size <= 0:
            return False
        player = plugin_root / "scripts" / "windows_play_audio.ps1"
        return _run(
            [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(player),
             "-MediaFile", str(media_path),
             "-Volume", str(max(0, min(100, int(speech.get("volume", 100)))))],
            timeout=240,
            hidden=True,
        )
    except Exception:
        return False
    finally:
        try:
            media_path.unlink(missing_ok=True)
        except OSError:
            pass


def speak(text: str, config: Dict[str, Any], plugin_root: Path) -> bool:
    speech = config.get("speech", {})
    if not speech.get("enabled", True):
        return True
    if not text.strip():
        return True

    engine = str(speech.get("engine", "system")).lower()
    if engine == "disabled":
        return True
    system = platform.system().lower()
    if system == "windows":
        if engine == "edge" and _edge_speak(text, speech, plugin_root):
            return True
        return _system_speak(text, speech, plugin_root)

    rate = int(speech.get("rate", 1))
    voice = str(speech.get("voice_contains", ""))
    if system == "darwin" and shutil.which("say"):
        words_per_minute = max(90, min(360, 190 + rate * 15))
        args = ["say", "-r", str(words_per_minute)]
        if voice:
            args.extend(["-v", voice])
        args.append(text)
        try:
            return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180).returncode == 0
        except Exception:
            return False

    for command in ("spd-say", "espeak-ng", "espeak"):
        executable = shutil.which(command)
        if not executable:
            continue
        args = [executable]
        if command == "spd-say":
            args.extend(["-r", str(max(-100, min(100, rate * 10))), text])
        else:
            args.extend(["-s", str(max(80, min(400, 180 + rate * 15))), text])
        try:
            return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180).returncode == 0
        except Exception:
            continue
    return False
