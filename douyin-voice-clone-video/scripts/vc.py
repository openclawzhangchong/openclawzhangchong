"""Seed-VC 零样本声音转换封装：保留源音频语速/停顿/语调，只换声纹。"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from common import run


def detect(cfg: dict) -> dict:
    sv = cfg["seed_vc"]
    root = Path(sv["root"]) if sv.get("root") else None
    if root is None:
        for guess in (Path("D:/seed-vc"), Path.home() / "seed-vc",
                      Path.cwd() / "seed-vc", Path.cwd().parent / "seed-vc"):
            if (guess / "inference.py").is_file():
                root = guess
                break
    if root is None:
        raise RuntimeError("未找到 Seed-VC 目录；设 seed_vc.root 或见 references/setup.md")

    py = Path(sv["python"]) if sv.get("python") else None
    if py is None or not py.is_file():
        for guess in (root / ".venv312" / "Scripts" / "python.exe",
                      root / ".venv" / "Scripts" / "python.exe",
                      root / ".venv312" / "bin" / "python"):
            if guess.is_file():
                py = guess
                break
    py = py or Path(shutil.which("python") or "python")

    inference = Path(sv["inference"]) if sv.get("inference") else root / "inference.py"
    ckpt = Path(sv["checkpoint"]) if sv.get("checkpoint") else None
    if ckpt is None or not ckpt.is_file():
        found = list((root / "checkpoints").glob("*.pth")) + list((root / "ckpt").glob("*.pth"))
        if found:
            ckpt = max(found, key=lambda p: p.stat().st_size)
    conf = Path(sv["config"]) if sv.get("config") else None
    if conf is None or not conf.is_file():
        found = list((root / "configs" / "presets").glob("*.yml"))
        conf = found[0] if found else None

    for name, p in (("inference.py", inference), ("checkpoint", ckpt), ("config", conf)):
        if p is None or not Path(p).is_file():
            raise RuntimeError(f"Seed-VC 缺少 {name}：{p}；见 references/setup.md")
    return {"root": root, "python": Path(py), "inference": Path(inference),
            "checkpoint": Path(ckpt), "config": Path(conf)}


def convert(cfg: dict, source: Path, reference: Path, out_wav: Path, ff: str,
            out_mp3: Path | None = None) -> dict:
    d = detect(cfg)
    sv = cfg["seed_vc"]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out_wav.parent / "vc_raw"
    if tmp_out.exists():
        shutil.rmtree(tmp_out)
    tmp_out.mkdir(parents=True)

    env = os.environ.copy()
    env.update({
        "HF_ENDPOINT": "https://hf-mirror.com",
        "HF_HUB_DISABLE_XET": "1",
        "HF_HUB_ENABLE_HF_TRANSFER": "0",
        "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
        "HF_HUB_CACHE": str(d["root"] / "checkpoints" / "hf_cache"),
    })
    extra = list(sv.get("extra_pythonpath") or [])
    if extra:
        env["PYTHONPATH"] = os.pathsep.join(extra + [env.get("PYTHONPATH", "")])

    cmd = [
        str(d["python"]), str(d["inference"]),
        "--source", str(source), "--target", str(reference),
        "--output", str(tmp_out),
        "--diffusion-steps", str(sv.get("diffusion_steps", 30)),
        "--length-adjust", "1.0",
        "--inference-cfg-rate", str(sv.get("cfg_rate", 0.7)),
        "--f0-condition", "False", "--auto-f0-adjust", "False",
        "--semi-tone-shift", "0", "--fp16", "True",
        "--checkpoint", str(d["checkpoint"]), "--config", str(d["config"]),
    ]
    run(cmd, cwd=d["root"], env=env)
    wavs = sorted(tmp_out.glob("*.wav"), key=lambda p: p.stat().st_mtime)
    if not wavs:
        raise RuntimeError("Seed-VC 未产出 wav")
    shutil.copy2(wavs[-1], out_wav)

    if out_mp3:
        run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(out_wav),
             "-codec:a", "libmp3lame", "-b:a", "192k", str(out_mp3)])
    shutil.rmtree(tmp_out, ignore_errors=True)
    return {"seed_vc_root": str(d["root"]), "checkpoint": str(d["checkpoint"]),
            "output": str(out_wav)}
