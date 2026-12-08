# openclawzhangchong 的 Agent 技能仓库

收集可直接安装的 AI Agent 技能包。当前收录一个完整实战技能：**抖音音色克隆包装视频**。

## 已收录技能

### douyin-voice-clone-video

把一个口播视频变成"音色是你自己、语气/文字/停顿完全保留"的抖音竖屏成品：

- Seed-VC 零样本声音转换，只换声纹不改韵律
- Whisper 字级时间戳 + 高精度文本对齐，逐句大字字幕
- 红色渐变背景 + 中性金色徽章 + 装饰线
- 右下角圆形数字人小框，嘴随音量开合（1 张底图派生 5 档，不是 5 个不同的人）
- 一次输出两条视频、3 张封面、可编辑 SRT、制作报告

完整说明见 [`douyin-voice-clone-video/SKILL.md`](douyin-voice-clone-video/SKILL.md)。

## 搭配技能：从抖音链接直接出片

本技能只处理"本地视频 → 包装成品"。若手里只有抖音链接，先用同一账号下的 **[douyin-nova-suite](https://github.com/openclawzhangchong/douyin-nova-suite)**（私有仓库，无水印解析下载 + 成片工作台）下载无水印 mp4，再交给本技能：

```
抖音分享口令 → nova_parse.py 下载无水印 mp4 → pipeline.py 换音色 + 包装
```

两个技能都装在 `~/.workbuddy/skills/` 时，agent 可自动完成"发链接 → 出成品"全流程，无需用户手动下载。下载口径为超清 720p；命中平台风控（约 10 分钟冷却）须停下如实报告。

## 安装

把 `douyin-voice-clone-video/` 整个目录复制到 agent 的 skills 目录：

```bash
# WorkBuddy 用户级技能
cp -r douyin-voice-clone-video ~/.workbuddy/skills/
```

也可直接下载 [`dist/douyin-voice-clone-video.zip`](dist/douyin-voice-clone-video.zip) 解压后安装。

## 使用

安装后对 agent 说："把这个视频用我的声音做成红底大字字幕 + 数字人主播的视频"，并给出视频文件与 10~30 秒音色参考音频。

命令行等价形式：

```bash
python scripts/pipeline.py \
  --video input.mp4 \
  --reference my_voice.wav \
  --accurate-text transcript.txt \
  --outdir output
```

首次使用需要安装 ffmpeg（完整版，带 libx264）、Python 依赖与 Seed-VC 模型，详见 [`references/setup.md`](douyin-voice-clone-video/references/setup.md)。

## 封面示例

| 清单型 | 悬念型 | 干货型 |
|---|---|---|
| ![cover_1](examples/cover_1.png) | ![cover_2](examples/cover_2.png) | ![cover_3](examples/cover_3.png) |

## 注意事项

- 默认使用中性天平盾牌，不使用党徽/镰刀锤子，避免被判定冒充官方机构。
- 数字人主播为 AI 生成素材，发布时请按平台规则勾选"AI 生成内容"声明。
- 声音克隆仅供本人或已获授权的音色使用；请勿用于冒充他人或制作误导性内容。
- 视频中的普法内容仅为科普，不构成法律意见。
