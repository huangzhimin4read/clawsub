# ClawSub - 智能字幕下载助手

[![OpenClaw](https://img.shields.io/badge/OpenClaw-Skill-blue)](https://openclaw.ai)

## 简介

ClawSub 是专为 OpenClaw 设计的字幕管理 Skill，支持智能搜索、AI 翻译、自动生成和时间轴对齐。

## 功能

- 🔍 中文片名识别 → 英文搜索
- 🎯 视频版本匹配（分辨率/来源/发布组）
- 🌐 多源下载（SubHD / OpenSubtitles）
- 🤖 AI 翻译（中英双语）
- 🎙️ 自动生成（Whisper 语音识别）
- ⏱️ 时间轴对齐（音频分析）

## 安装

```bash
# 作为 OpenClaw Skill
openclaw skill install clawsub

# 或手动安装
git clone https://github.com/yourusername/clawsub.git
cd clawsub && pip install -r requirements.txt
```

## 使用

```bash
clawsub              # 交互模式
clawsub "电影名称"    # 直接搜索
```

## 配置

编辑 `config/settings.json` 设置 NAS 路径。

## 依赖

- Python 3.8+
- FFmpeg
- OpenClaw (可选)

## 许可证

MIT License
