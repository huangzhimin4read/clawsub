# ClawSub 🦞

[![OpenClaw](https://img.shields.io/badge/OpenClaw-Skill-blue)](https://openclaw.ai)
[![Python](https://img.shields.io/badge/Python-3.8+-green)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

> **智能字幕下载助手** - 专为 OpenClaw 设计的字幕管理工具

[English](#english) | [中文](#中文)

---

<a name="中文"></a>
## 🇨🇳 中文介绍

### 功能特性

🔍 **智能搜索**
- 支持中文片名输入，自动识别英文原名
- 实时扫描 NAS 所有文件夹（Movie/TVshow/4K/Public）
- 模糊匹配 + 相似度评分，容错性强

🎯 **精准匹配**
- 解析视频文件名（分辨率/来源/编码/发布组）
- 优先匹配同版本字幕（同组优先）
- 蓝光原盘自动识别，字幕与文件夹并排

🌐 **多源下载**
- SubHD.tv（首选）
- OpenSubtitles.org（备用）
- 支持 ASS/SRT/SSA 格式，ASS 优先

🤖 **AI 翻译**
- 找不到中文字幕时，自动翻译英文字幕
- 中英双语对照输出
- 校对统一译名（人名、地名、历史事件）

🎙️ **自动生成**
- 实在找不到字幕？用 Whisper 从视频提取！
- 语音识别 → AI 翻译 → 生成双语字幕

⏱️ **时间轴对齐**
- 字幕不同步？音频分析自动对齐
- 支持整体偏移和双点精确同步

### 安装

```bash
# 作为 OpenClaw Skill 安装
openclaw skill install clawsub

# 或手动安装
git clone https://github.com/yourusername/clawsub.git
cd clawsub
pip install -r requirements.txt
```

### 使用方法

```bash
# 交互模式
clawsub

# 直接搜索
clawsub "银翼杀手"

# 批量处理
clawsub --batch /mnt/nas/movie
```

### 配置

编辑 `config/settings.json`：

```json
{
  "nas_paths": {
    "movie": "/mnt/nas/movie",
    "tvshow": "/mnt/nas/tvshow",
    "4k": "/mnt/nas/4k"
  },
  "lang_priority": ["简体,英语", "繁体,英语", "双语", "简体中文"],
  "format_priority": ["ASS", "SSA", "SRT"]
}
```

### 工作流程

```
你输入: "末代独裁"
    ↓
识别: "The Last King of Scotland" (2006)
    ↓
硬盘搜索 → 找到蓝光原盘文件夹
    ↓
分析版本: 1080p BluRay BeyondHD组
    ↓
搜索字幕 → 下载中文字幕
    ↓
放置到: /mnt/nas/public/The.Last.King.of.Scotland...srt
```

---

<a name="english"></a>
## 🇺🇸 English Introduction

### Features

🔍 **Smart Search**
- Chinese movie name input, auto-recognize English title
- Real-time scan all NAS folders (Movie/TVshow/4K/Public)
- Fuzzy matching + similarity scoring

🎯 **Precise Matching**
- Parse video filenames (resolution/source/codec/group)
- Prioritize same-version subtitles (same group preferred)
- Blu-ray disc auto-detection

🌐 **Multi-Source Download**
- SubHD.tv (primary)
- OpenSubtitles.org (backup)
- ASS/SRT/SSA support, ASS preferred

🤖 **AI Translation**
- Auto-translate English subtitles when Chinese not found
- Bilingual output (English + Chinese)
- Standardized naming (people, places, historical events)

🎙️ **Auto Generation**
- Still no subtitle? Extract from video using Whisper!
- Speech recognition → AI translation → Generate bilingual subtitle

⏱️ **Timeline Sync**
- Subtitle out of sync? Audio analysis auto-alignment
- Support global offset and two-point precise sync

### Installation

```bash
# Install as OpenClaw Skill
openclaw skill install clawsub

# Or manual install
git clone https://github.com/yourusername/clawsub.git
cd clawsub
pip install -r requirements.txt
```

### Usage

```bash
# Interactive mode
clawsub

# Direct search
clawsub "Blade Runner"

# Batch processing
clawsub --batch /mnt/nas/movie
```

### Workflow

```
You input: "The Last King of Scotland"
    ↓
Search in NAS → Find Blu-ray folder
    ↓
Analyze version: 1080p BluRay BeyondHD
    ↓
Search subtitle → Download Chinese subtitle
    ↓
Place to: /mnt/nas/public/The.Last.King.of.Scotland...srt
```

---

## 📁 Project Structure

```
clawsub/
├── bin/
│   └── clawsub              # Entry point
├── lib/                     # Core modules
│   ├── clawsub.py          # Main assistant
│   ├── video_parser.py     # Filename parser
│   ├── subhd_downloader.py # SubHD client
│   ├── subtitle_translator.py      # AI translation
│   ├── auto_subtitle_generator.py  # Whisper integration
│   └── audio_sync.py       # Timeline sync
├── config/
│   └── settings.json       # Configuration
├── docs/                   # Documentation
├── tests/                  # Unit tests
├── README.md              # This file
├── LICENSE                # MIT License
└── requirements.txt       # Dependencies
```

## 🔧 Requirements

- Python 3.8+
- FFmpeg (for audio extraction)
- OpenClaw (optional, for Skill integration)

## 🤝 Contributing

Pull requests welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) first.

## 📝 License

MIT License - see [LICENSE](LICENSE) file

## 🙏 Acknowledgments

- [OpenClaw](https://openclaw.ai) - The AI agent platform
- [SubHD](https://subhd.tv) - Chinese subtitle database
- [OpenSubtitles](https://opensubtitles.org) - Global subtitle database
- [Whisper](https://github.com/openai/whisper) - OpenAI's speech recognition

---

Made with ❤️ for movie lovers
