"""红底包装视频 + 3 张大字封面：素材生成、渲染一体化。

输入：音频 mp3/wav + 可编辑 SRT + 图标/主播底图
输出：视频1（红底字幕）、视频2（红底字幕+圆形主播）、3 张封面
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from common import ASSETS, run

GOLD = (212, 175, 55)
GOLD_BRIGHT = (255, 212, 82)
WHITE = (255, 255, 255)


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def _fit_font(path: str, text: str, size: int, max_w: int) -> ImageFont.FreeTypeFont:
    f = _font(path, size)
    while f.getlength(text) > max_w and size > 18:
        size -= 4
        f = _font(path, size)
    return f


def _big_text(img: Image.Image, text: str, cx: int, cy: int, size: int,
              font_path: str, fill=WHITE, max_w: int = 960, stroke: int = 10) -> None:
    f = _fit_font(font_path, text, size, max_w)
    sw = max(3, int(stroke * f.size / 120))
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), text, font=f, stroke_width=sw)
    x = cx - (bb[2] + bb[0]) / 2
    y = cy - (bb[3] + bb[1]) / 2
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((x, y + int(f.size * 0.08)), text, font=f,
                            fill=(60, 0, 0, 190), stroke_width=sw,
                            stroke_fill=(60, 0, 0, 190))
    img.paste(sh.filter(ImageFilter.GaussianBlur(10)), (0, 0), sh)
    ImageDraw.Draw(img).text((x, y), text, font=f, fill=fill,
                             stroke_width=sw, stroke_fill=(40, 0, 6))


# ------------------------------------------------------------------ 底图
def make_bg(out: Path, w: int, h: int, theme: str = "official") -> None:
    if theme == "plain":
        # 普通主题：近黑渐变 + 极淡冷光，无徽章/角标
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = (yy / (h - 1))[..., None]
        img = np.array([26, 28, 36], dtype=np.float32) * (1 - t) + \
              np.array([6, 7, 11], dtype=np.float32) * t
        glow = np.exp(-(((xx - w / 2) ** 2) / (2 * (w * 0.55) ** 2) +
                        ((yy - h * 0.28) ** 2) / (2 * (h * 0.30) ** 2)))
        img += glow[..., None] * np.array([18, 20, 28], dtype=np.float32)
        vign = ((xx - w / 2) ** 2 + (yy - h / 2) ** 2) / (w ** 2 + h ** 2) * 4
        img *= (1 - 0.25 * np.clip(vign, 0, 1))[..., None]
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").save(out)
        return
    template = ASSETS / "bg_template.png"
    if template.is_file():
        im = Image.open(template).convert("RGB")
        if im.size != (w, h):
            im = im.resize((w, h), Image.LANCZOS)
        im.save(out)
        return
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (yy / (h - 1))[..., None]
    img = np.array([198, 22, 36]) * (1 - t) + np.array([104, 8, 20]) * t
    glow = np.exp(-(((xx - w / 2) ** 2) / (2 * (w * 0.4) ** 2) +
                    ((yy - h * 0.17) ** 2) / (2 * (h * 0.2) ** 2)))
    img += glow[..., None] * np.array([34, 16, 14])
    vign = ((xx - w / 2) ** 2 + (yy - h / 2) ** 2) / (w ** 2 + h ** 2) * 4
    img *= (1 - 0.35 * np.clip(vign, 0, 1))[..., None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").save(out)


# ------------------------------------------------------------------ 主播
def make_hosts(out_dir: Path, size: int, host_src: Path,
               mouth_xy: tuple[int, int] = (520, 553)) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    base = Image.open(host_src).convert("RGB")
    cx, cy, side = 512, 480, 940
    crop = base.crop((cx - side // 2, cy - side // 2,
                      cx + side // 2, cy + side // 2))
    mask = Image.new("L", (side * 2, side * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, side * 2 - 1, side * 2 - 1], fill=255)
    mask = mask.resize((side, side), Image.LANCZOS)
    ring = Image.new("L", (side * 2, side * 2), 0)
    rd = ImageDraw.Draw(ring)
    rd.ellipse([0, 0, side * 2 - 1, side * 2 - 1], fill=255)
    rd.ellipse([22, 22, side * 2 - 23, side * 2 - 23], fill=0)
    ring = ring.resize((side, side), Image.LANCZOS)

    levels = [(0, 0, False), (84, 8, False), (90, 16, False),
              (94, 24, True), (98, 32, True)]
    paths = []
    for lv, (mw, mh, teeth) in enumerate(levels):
        img = crop.copy()
        if mh:
            scale, pad = 4, 20
            layer = Image.new("RGBA", ((mw + pad * 2) * scale,
                                       (mh + pad * 2) * scale), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            x0, y0 = pad * scale, pad * scale
            x1, y1 = x0 + mw * scale, y0 + mh * scale
            d.ellipse([x0, y0, x1, y1], fill=(58, 16, 20, 255),
                      outline=(142, 62, 66, 255), width=3 * scale)
            if teeth:
                th = max(2, int(mh * 0.20)) * scale
                inset = int(mw * 0.16) * scale
                d.pieslice([x0 + inset, y0 + 2 * scale, x1 - inset,
                            y0 + 2 * scale + th * 2], 180, 360,
                           fill=(226, 218, 210, 255))
            layer = layer.resize((layer.width // scale, layer.height // scale),
                                 Image.LANCZOS)
            px = mouth_xy[0] - (cx - side // 2)
            py = mouth_xy[1] - (cy - side // 2)
            img.paste(layer, (int(px - layer.width / 2),
                              int(py - layer.height / 2)), layer)
        img = img.resize((size, size), Image.LANCZOS).convert("RGBA")
        small_mask = mask.resize((size, size), Image.LANCZOS)
        img.putalpha(small_mask)
        canvas = Image.new("RGBA", (size + 60, size + 60), (0, 0, 0, 0))
        shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        shadow.paste(Image.new("RGBA", (size, size), (40, 0, 0, 255)),
                     (30, 38), img.getchannel("A"))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(12)))
        canvas.alpha_composite(img, (30, 26))
        gold = Image.new("RGBA", (size, size), GOLD + (255,))
        gold.putalpha(ring.resize((size, size), Image.LANCZOS))
        canvas.alpha_composite(gold, (30, 26))
        p = out_dir / f"host_{lv}.png"
        canvas.save(p)
        paths.append(p)
    return paths


# ------------------------------------------------------------------ 字幕
def _ass_time(x: float) -> str:
    h, m = int(x // 3600), int(x % 3600 // 60)
    return f"{h}:{m:02d}:{x % 60:05.2f}"


def _chunks(text: str, limit: int) -> list[str]:
    # 英文按空格断词，避免把单词切断
    if text and sum(1 for c in text if ord(c) > 127) < len(text) * 0.2:
        limit = max(limit, 24)  # 英文按词断，12 字符太碎
        out: list[str] = []
        cur = ""
        for w in text.split():
            if not cur:
                cur = w
            elif len(cur) + 1 + len(w) <= limit:
                cur += " " + w
            else:
                out.append(cur)
                cur = w
        if cur:
            out.append(cur)
        return out
    parts = [p for p in re.split(r"(?<=[，。？！；：、,?!;:])", text) if p]
    out: list[str] = []
    cur = ""
    for p in parts:
        if len(cur) + len(p) <= limit:
            cur += p
        else:
            if cur:
                out.append(cur)
            while len(p) > limit:
                out.append(p[:limit])
                p = p[limit:]
            cur = p
    if cur:
        out.append(cur)
    return [c.strip() for c in out if c.strip()]


def make_ass(srt: Path, out: Path, font_path: str, style: dict,
             theme: str = "official") -> int:
    from common import read_srt
    cues = read_srt(srt)
    w, h = style["width"], style["height"]
    if theme == "plain":
        size = style.get("plain_subtitle_size", 104)
        cy = style.get("plain_subtitle_y", h // 2)
        limit = style.get("plain_chunk_chars", style["chunk_chars"])
    else:
        size, cy = style["subtitle_size"], style["subtitle_y"]
        limit = style["chunk_chars"]
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Big,Microsoft YaHei,{size},&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,2,0,1,6,3,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for a, b, text in cues:
        chunks = _chunks(text, limit)
        if not chunks:
            continue
        total = sum(len(c) for c in chunks)
        t = a
        for i, c in enumerate(chunks):
            end = b if i == len(chunks) - 1 else t + (b - a) * len(c) / total
            shown = c.rstrip("，。、；：,;:")
            events.append(f"Dialogue: 0,{_ass_time(t)},{_ass_time(end)},Big,,0,0,0,,"
                          f"{{\\an5\\pos({w // 2},{cy})\\fad(70,70)}}{shown}")
            t = end
    out.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return len(events)


def make_host_list(audio: Path, host_dir: Path, out: Path, ff: str,
                   fps: int) -> dict:
    import soundfile as sf
    wav16 = out.parent / "analysis_16k.wav"
    run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(audio),
         "-ac", "1", "-ar", "16000", str(wav16)])
    x, sr = sf.read(str(wav16), dtype="float32")
    hop = sr // fps
    n = len(x) // hop
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    ref = np.percentile(rms, 92) or 1.0
    level = np.clip(rms / ref, 0, 1)
    level = np.where(level < 0.10, 0.0, level)
    idx = np.clip(np.round(level * 4), 0, 4).astype(int)
    for i in range(1, n - 1):
        if idx[i] != idx[i - 1] and idx[i] != idx[i + 1]:
            idx[i] = idx[i - 1]
    lines = []
    for i in range(n):
        lines += [f"file '{(host_dir / f'host_{idx[i]}.png').as_posix()}'",
                  f"duration {1 / fps:.6f}"]
    lines.append(f"file '{(host_dir / f'host_{idx[-1]}.png').as_posix()}'")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"frames": n, "levels": {str(k): int((idx == k).sum()) for k in range(5)}}


def _ass_filter(ass: Path, font_path: str) -> str:
    # ffmpeg 的 ass 滤镜会把盘符冒号当作选项分隔符，因此用相对文件名 + cwd
    parent = str(Path(font_path).parent) if Path(font_path).parent != Path(".") else ""
    p = parent.replace("\\", "/").replace(":", "\\:")
    tail = f":fontsdir='{p}'" if p else ""
    return f"ass={ass.name}{tail}"


def render(work: Path, audio: Path, bg: Path, icon: Path, ass: Path,
           host_list: Path | None, ff: str, style: dict, font_path: str,
           theme: str = "official") -> dict:
    af = _ass_filter(ass, font_path)
    common_tail = ["-r", str(style["fps"]), "-c:v", "libx264",
                   "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-shortest"]

    if theme == "plain":
        # 普通主题：只有深色背景 + 大字字幕，无徽章、无数字人
        v1 = work / "视频1_深色大字字幕.mp4"
        inputs = [ff, "-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
                  "-framerate", str(style["fps"]), "-i", str(bg), "-i", str(audio)]
        chain = f"[0:v]{af}[out]"
        run(inputs + ["-filter_complex", chain, "-map", "[out]", "-map", "1:a"]
            + common_tail + [str(v1)], cwd=ass.parent)
        return {"video1": str(v1), "video2": None}

    v1 = work / "视频1_红底字幕.mp4"
    v2 = work / "视频2_红底字幕_主播.mp4"
    base = ["-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
            "-framerate", str(style["fps"]), "-i", str(bg), "-i", str(icon)]
    inputs = [ff] + list(base)
    audio_idx = 3 if host_list else 2
    if host_list:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(host_list)]
    inputs += ["-i", str(audio)]
    base_chain = f"[0:v][1:v]overlay={style['icon_x']}:{style['icon_y']}[base]"
    # 视频1：只有背景 + 徽章 + 字幕
    chain1 = f"{base_chain};[base]{af}[out]"
    # 视频2：额外叠加圆形主播（输入 2）
    chain2 = (f"{base_chain};[base][2:v]overlay={style['host_x']}:{style['host_y']}"
              f":format=auto[withhost];[withhost]{af}[out]")
    audio_map = f"{audio_idx}:a"

    def tail() -> list[str]:
        return ["-map", "[out]", "-map", audio_map, "-r", str(style["fps"]),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-shortest"]

    run(inputs + ["-filter_complex", chain1] + tail() + [str(v1)], cwd=ass.parent)
    if host_list:
        run(inputs + ["-filter_complex", chain2] + tail() + [str(v2)], cwd=ass.parent)
    return {"video1": str(v1), "video2": str(v2) if host_list else None}


# ------------------------------------------------------------------ 封面
COVER_TITLES = [
    ("举报信怎么写", "6个雷区", "一个都别踩",
     ["实名·说清楚·有证据", "找准范围·态度端正·安全递交"]),
    ("举报信写了", "没回音？", "问题可能出在这 6 点",
     ["别让证据白费"]),
    ("一封有效的", "举报信", "就这 6 点",
     ["01 实名更靠谱  02 事实讲清楚", "03 证据尽量有  04 范围别搞错",
      "05 态度要端正  06 传递要安全"]),
]


def make_covers(work: Path, bg: Path, icon: Path, host_dir: Path,
                font_path: str, style: dict, titles: list | None = None,
                theme: str = "official") -> list[Path]:
    out_dir = work / "covers"
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = style["width"], style["height"]
    paths = []
    for i, (l1, l2, l3, lines) in enumerate(titles or COVER_TITLES, 1):
        img = Image.open(bg).convert("RGB")
        if theme != "plain":
            ic = Image.open(icon).convert("RGBA").resize((280, 280), Image.LANCZOS)
            img.paste(ic, ((w - 280) // 2, 100), ic)
        _big_text(img, l1, w // 2, int(h * 0.30), 132, font_path, WHITE, w - 140)
        _big_text(img, l2, w // 2, int(h * 0.43), 270, font_path, GOLD_BRIGHT, w - 140, 16)
        _big_text(img, l3, w // 2, int(h * 0.57), 100, font_path, WHITE, w - 140, 10)
        y = int(h * 0.66)
        for line in lines:
            _big_text(img, line, w // 2, y, 62, font_path, GOLD_BRIGHT, w - 120, 7)
            y += 110
        if theme != "plain":
            host = Image.open(host_dir / "host_0.png").convert("RGBA")
            hs = 280
            host = host.resize((int(host.width * hs / 340), int(host.height * hs / 340)),
                               Image.LANCZOS)
            img.paste(host, (w - host.width - 50, h - host.height - 80), host)
        p = out_dir / f"cover_{i}.png"
        img.save(p)
        paths.append(p)
    return paths
