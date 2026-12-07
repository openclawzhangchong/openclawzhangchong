# 环境安装与配置

## 1. ffmpeg（必须带 libx264）

Windows 推荐 gyan.dev 完整版（`ffmpeg-release-essentials.zip`），解压后把 `bin` 加入 PATH。
验证：

```bash
ffmpeg -hide_banner -encoders | grep libx264
```

若系统已有精简版 ffmpeg（常见于 AI 项目自带的 `runtime/ffmpeg.exe`），在 `config.json` 里显式指向完整版路径。
本技能的 `find_ffmpeg()` 会自动遍历候选并挑出带 libx264 的那个。

## 2. Python 依赖

建议 Python 3.10~3.12。基础依赖：

```bash
pip install numpy soundfile Pillow openai-whisper opencc-python-reimplemented
```

其中 `openai-whisper` 会安装 torch。若已有一个带 torch 的运行时（例如本地 AI 项目的 venv），优先复用它：把其 `Lib/site-packages` 填入 `config.json` 的 `seed_vc.extra_pythonpath`，再用 `pip install --no-deps` 补装缺失的小包，可避免重复下载约 2 GB 的 torch。

## 3. Seed-VC（声音转换）

源码：`https://github.com/Plachtaa/seed-vc`

最小可用目录结构：

```
seed-vc/
├── inference.py
├── checkpoints/
│   ├── DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth   (~440 MB)
│   └── bigvgan/                                                    (~449 MB)
├── configs/presets/config_local.yml
└── local_models/whisper-small/
```

关键经验（来自实战，能省数小时）：

- **不要用官方 requirements 里的 torch 2.4.0**：下载极慢。复用已有 torch 2.7.1+cu118 运行时，把它的 site-packages 放进 `extra_pythonpath`。
- **HF 下载经常超时**：`cas-bridge.xethub.hf.co` 的 Read timed out 即使设 `HF_HUB_DISABLE_XET=1` 也可能发生。改用 curl 直链下载：

  ```bash
  curl -L -o checkpoints/DiT.pth \
    "https://hf-mirror.com/Plachta/seed-vc/checkpoints/DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth?download=1"
  ```

- **Whisper 模型**：把本机已有的 OpenAI 格式 `small.pt` 按 `WHISPER_MAPPING` 转成 HF 格式，保存到 `local_models/whisper-small`，并在 `config_local.yml` 里指向该目录。
- **campplus**：Seed-VC 仓库自带 `campplus_cn_common.bin`，可改 `hf_utils.py` 用本地文件，避免联网。
- **逐包补装缺失模块**：`munch jiwer resemblyzer descript-audio-codec webrtcvad descript-audiotools argbind tqdm flatten-dict julius pyloudnorm ffmpy pystoi torch-stoi markdown2 randomname importlib-resources docstring-parser`，全部 `--no-deps`。
- 验证：`PYTHONPATH=<torch运行时>/site-packages python -c "import inference"` 且 `device=cuda`。

## 4. Whisper 模型

默认用 `small`（速度与专名准确率平衡）。模型路径可通过 `config.json` 的 `whisper.model_path` 指定本地 `.pt` 文件；留空时 openai-whisper 自动下载。

领域提示词会显著提升专名准确率，可在环境变量 `TTS_WHISPER_PROMPT` 中设置，例如：

```
以下是一段普通话口播，内容涉及纪检、信访、举报、违法违纪、证据、党员干部、公职人员。
```

## 5. config.json 示例

放在 skill 根目录（与 SKILL.md 同级）：

```json
{
  "ffmpeg": "C:/ffmpeg/bin/ffmpeg.exe",
  "font": "C:/Windows/Fonts/msyhbd.ttc",
  "whisper": {"model": "small", "model_path": "", "device": "cuda"},
  "seed_vc": {
    "root": "D:/seed-vc",
    "python": "D:/seed-vc/.venv312/Scripts/python.exe",
    "checkpoint": "D:/seed-vc/checkpoints/DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth",
    "config": "D:/seed-vc/configs/presets/config_local.yml",
    "extra_pythonpath": ["D:/project/runtime/Lib/site-packages"],
    "diffusion_steps": 30,
    "cfg_rate": 0.7
  },
  "style": {
    "width": 1080, "height": 1920, "fps": 30,
    "host_size": 340, "host_x": 660, "host_y": 1464,
    "subtitle_size": 80, "subtitle_y": 1180, "chunk_chars": 12,
    "icon_x": 310, "icon_y": 110
  }
}
```

字段留空时脚本会自动探测常见位置。`seed_vc.root` 指向含 `inference.py` 的目录；`checkpoint` 与 `config` 留空时会在 `checkpoints/` 和 `configs/presets/` 内自动挑选。

## 6. 内置资产

`assets/` 已包含：

| 文件 | 用途 |
|---|---|
| `emblem.png` | 金色天平盾牌（透明底，中性图标） |
| `bg_template.png` | 1080×1920 红渐变 + 金色装饰线背景 |
| `host_source.png` | 男性主播底图（1024×1024 正面半身） |
| `host.png` / `host_0.png` | 闭嘴状态主播帧（封面用） |

替换为自己的图片时：徽章用透明 PNG；主播底图用正面免冠半身照，头部居中，并确保嘴部在 1024×1024 坐标系的 `(520, 553)` 附近，否则用 `--mouth-x/--mouth-y` 校准。
