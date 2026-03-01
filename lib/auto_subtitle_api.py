#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动字幕生成器 - API 版本
使用 OpenAI Whisper API 进行语音识别
"""

import os
import json
import subprocess
from pathlib import Path
from typing import List, Optional


class AutoSubtitleAPI:
    """使用 API 的自动字幕生成器"""
    
    def __init__(self, api_key: str = None, output_dir: str = './generated_subtitles'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        self.has_ffmpeg = self._check_ffmpeg()
    
    def _check_ffmpeg(self) -> bool:
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except:
            return False
    
    def extract_audio(self, video_path: str) -> Optional[str]:
        """提取音频"""
        if not self.has_ffmpeg:
            print("❌ 需要 FFmpeg")
            return None
        
        video_name = Path(video_path).stem
        output_mp3 = str(self.output_dir / f"{video_name}.mp3")
        
        print(f"🎵 提取音频...")
        cmd = [
            'ffmpeg', '-i', video_path,
            '-vn', '-ar', '16000', '-ac', '1',
            '-c:a', 'libmp3lame', '-q:a', '2',
            '-y', output_mp3
        ]
        
        try:
            subprocess.run(cmd, capture_output=True, check=True)
            print(f"   ✅ {output_mp3}")
            return output_mp3
        except Exception as e:
            print(f"   ❌ 失败: {e}")
            return None
    
    def transcribe_with_api(self, audio_path: str) -> Optional[str]:
        """
        使用 OpenAI API 识别语音
        
        注意：需要设置 OPENAI_API_KEY 环境变量
        """
        if not self.api_key:
            print("❌ 未设置 OpenAI API Key")
            print("   export OPENAI_API_KEY=your_key_here")
            return None
        
        print(f"🎯 调用 Whisper API...")
        
        # 使用 curl 调用 API
        cmd = [
            'curl', '--request', 'POST',
            '--url', 'https://api.openai.com/v1/audio/transcriptions',
            '--header', f'Authorization: Bearer {self.api_key}',
            '--header', 'Content-Type: multipart/form-data',
            '--form', 'file=@' + audio_path,
            '--form', 'model=whisper-1',
            '--form', 'response_format=srt',
            '--form', 'language=en'
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode == 0:
                print(f"   ✅ 识别完成")
                return result.stdout
            else:
                print(f"   ❌ API 错误: {result.stderr[:200]}")
                return None
        except Exception as e:
            print(f"   ❌ 错误: {e}")
            return None
    
    def generate_subtitle(self, video_path: str) -> Optional[str]:
        """完整流程"""
        print("=" * 70)
        print("🎬 自动生成字幕 (API 版)")
        print("=" * 70)
        
        # 1. 提取音频
        audio_path = self.extract_audio(video_path)
        if not audio_path:
            return None
        
        # 2. API 识别
        srt_content = self.transcribe_with_api(audio_path)
        if not srt_content:
            return None
        
        # 3. 保存字幕
        video_file = Path(video_path)
        output_srt = str(self.output_dir / f"{video_file.stem}.auto.srt")
        
        with open(output_srt, 'w', encoding='utf-8') as f:
            f.write(srt_content)
        
        # 4. 清理
        os.remove(audio_path)
        
        print(f"✅ 字幕已保存: {output_srt}")
        return output_srt


def main():
    generator = AutoSubtitleAPI()
    
    print("📋 状态检查:")
    print(f"   FFmpeg: {'✅' if generator.has_ffmpeg else '❌'}")
    print(f"   API Key: {'✅' if generator.api_key else '❌'}")
    
    if not generator.api_key:
        print("\n💡 设置 API Key:")
        print("   export OPENAI_API_KEY=sk-...")


if __name__ == '__main__':
    main()
