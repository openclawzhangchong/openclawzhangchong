"""公共配置、环境探测与进程工具（无第三方依赖）。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / "assets"

DEFAULT_CONFIG = {
    "theme": "auto",  # auto / official / plain
    "ffmpeg": "",
    "font": "",
    "whisper": {"model": "small", "model_path": "", "device": ""},
    "seed_vc": {
        "root": "", "python": "", "inference": "", "checkpoint": "",
        "config": "", "extra_pythonpath": [], "diffusion_steps": 30,
        "cfg_rate": 0.7,
    },
    "style": {
        "width": 1080, "height": 1920, "fps": 30,
        "host_size": 340, "host_x": 660, "host_y": 1464,
        "subtitle_size": 80, "chunk_chars": 12, "subtitle_y": 1180,
        "icon_x": 310, "icon_y": 110,
    },
}


def load_config(path: str | Path | None = None) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    user = Path(path) if path else SKILL_ROOT / "config.json"
    if user.is_file():
        override = json.loads(user.read_text(encoding="utf-8-sig"))

        def merge(a: dict, b: dict) -> None:
            for k, v in b.items():
                if isinstance(v, dict) and isinstance(a.get(k), dict):
                    merge(a[k], v)
                else:
                    a[k] = v

        merge(cfg, override)
    return cfg


def find_ffmpeg(configured: str = "") -> str:
    """优先选带 libx264 的 ffmpeg。"""
    candidates = []
    if configured:
        candidates.append(configured)
    candidates += [shutil.which("ffmpeg") or ""]
    home = Path.home()
    candidates += [
        str(home / "scoop" / "apps" / "ffmpeg" / "current" / "bin" / "ffmpeg.exe"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg",
    ]
    seen = set()
    for c in candidates:
        if not c or c in seen:
            continue
        seen.add(c)
        if not Path(c).exists() and shutil.which(c) is None:
            continue
        try:
            r = subprocess.run([c, "-hide_banner", "-encoders"],
                               capture_output=True, text=True, timeout=15)
            if "libx264" in r.stdout:
                return c
        except Exception:
            pass
    raise RuntimeError("未找到带 libx264 的 ffmpeg；请安装完整版 ffmpeg 并在 config.json 中指定 ffmpeg 路径")


def find_font(configured: str = "") -> str:
    if configured and Path(configured).is_file():
        return configured
    for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
              "/System/Library/Fonts/PingFang.ttc",
              "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"):
        if Path(p).is_file():
            return p
    return "Microsoft YaHei"


def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> None:
    print("[RUN] " + " ".join(str(x) for x in cmd), flush=True)
    subprocess.run([str(x) for x in cmd], check=True,
                   cwd=str(cwd) if cwd else None, env=env)


def find_ffprobe(ffmpeg: str = "") -> str:
    """优先使用与 ffmpeg 同目录的 ffprobe。"""
    if ffmpeg:
        p = Path(ffmpeg)
        for name in ("ffprobe", "ffprobe.exe"):
            cand = p.parent / name
            if cand.is_file():
                return str(cand)
    return shutil.which("ffprobe") or "ffprobe"


def duration(path: str | Path, fp: str) -> float:
    r = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def extract_audio(video: str | Path, out_wav: str | Path, ff: str,
                  sr: int = 16000) -> Path:
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
         "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out_wav)])
    return out_wav


def srt_time(x: float) -> str:
    h, m = int(x // 3600), int(x % 3600 // 60)
    s, ms = int(x % 60), int((x % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(cues: list[tuple[float, float, str]], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, (a, b, text) in enumerate(cues, 1):
        lines += [str(i), f"{srt_time(a)} --> {srt_time(b)}", text, ""]
    path.write_text("\n".join(lines), encoding="utf-8-sig")
    return path


def read_srt(path: str | Path) -> list[tuple[float, float, str]]:
    import re

    cues = []
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").strip()):
        lines = [x for x in block.splitlines() if x.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r"(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)", lines[1])
        if not m:
            continue
        a = srt_parse(m.group(1)); b = srt_parse(m.group(2))
        cues.append((a, b, "".join(lines[2:]).strip()))
    return cues


def srt_parse(t: str) -> float:
    h, m, rest = t.split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
