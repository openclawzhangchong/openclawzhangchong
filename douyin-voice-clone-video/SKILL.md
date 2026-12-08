---
name: douyin-voice-clone-video
description: 把任意一个口播视频改造成"自己的音色 + 红底大字字幕 + 圆形数字人主播"的抖音竖屏成品。使用 Seed-VC 零样本声音转换保留原声语速/停顿/语气，Whisper 字级时间戳做逐句字幕，离线渲染两条视频与三张抓眼球封面。当用户给出视频并要求"换成我的声音""做成红底大字字幕视频""加数字人主播""做抖音同款包装"时使用本技能。
agent_created: true
---

# 抖音音色克隆包装视频

## 搭配技能（重要）

当用户只给出抖音链接/分享口令、没有本地视频时，先用 **douyin-nova-suite**（抖音无水印解析与成片工作台；仓库 `https://github.com/openclawzhangchong/douyin-nova-suite`，私有；本机技能 `~/.workbuddy/skills/douyin-nova-suite/`）下载无水印 mp4，再把该 mp4 交给本技能。用户只发一条链接时，应自动串联两个技能，不要让用户手动下载。

```bash
python ~/.workbuddy/skills/douyin-nova-suite/scripts/nova_parse.py "<抖音分享口令>" --out 抖音视频
python ~/.workbuddy/skills/douyin-voice-clone-video/scripts/pipeline.py \
  --video "抖音视频/<作品ID>.mp4" --reference "<用户音色.wav>" --outdir 成品
```

下载口径只说"超清 720p"，不说 1080P/原画/无损；命中平台风控（约 10 分钟冷却）必须停下如实报告，不得换链接硬试。

## 目的

把用户提供的口播视频转换成一条"只有音色变了自己、语气停顿文字完全保留"的竖屏成品：红色渐变背景、顶部中性金色徽章、整句大字字幕按声音时间戳轮播、右下角圆形男性数字人小框（嘴随音量开合），并附带 3 张封面与标题文案。

## 触发场景

- 用户扔进一个视频，要求"用我的声音重新配音""只换音色别改语气"
- 要求"做成红底大字字幕 + 数字人主播"的抖音风格视频
- 要求为已有配音生成封面、标题、发布文案

## 核心事实（不要重新发明）

1. **严格"只换音色"必须用声音转换（VC），不能用 TTS。** TTS 是文本→语音，无法逐帧复刻原声韵律。本技能用 Seed-VC 零样本转换，`--length-adjust 1.0` 保持原时长，音高曲线和停顿天然保留。
2. **字幕走 Whisper 字级时间戳 + 高精度文本对齐。** 若 agent 具备高精度音频转写能力（如 AudioTranscribe），先把音频转成纯文本真值传给 `--accurate-text`，可消除专名错字；时间戳仍取自 Whisper。
3. **主播不是独立生成 5 张图。** 只用 1 张底图，程序派生 5 档张嘴程度，再按音频 RMS 逐帧驱动——避免 5 张图变成 5 个不同的人。用户明确要求"小一点，不容易被看出来"，默认 340px。
4. **不要使用党徽/镰刀锤子。** 红底顶部放党徽有冒充官方机构风险，默认用内置的中性天平盾牌徽章。用户坚持要换时，先提示该风险。
5. **渲染必须用带 libx264 的完整版 ffmpeg。** 很多精简版（包括某些项目自带 runtime/ffmpeg.exe）没有 libx264。
6. **视觉风格按主题自适应，不要一律套红底数字人。** 政务/纪检类（字幕文本命中"纪委、举报、信访、违纪、公职人员"等 ≥3 个词）走庄重版：红底 + 金色徽章 + 圆形数字人；其余普通口播（TED、人物金句、知识分享）走简洁版：近黑渐变底 + 白色粗体大字轮播，**无徽章、无数字人、无角标**。用户明确嫌红底数字人"太死板"，务必按主题区分。可在 config.json 用 `theme: "official"|"plain"|"auto"` 覆盖。

## 输入要求

| 输入 | 必需 | 说明 |
|---|---|---|
| 视频文件 | 是 | mp4/mov 等，含人声 |
| 音色参考音频 | 推荐 | 10~30 秒干净单人人声，无背景音乐；缺失时只能 `--skip-vc` 保留原声 |
| 高精度转写文本 | 否 | 纯文本，无时间戳；用于修正 Whisper 专名错字 |
| 已有 SRT | 否 | 用 `--srt` 直接跳过 ASR |

如用户未提供参考音频，先询问；用户说"用之前的"时，在历史产出目录搜索 `reference_user.wav` 或类似文件。

## 执行流程

### 第 1 步：环境检查

```bash
python <skill>/scripts/pipeline.py --help
```

若依赖缺失，按 `references/setup.md` 安装。重点确认 ffmpeg 带 libx264、Python 有 numpy/soundfile/Pillow/openai-whisper、Seed-VC 的 checkpoint 与 config 就位。

### 第 2 步：一键生成

```bash
python <skill>/scripts/pipeline.py \
  --video "/path/to/input.mp4" \
  --reference "/path/to/my_voice.wav" \
  --accurate-text "/path/to/transcript.txt" \
  --outdir "/path/to/output"
```

常用参数：
- `--trim-start 9`：裁掉开头 9 秒（字幕与音频同步前移）
- `--srt xxx.srt`：使用现有字幕，跳过 Whisper
- `--skip-vc`：保留原声，只做包装
- `--no-host`：不要圆形主播框
- `--mouth-x 520 --mouth-y 553`：换主播底图时校准嘴部位置（1024×1024 坐标系）

### 第 3 步：交付

输出目录包含：

| 文件 | 说明 |
|---|---|
| `视频1_红底字幕.mp4` | 红底 + 徽章 + 大字字幕 |
| `视频2_红底字幕_主播.mp4` | 上面 + 右下角圆形主播框 |
| `配音_对齐.mp3/.wav` | 转换后的音色 |
| `字幕_可编辑.srt` | 用户可直接改文字 |
| `covers/cover_1.png` .. `cover_3.png` | 三张封面 |
| `制作报告.json` | 时长、字幕条数、主播帧档位等 |
| `_work/subs.ass`、`_work/words.json` | 中间产物，便于二次调整 |

用 `present_files` 交付两条视频和三张封面（视频2 排第一）。

### 第 4 步：标题与发布文案

按 `references/workflow.md` 的模板生成 3 组标题 + 文案 + 话题标签。务必包含"本视频为普法科普，不构成正式法律意见"类免责声明，并提醒用户为 AI 生成图像勾选平台声明。

## 调整与迭代

- **字幕大小/位置/断句**：改 `config.json` 的 `style.subtitle_size`、`subtitle_y`、`chunk_chars`，然后只重跑素材与渲染步骤（无需重跑 VC）。
- **主播框大小/位置**：`style.host_size`、`host_x`、`host_y`。
- **换徽章或主播底图**：替换 `assets/emblem.png`（透明 PNG）、`assets/host_source.png`（1024×1024 正面半身照），必要时校准 `--mouth-x/y`。
- **换字体**：`--font` 指向粗体中文字体。
- **改封面文字**：在 config.json 里设 `cover_titles`（三张封面的 `[第一行, 第二行, 第三行, [副标题...]]`），无需改脚本。
- **换视觉风格**：`config.json` 的 `theme` 设 `official`/`plain`；对已有成品只换风格、不重跑声音转换，用 `python scripts/restyle.py --work <成品目录> --theme plain --config <config.json>`。

## 已知限制

- Seed-VC 需要约 1~2 GB 本地模型；首次安装较慢，详见 `references/setup.md`。
- 主播嘴部是音量驱动的 5 档开合，**不是逐字对口型**。用户要求对口型时，需另接 MuseTalk/Wav2Lip，本技能不覆盖。
- 时长超过 10 分钟的长音频，Seed-VC 分块转换耗时显著增加。
- 无法自动判断视频是否涉及第三方版权或肖像权，发布前需用户自行确认。

## 参考文档

- `references/setup.md` — 环境安装、模型本地化、config.json 字段说明
- `references/workflow.md` — 详细流程、故障排查、标题文案模板
