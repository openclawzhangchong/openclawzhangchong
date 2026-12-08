"""一键流水线：扔进一个视频 → 红底大字包装视频 + 数字人小框 + 3 张封面。

用法：
  python scripts/pipeline.py --video INPUT.mp4 --reference REF.wav
  python scripts/pipeline.py --video INPUT.mp4 --reference REF.wav \
      --accurate-text transcript.txt --trim-start 9 --outdir OUT

可选跳过：--skip-vc（保留原声）/ --skip-asr（已有字幕）/ --no-host（不要主播框）
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import ASSETS, extract_audio, find_ffmpeg, find_ffprobe, find_font, load_config, run, duration  # noqa: E402

OFFICIAL_WORDS = ["纪委", "监委", "举报", "信访", "违纪", "违法", "党员干部",
                  "公职人员", "实名举报", "被举报人", "纪律", "监察", "党委", "政府"]


def detect_theme(srt: Path, cfg: dict) -> str:
    """政务/纪检类走庄重红底版，其余走深色简约大字版。"""
    chosen = cfg.get("theme", "auto")
    if chosen in ("official", "plain"):
        return chosen
    text = srt.read_text(encoding="utf-8-sig") if srt.is_file() else ""
    hits = sum(1 for k in OFFICIAL_WORDS if k in text)
    return "official" if hits >= 3 else "plain"


def main() -> None:
    p = argparse.ArgumentParser(description="抖音红底大字包装视频一键生成")
    p.add_argument("--video", required=True, help="输入视频（mp4/mov…）")
    p.add_argument("--reference", help="目标音色参考音频（wav/mp3，10~30 秒干净人声）")
    p.add_argument("--accurate-text", help="高精度转写纯文本（用于修正 Whisper 错字）")
    p.add_argument("--srt", help="已有 SRT，跳过 ASR")
    p.add_argument("--outdir", help="输出目录，默认 <video父目录>/包装成品/<视频名>")
    p.add_argument("--config", help="自定义 config.json")
    p.add_argument("--font", help="中文字体文件（粗体优先）")
    p.add_argument("--trim-start", type=float, default=0.0, help="从音频/字幕开头裁掉 N 秒")
    p.add_argument("--skip-vc", action="store_true", help="保留原声，不做声音转换")
    p.add_argument("--skip-asr", action="store_true", help="不跑 Whisper（需 --srt）")
    p.add_argument("--no-host", action="store_true", help="不生成圆形主播小框")
    p.add_argument("--mouth-x", type=int, default=520, help="底图嘴部中心 X（1024 坐标系）")
    p.add_argument("--mouth-y", type=int, default=553, help="底图嘴部中心 Y（1024 坐标系）")
    args = p.parse_args()

    # 延迟导入：让 --help 在依赖未安装时也能正常显示
    import asr  # noqa: F401
    import make_media  # noqa: F401
    import vc  # noqa: F401

    video = Path(args.video).resolve()
    if not video.is_file():
        raise FileNotFoundError(video)
    cfg = load_config(args.config)
    style = cfg["style"]
    ff = find_ffmpeg(cfg.get("ffmpeg", ""))
    fp = find_ffprobe(ff)
    font = find_font(args.font or cfg.get("font", ""))
    out = Path(args.outdir).resolve() if args.outdir else (
        video.parent / "包装成品" / video.stem)
    out.mkdir(parents=True, exist_ok=True)
    work = out / "_work"
    work.mkdir(exist_ok=True)

    report: dict = {"input_video": str(video), "ffmpeg": ff, "font": font}

    # 1) 音频
    source_wav = extract_audio(video, work / "source_22k.wav", ff, sr=22050)
    if args.trim_start > 0:
        trimmed = work / "source_trim.wav"
        run([ff, "-y", "-hide_banner", "-loglevel", "error", "-ss",
             str(args.trim_start), "-i", str(source_wav), str(trimmed)])
        source_wav = trimmed
        report["trim_start"] = args.trim_start
    report["source_duration"] = duration(source_wav, fp)

    # 2) 字幕
    srt = Path(args.srt).resolve() if args.srt else out / "字幕_可编辑.srt"
    if args.skip_asr or (args.srt and Path(args.srt).is_file()):
        if not srt.is_file():
            raise FileNotFoundError(f"跳过了 ASR 但字幕不存在: {srt}")
        asr_info = {"skipped": True}
    else:
        accurate = Path(args.accurate_text).resolve() if args.accurate_text else None
        asr_info = asr.build(source_wav, work / "words.json", accurate,
                             srt, cfg)
    report["asr"] = asr_info

    theme = detect_theme(srt, cfg)
    report["theme"] = theme
    print(f"[T] 视觉风格: {theme}", flush=True)

    # 3) 声音转换
    if args.skip_vc:
        audio = source_wav
        voice_mp3 = out / "配音_原声.mp3"
        run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(audio),
             "-codec:a", "libmp3lame", "-b:a", "192k", str(voice_mp3)])
    else:
        if not args.reference:
            raise SystemExit("需要 --reference 指定你的音色参考音频；或用 --skip-vc 保留原声")
        ref = Path(args.reference).resolve()
        if not ref.is_file():
            raise FileNotFoundError(ref)
        # Seed-VC 参考音统一 22.05k 单声道
        ref22 = work / "reference_22k.wav"
        run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(ref),
             "-ac", "1", "-ar", "22050", "-c:a", "pcm_s16le", str(ref22)])
        voice_wav = out / "配音_对齐.wav"
        voice_mp3 = out / "配音_对齐.mp3"
        report["vc"] = vc.convert(cfg, source_wav, ref22, voice_wav, ff, voice_mp3)
        audio = voice_mp3
        report["voice_duration"] = duration(voice_wav, fp)

    # 4) 素材
    bg = work / "bg.png"
    icon = work / "icon.png"
    host_dir = work / "hosts"
    make_media.make_bg(bg, style["width"], style["height"], theme)
    shutil.copy2(ASSETS / "emblem.png", icon)
    host_list = None
    if not args.no_host and theme != "plain":
        make_media.make_hosts(host_dir, style["host_size"],
                              ASSETS / "host_source.png",
                              (args.mouth_x, args.mouth_y))
        host_list = work / "host_list.txt"
        report["host"] = make_media.make_host_list(audio, host_dir, host_list,
                                                   ff, style["fps"])
    ass = work / "subs.ass"
    report["subtitle_events"] = make_media.make_ass(srt, ass, font, style, theme)

    # 5) 渲染 + 封面
    report.update(make_media.render(out, audio, bg, icon, ass, host_list,
                                    ff, style, font, theme))
    report["covers"] = [str(x) for x in make_media.make_covers(
        out, bg, icon, host_dir if not args.no_host else ASSETS, font, style,
        cfg.get("cover_titles"), theme)]

    (out / "制作报告.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[OK] 全部完成 -> " + str(out), flush=True)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
