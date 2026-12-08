"""Whisper 字级时间戳 + 高精度文本对齐 + 语义断句 → 可编辑 SRT。

两种模式：
  A. 有 --accurate-text：用高精度文本替换 Whisper 的错字，保留 Whisper 时间戳（推荐）
  B. 无：直接用 Whisper 识别文本（专名可能出错，建议 agent 用高精度转写工具再跑一次）

依赖：pip install openai-whisper opencc-python-reimplemented
"""
from __future__ import annotations

import difflib
import json
import os
from pathlib import Path

PROMPT = (
    "以下是一段普通话口播，内容涉及纪检、信访、举报、违法违纪、证据、"
    "党员干部、公职人员、实名举报、证据材料、实事求是。"
)

SENT_END = set("。！？!?…")
CLAUSE = set("，,；;：:")


def _is_punct(text: str) -> bool:
    return bool(text) and not any(c.isalnum() or "\u4e00" <= c <= "\u9fff" for c in text)


def transcribe(wav: Path, model_path: str = "", device: str = "",
               language: str = "zh") -> list[dict]:
    import torch
    import whisper
    from opencc import OpenCC

    path = Path(model_path) if model_path else None
    if path and not path.is_file():
        path = None
    dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
    model = whisper.load_model(str(path) if path else "small", device=dev)
    result = model.transcribe(
        str(wav), language=(language or "zh"), word_timestamps=True,
        condition_on_previous_text=False,
        initial_prompt=os.environ.get("TTS_WHISPER_PROMPT", PROMPT),
        verbose=None, fp16=(dev != "cpu"),
    )
    t2s = OpenCC("t2s")
    words: list[dict] = []
    for seg in result.get("segments", []):
        for w in seg.get("words") or []:
            txt = (w.get("word") or "").strip()
            s, e = w.get("start"), w.get("end")
            if not txt or s is None or e is None:
                continue
            if words and _is_punct(txt):
                words[-1]["text"] += txt
                words[-1]["end"] = max(words[-1]["end"], e)
            else:
                # Whisper 的英文 word token 自带前导空格，strip 后需补回
                prefix = " " if language and language != "zh" and words else ""
                words.append({"text": prefix + t2s.convert(txt), "start": s, "end": e})
    return words


def align(words: list[dict], accurate: str) -> list[tuple[str, float, float]]:
    """把高精度文本的每个字对齐到 Whisper 字级时间戳。"""
    accurate = "".join(accurate.split())
    chars: list[tuple[str, float, float]] = []
    whisper_s = ""
    wchars: list[tuple[str, float, float]] = []
    for w in words:
        text, s, e = w["text"], float(w["start"]), float(w["end"])
        n = len(text)
        for j, ch in enumerate(text):
            if ch.isspace():
                continue
            wchars.append((ch, s + (e - s) * j / n, s + (e - s) * (j + 1) / n))
            whisper_s += ch
    times: list[tuple[float, float] | None] = [None] * len(accurate)
    matcher = difflib.SequenceMatcher(None, accurate, whisper_s, autojunk=False)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            times[block.a + k] = wchars[block.b + k][1:3]
    for i in range(len(times)):
        if times[i] is not None:
            continue
        prev = next((times[j] for j in range(i - 1, -1, -1) if times[j]), None)
        nxt = next((times[j] for j in range(i + 1, len(times)) if times[j]), None)
        if prev and nxt:
            mid = (prev[1] + nxt[0]) / 2
            times[i] = (mid, mid)
        elif prev:
            times[i] = (prev[1], prev[1] + 0.06)
        elif nxt:
            times[i] = (max(0.0, nxt[0] - 0.06), nxt[0])
        else:
            times[i] = (0.0, 0.06)
    return [(accurate[i], times[i][0], times[i][1]) for i in range(len(accurate))]


def segment(chars: list[tuple[str, float, float]],
            max_chars: int = 45, max_sec: float = 13.5) -> list[tuple[float, float, str]]:
    cues: list[tuple[float, float, str]] = []
    buf: list[tuple[str, float, float]] = []

    def flush() -> None:
        if not buf:
            return
        text = "".join(c[0] for c in buf).strip()
        if text:
            cues.append((buf[0][1], buf[-1][2], text))
        buf.clear()

    for ch, s, e in chars:
        buf.append((ch, s, e))
        dur = e - buf[0][1]
        last = ch in SENT_END
        mid = ch in CLAUSE and dur >= max_sec * 0.75
        if last or mid or len(buf) >= max_chars or dur >= max_sec:
            flush()
    flush()
    return cues


def build(wav: Path, wav_words_json: Path, accurate_path: Path | None,
          srt_out: Path, cfg: dict) -> dict:
    if wav_words_json.is_file():
        words = json.loads(wav_words_json.read_text(encoding="utf-8"))
    else:
        model = cfg.get("whisper", {})
        words = transcribe(wav, model.get("model_path", ""), model.get("device", ""),
                           model.get("language", "zh"))
        wav_words_json.write_text(json.dumps(words, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
    if accurate_path and accurate_path.is_file():
        text = accurate_path.read_text(encoding="utf-8-sig")
        chars = align(words, text)
    else:
        chars = [(w["text"], float(w["start"]), float(w["end"])) for w in words]
    cues = segment(chars)
    from common import write_srt
    write_srt(cues, srt_out)
    return {"chars": len(chars), "cues": len(cues), "text_source":
            str(accurate_path) if accurate_path else "whisper"}
