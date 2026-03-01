# About ClawSub

## What is ClawSub?

ClawSub is an intelligent subtitle management tool designed specifically for [OpenClaw](https://openclaw.ai) AI agents. It bridges the gap between your video collection and subtitle databases, automating the entire workflow from search to download to synchronization.

## Why ClawSub?

### The Problem
- You have hundreds of movies on NAS
- Finding matching subtitles is tedious
- Chinese movie names vs English filenames mismatch
- Subtitles often out of sync with video
- Some videos have no subtitles at all

### The Solution
ClawSub solves all these problems:
1. **Smart Recognition** - Understands Chinese movie names
2. **Multi-source Search** - Checks multiple subtitle databases
3. **Version Matching** - Finds subtitles matching your specific video version
4. **AI Translation** - Creates bilingual subtitles when needed
5. **Auto-sync** - Fixes timing issues automatically

## Core Technologies

- **Python 3.8+** - Modern async-capable language
- **FFmpeg** - Audio/video processing
- **Whisper** - OpenAI's speech recognition (local or API)
- **BeautifulSoup** - Web scraping for subtitle sites
- **SMB/CIFS** - Direct NAS integration

## Use Cases

### Home Theater Enthusiast
Organize your movie collection with perfect subtitles automatically.

### Non-English Speaker
Get Chinese subtitles for foreign films, or create them if unavailable.

### Video Collector
Manage large collections across multiple NAS devices.

### OpenClaw User
Seamlessly integrate subtitle management into your AI assistant workflow.

## Development History

- **v1.0** - Basic subtitle download from SubHD
- **v1.1** - Added NAS scanning and video matching
- **v1.2** - Integrated AI translation
- **v1.3** - Added Whisper auto-generation
- **v1.4** - Audio-based timeline synchronization
- **v2.0** - Full OpenClaw Skill integration

## Future Roadmap

- [ ] Support more subtitle sources (Shooter, Zimuku)
- [ ] Machine learning for better name matching
- [ ] Real-time subtitle generation during playback
- [ ] Cloud sync for subtitle preferences
- [ ] Mobile app companion

## Credits

Created by the OpenClaw community for movie lovers everywhere.

Special thanks to:
- All subtitle contributors worldwide
- Open source community
- Beta testers and feedback providers

---

*"Every movie deserves perfect subtitles"*
