"""对已有成品换视觉风格，复用配音音频与字幕，不重跑声音转换。

用法：
  python scripts/restyle.py --work <已有成品目录> --theme plain --config <config.json>
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_media  # noqa: E402
from common import ASSETS, find_ffmpeg, find_font, load_config  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description="已成品换视觉风格（复用配音与字幕）")
    p.add_argument("--work", required=True, help="已有成品目录（含配音 mp3 与字幕 srt）")
    p.add_argument("--theme", choices=["plain", "official"], default="plain")
    p.add_argument("--config", help="config.json（含封面标题等）")
    p.add_argument("--outdir", help="输出目录，默认 <work>/重包装_<theme>")
    p.add_argument("--audio", help="配音文件路径，默认 <work>/配音_对齐.mp3")
    p.add_argument("--srt", help="字幕路径，默认 <work>/字幕_可编辑.srt")
    args = p.parse_args()

    src = Path(args.work).resolve()
    out = Path(args.outdir).resolve() if args.outdir else src / f"重包装_{args.theme}"
    out.mkdir(parents=True, exist_ok=True)
    work = out / "_work"
    work.mkdir(exist_ok=True)

    cfg = load_config(args.config)
    cfg["theme"] = args.theme
    style = cfg["style"]
    ff = find_ffmpeg(cfg.get("ffmpeg", ""))
    font = find_font(cfg.get("font", ""))
    audio = Path(args.audio).resolve() if args.audio else src / "配音_对齐.mp3"
    srt = Path(args.srt).resolve() if args.srt else src / "字幕_可编辑.srt"
    if not audio.is_file() or not srt.is_file():
        raise FileNotFoundError(f"缺少配音或字幕: {audio} / {srt}")

    bg = work / "bg.png"
    icon = work / "icon.png"
    make_media.make_bg(bg, style["width"], style["height"], args.theme)
    shutil.copy2(ASSETS / "emblem.png", icon)
    ass = work / "subs.ass"
    events = make_media.make_ass(srt, ass, font, style, args.theme)
    report = {"theme": args.theme, "source": str(src), "subtitle_events": events}
    report.update(make_media.render(out, audio, bg, icon, ass, None,
                                    ff, style, font, args.theme))
    report["covers"] = [str(x) for x in make_media.make_covers(
        out, bg, icon, ASSETS, font, style, cfg.get("cover_titles"), args.theme)]
    (out / "重包装报告.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
